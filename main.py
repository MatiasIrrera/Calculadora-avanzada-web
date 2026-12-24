import os
import uuid
import threading
import database
import sympy as sp

from flask import Flask, jsonify, render_template, request, session
from calculator.engine import CalculatorEngine
from calculator.process_evaluation import evaluate_in_process

app = Flask(__name__)

app.secret_key = os.environ.get("FLASK_SECRET_KEY","change-this-secret-key")

_engines = {}
_lock = threading.Lock()
_calculation_slots = threading.BoundedSemaphore(2)
CALCULATION_TIMEOUT = 5  # Seconds, including process startup and formatting.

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
        return jsonify({"error": "Solicitud inválida."}), 400

    expression = data.get("expression")
    mode = data.get("mode", "Calculate")
    constants = data.get("constants") or {}

    if not isinstance(expression, str) or not expression.strip():
        return jsonify({"error": "No hay ninguna operación para resolver."}), 400

    if mode not in ("Calculate", "Advanced"):
        return jsonify({"error": "Modo de calculadora inválido."}), 400

    if not isinstance(constants, dict) or any(
        not isinstance(value, str) for value in constants.values()
    ):
        return jsonify({"error": "Constantes inválidas."}), 400

    if not _calculation_slots.acquire(blocking=False):
        return jsonify({"error": "La calculadora está ocupada. Intenta nuevamente."}), 503

    try:
        engine = get_engine()
        status, response, updated_engine = evaluate_in_process(
            engine, expression, mode, constants, CALCULATION_TIMEOUT
        )
        if updated_engine is not None:
            with _lock:
                _engines[session["calculator_session_id"]] = updated_engine
        return jsonify(response), status
    except TimeoutError:
        return jsonify({"error": "La operación superó el tiempo máximo de cálculo."}), 408
    except Exception:
        app.logger.exception("Error al evaluar la expresión")
        return jsonify({"error": "Error al ejecutar el cálculo."}), 500
    finally:
        _calculation_slots.release()

@app.route("/api/get_ans", methods=["GET"])
def get_ans():
    '''
    session_id = session.get("calculator_session_id")

    if not session_id or session_id not in _engines:
        return jsonify({"error": "Session not found"}), 404

    engine = _engines[session_id]
    '''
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
