import os
import multiprocessing
import time
import uuid
import threading
import database
import sympy as sp
from sympy.parsing.latex import parse_latex
from sympy.parsing.latex.errors import LaTeXParsingError
from sympy.core.sympify import SympifyError
from sympy.integrals.transforms import IntegralTransform

from flask import Flask, jsonify, render_template, request, session
from calculator.engine import CalculatorEngine

app = Flask(__name__)

app.secret_key = os.environ.get("FLASK_SECRET_KEY","change-this-secret-key")

_engines = {}
_lock = threading.Lock()
_calculation_slots = threading.BoundedSemaphore(2)
CALCULATION_TIMEOUT = 15  # Seconds, including process startup and formatting.

# CREATE DATABASE IF NO EXISTS
if database.isBaseEmpty():
    #print("Base de datos vacía")
    database.createDatabase()
    database.insertAllButtons()
    database.insertAllFunctions()

def get_engine() -> CalculatorEngine:
    if "calculator_session_id" not in session:
        session["calculator_session_id"] = str(uuid.uuid4())

    session_id = session["calculator_session_id"]

    with _lock:
        if session_id not in _engines:
            _engines[session_id] = CalculatorEngine()

        return _engines[session_id]


def _check_math_values(value):
    if isinstance(value, (list, tuple, set)):
        for item in value:
            _check_math_values(item)

    elif isinstance(value, dict):
        for item in value.values():
            _check_math_values(item)

    elif isinstance(value, sp.Basic):
        if value in (sp.nan, sp.zoo, sp.oo, -sp.oo):
            raise ZeroDivisionError("Undefined or infinite result")
        
        for logarithm in value.atoms(sp.log):
            if logarithm.args[0] == 0 or (len(logarithm.args) > 1 and logarithm.args[1] in (0, 1)):
                raise ZeroDivisionError("Invalid logarithm")


def _parse_input(text):
    try:
        value = parse_latex(text, strict=True)
    except (LaTeXParsingError, SyntaxError, ValueError, TypeError, IndexError) as error:
        raise SyntaxError("Invalid LaTeX") from error
    if value is None:
        raise SyntaxError("Empty expression")
    _check_math_values(value)
    return value


def _evaluation_worker(connection, engine, expression, mode, constants):
    try:
        # Custom operator notation is handled by CalculatorEngine before parsing.
        # The raw LaTeX parser can reject valid calculator-specific operators.
        if r"\operatorname" not in expression:
            _parse_input(expression)

        engine.setMode(mode)
        for name, value in constants.items():
            if value:
                engine.storeConstant(name, _parse_input(value))

        result = engine.calculate(expression)
        if result is None:
            connection.send((400, {"error": "Syntax Error"}, None))
            return
        
        if str(result) == "[]":
            latex = "No Solutions"

        else:
            result = sp.sympify(result)
            _check_math_values(result)
            if isinstance(result, sp.Basic) and result.has(sp.Integral, sp.Derivative, sp.Sum, sp.Product, sp.Limit, IntegralTransform):
                raise NotImplementedError("Unevaluated operation")
        
            latex = sp.latex(result, ln_notation=True, imaginary_unit="j")

        connection.send((200, {"result": latex}, engine))
        
    except Exception as error:
        if isinstance(error, (ZeroDivisionError,)) or (isinstance(error, NameError) and getattr(error, "name", None) in ("zoo", "nan", "inf")
        ) or (isinstance(error, ValueError) and "math domain" in str(error).lower()):
            
            kind = "Math Error"

        elif isinstance(error, (SyntaxError, LaTeXParsingError)) or (isinstance(error, SympifyError) and isinstance(error.__cause__, SyntaxError)):
            kind = "Syntax Error"
        else:
            kind = "Process Error"
        connection.send((400, {"error": kind}, None))

    finally:
        connection.close()

def evaluate_in_process(engine, expression, mode, constants, timeout):
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_evaluation_worker, args=(sender, engine, expression, mode, constants))
    completed = threading.Event()
    outcome = []

    def receive_result():
        try:
            outcome.append(receiver.recv())
        except (EOFError, OSError):
            pass
        finally:
            completed.set()

    deadline = time.monotonic() + timeout

    try:
        process.start()
        sender.close()
        threading.Thread(target=receive_result, daemon=True).start()

        if not completed.wait(max(0, deadline - time.monotonic())):
            raise TimeoutError("Calculation exceeded its time limit")
        if not outcome:
            raise RuntimeError("Calculation process exited without a result")
        return outcome[0]
    
    finally:
        sender.close()
        if process.pid is not None:
            process.join(timeout=0.1)
            if process.is_alive():
                process.terminate()
                process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
        receiver.close()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/base-converter")
def base_converter():
    return render_template("base_converter.html")

@app.route("/api/buttons", methods=["GET"])
def buttons():
    buttons_data = database.getAllButtons()

    buttons_list = []

    for button in buttons_data:
        buttons_list.append({
            "id": button[0],
            "text_content": button[1],
            "text_display": button[2],
            "calculate_mode": bool(button[3]),
            "advanced_mode": bool(button[4])
        })

    return jsonify(buttons_list)

@app.route("/api/other_functions", methods=["GET"])
def otherFunctions():
    other_functions_data = database.getAllOtherFunctions()

    functions_list = []

    for func in other_functions_data:
        functions_list.append({
            "id_function": func[0],
            "text_content": func[1],
            "text_display": func[2],
            "calculate_mode": bool(func[3]),
            "advanced_mode": bool(func[4])
        })

    return jsonify(functions_list)

@app.route("/api/evaluate", methods=["POST"])
def evaluate():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Syntax Error"}), 400

    expression = data.get("expression")
    mode = data.get("mode", "Calculate")
    constants = data.get("constants") or {}

    if not isinstance(expression, str) or not expression.strip():
        return jsonify({"error": "Syntax Error"}), 400

    if mode not in ("Calculate", "Advanced"):
        return jsonify({"error": "Syntax Error"}), 400

    if not isinstance(constants, dict) or any(not isinstance(value, str) for value in constants.values()):
        return jsonify({"error": "Syntax Error"}), 400

    if not _calculation_slots.acquire(blocking=False):
        return jsonify({"error": "Process Error"}), 503

    try:
        engine = get_engine()
        status, response, updated_engine = evaluate_in_process(engine, expression, mode, constants, CALCULATION_TIMEOUT)

        if updated_engine is not None:
            with _lock:
                _engines[session["calculator_session_id"]] = updated_engine

        return jsonify(response), status
    
    except TimeoutError:
        return jsonify({"error": "Process Error"}), 408
    
    except Exception:
        app.logger.exception("Error al evaluar la expresión")
        return jsonify({"error": "Process Error"}), 500
    
    finally:
        _calculation_slots.release()

@app.route("/api/get_ans", methods=["GET"])
def get_ans():
    engine = get_engine()
    try:
        result = engine.getLastResult()
        #print(f"Ultimo resultado obtenido: {result}")
        result_latex = sp.latex(sp.sympify(result), ln_notation=True, imaginary_unit='j')
        
        return jsonify({"ans": result_latex})

    except Exception as e:
        return jsonify({"error": str(e)}), 400

@app.route("/api/reset", methods=["POST"])
def reset():
    return jsonify({"status": "ok"})

@app.route("/api/base-convert", methods=["POST"])
def base_convert():
    data = request.get_json()

    # Receive data from the frontend
    number = data.get("number")
    input_base = data.get("input_base")
    output_base = data.get("output_base")

    try:
        engine = get_engine()
        result = engine.baseNum(number, int(input_base), int(output_base))

        return jsonify({"result": str(result)})

    except Exception as error:
        return jsonify({"error": str(error)}), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000,debug=True)
