import os
import multiprocessing
import time
import uuid
import threading
import atexit
import queue
from collections import deque
import database
import sympy as sp
from sympy.parsing.latex import parse_latex
from sympy.parsing.latex.errors import LaTeXParsingError
from sympy.core.sympify import SympifyError
from sympy.core.function import AppliedUndef
from sympy.integrals.transforms import IntegralTransform

from flask import Flask, jsonify, render_template, request, session
from calculator.engine import CalculatorEngine
from collections import OrderedDict

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY","change-this-secret-key")

_engines = OrderedDict()
MAX_SESSIONS = 50
_lock = threading.Lock()
CALCULATION_WORKERS = 1
CALCULATION_MAX_WAITING = 3
CALCULATION_QUEUE_TIMEOUT = 30
CALCULATION_TIMEOUT = 15  # Incluye el arranque y el cálculo, después del turno.


class _CalculationQueue:
    """Asigna turnos FIFO a las solicitudes que esperan un proceso."""

    def __init__(self, workers, max_waiting):
        self.workers = workers
        self.max_waiting = max_waiting
        self.active = 0
        self.waiting = deque()
        self.condition = threading.Condition()

    def acquire(self, timeout):
        deadline = time.monotonic() + timeout
        with self.condition:
            if self.active < self.workers and not self.waiting:
                self.active += 1
                return True
            if len(self.waiting) >= self.max_waiting:
                return False

            ticket = object()
            self.waiting.append(ticket)
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    if self.waiting[0] is ticket and self.active < self.workers:
                        self.waiting.popleft()
                        self.active += 1
                        self.condition.notify_all()
                        return True
                    self.condition.wait(remaining)
            finally:
                if ticket in self.waiting:
                    self.waiting.remove(ticket)
                    self.condition.notify_all()

    def release(self):
        with self.condition:
            if self.active <= 0:
                raise RuntimeError("No calculation slot to release")
            self.active -= 1
            self.condition.notify_all()


_calculation_slots = _CalculationQueue(CALCULATION_WORKERS, CALCULATION_MAX_WAITING)

class _CalculationWorker:
    """Proceso reutilizable. Solo una solicitud puede usarlo a la vez."""

    def __init__(self):
        self.process = None
        self.connection = None

    def start(self):
        if self.process is not None and self.process.is_alive():
            return
        self.stop()
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe(duplex=True)
        process = context.Process(target=_persistent_evaluation_worker, args=(child,), daemon=True)
        try:
            process.start()
        except Exception:
            parent.close()
            child.close()
            raise
        child.close()
        self.process = process
        self.connection = parent

    def stop(self, exchange_done=None):
        connection, process = self.connection, self.process
        self.connection = self.process = None
        # En Windows cerrar el pipe mientras otro hilo está leyéndolo puede
        # provocar un fallo del intérprete. Primero detenemos el proceso.
        if process is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()
        if exchange_done is not None:
            exchange_done.wait(timeout=2)
        if connection is not None and (exchange_done is None or exchange_done.is_set()):
            connection.close()


def get_engine() -> CalculatorEngine:
    if "calculator_session_id" not in session:
        session["calculator_session_id"] = str(uuid.uuid4())

    session_id = session["calculator_session_id"]

    with _lock:
        if session_id not in _engines:
            if len(_engines) >= MAX_SESSIONS:
                _engines.popitem(last=False)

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


def _check_pending_operations(value):
    """Rechaza resultados que aún contienen operaciones sin resolver."""
    if isinstance(value, (list, tuple, set, sp.MatrixBase)):
        for item in value:
            _check_pending_operations(item)
    elif isinstance(value, dict):
        for item in value.values():
            _check_pending_operations(item)
    elif isinstance(value, sp.Basic):
        if value.has(sp.Integral, sp.Derivative, sp.Sum, sp.Product, sp.Limit, IntegralTransform):
            raise NotImplementedError("Unevaluated operation")
        # CalculatorEngine puede convertir una transformada a texto con
        # nombre en minúscula. Al reconstruirla queda como función indefinida.
        for function in value.atoms(AppliedUndef):
            if function.func.__name__.lower() in {
                "fouriertransform", "inversefouriertransform",
                "laplacetransform", "inverselaplacetransform",
                "mellintransform", "inversemellintransform",
                "hankeltransform", "inversehankeltransform",
                "sine_transform", "inverse_sine_transform",
                "cosine_transform", "inverse_cosine_transform",
            }:
                raise NotImplementedError("Unevaluated transform")


def _parse_input(text):
    try:
        # ANTLR's strict parser can reject otherwise valid leading \left.
        value = parse_latex(text.replace(r"\left", "").replace(r"\right", ""), strict=True)
    except (LaTeXParsingError, SyntaxError, ValueError, TypeError, IndexError) as error:
        raise SyntaxError("Invalid LaTeX") from error
    if value is None:
        raise SyntaxError("Empty expression")
    _check_math_values(value)
    return value


def _evaluate_request(engine, expression, mode, constants, ans):
    """Evalúa una solicitud con el estado de su propio usuario."""
    try:
        for marker in (r"\operatorname{ans}", r"\operatorname{\mathrm{ans}}"):
            if marker in expression:
                current = ans if ans is not None else sp.latex(
                    sp.sympify(engine.getLastResult()), ln_notation=True, imaginary_unit="j"
                )
                expression = expression.replace(marker, "(" + current + ")")
        # Custom operator notation is handled by CalculatorEngine before parsing.
        # The raw LaTeX parser can reject valid calculator-specific operators.
        if r"\operatorname" not in expression:
            _parse_input(expression)

        engine.setMode(mode)
        if ans is not None:
            # CalculatorEngine has no public setter for Ans. Restore the
            # browser's last local answer before evaluating this request.
            value = _parse_input(ans).subs(sp.Symbol("j"), sp.I)
            engine._CalculatorEngine__FUNCTIONS["ans"] = value
        for name, value in constants.items():
            if value:
                engine.storeConstant(name, _parse_input(value))

        result = engine.calculate(expression)
        if result is None:
            return 400, {"error": "Syntax Error"}, None
        
        if str(result) == "[]":
            latex = "No Solutions"

        else:
            result = sp.sympify(result)
            _check_math_values(result)
            _check_pending_operations(result)
        
            latex = sp.latex(result, ln_notation=True, imaginary_unit="j")

        answer = sp.latex(sp.sympify(engine.getLastResult()), ln_notation=True, imaginary_unit="j")
        return 200, {"result": latex, "ans": answer}, engine
        
    except Exception as error:
        if isinstance(error, (ZeroDivisionError,)) or (isinstance(error, NameError) and getattr(error, "name", None) in ("zoo", "nan", "inf")
        ) or (isinstance(error, ValueError) and "math domain" in str(error).lower()):
            
            kind = "Math Error"

        elif isinstance(error, (SyntaxError, LaTeXParsingError)) or (isinstance(error, SympifyError) and isinstance(error.__cause__, SyntaxError)):
            kind = "Syntax Error"
        else:
            kind = "Process Error"
        return 400, {"error": kind}, None


def _persistent_evaluation_worker(connection):
    """Espera solicitudes y reutiliza Python y SymPy entre cálculos."""
    try:
        while True:
            try:
                request_data = connection.recv()
            except EOFError:
                break
            # El estado viaja con cada solicitud para separar las sesiones.
            response = _evaluate_request(*request_data)
            connection.send(response)
    except (OSError, EOFError):
        pass
    finally:
        connection.close()


@atexit.register
def _stop_calculation_workers():
    for worker in _calculation_workers:
        worker.stop()

def evaluate_in_process(engine, expression, mode, constants, timeout, ans=None):
    """Reutiliza un proceso disponible y lo descarta si deja de responder."""
    deadline = time.monotonic() + timeout
    try:
        worker = _available_workers.get(timeout=max(0, timeout))
    except queue.Empty:
        raise TimeoutError("Calculation exceeded its time limit") from None

    completed = threading.Event()
    abandoned = threading.Event()
    outcome = []
    errors = []
    finished_at = []
    reusable = False
    exchange_started = False

    def exchange(connection):
        try:
            connection.send((engine, expression, mode, constants, ans))
            outcome.append(connection.recv())
        except Exception as error:
            errors.append(error)
        finally:
            # Si se abandonó el cálculo, este hilo puede cerrar el pipe una
            # vez terminada su lectura.
            if abandoned.is_set():
                connection.close()
            finished_at.append(time.monotonic())
            completed.set()

    try:
        worker.start()
        # El hilo permite aplicar el límite también al intercambio por el pipe.
        threading.Thread(target=exchange, args=(worker.connection,), daemon=True).start()
        exchange_started = True

        if not completed.wait(max(0, deadline - time.monotonic())) or finished_at[0] > deadline:
            raise TimeoutError("Calculation exceeded its time limit")
        if errors or not outcome:
            raise RuntimeError("Calculation process exited without a result") from (errors[0] if errors else None)
        reusable = True
        return outcome[0]
    finally:
        # Un cálculo colgado no se puede cancelar dentro del mismo proceso.
        # Al descartarlo, la próxima solicitud arrancará uno limpio.
        if not reusable:
            abandoned.set()
            worker.stop(completed if exchange_started else None)
        _available_workers.put(worker)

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

    ans = data.get("ans")
    if ans is not None and (not isinstance(ans, str) or len(ans) > 2048):
        return jsonify({"error": "Syntax Error"}), 400

    if not _calculation_slots.acquire(CALCULATION_QUEUE_TIMEOUT):
        return jsonify({"error": "Process Error"}), 503

    try:
        engine = get_engine()
        status, response, updated_engine = evaluate_in_process(
            engine, expression, mode, constants, CALCULATION_TIMEOUT, ans
        )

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

# CREATE DATABASE IF NO EXISTS
if database.isBaseEmpty():
    #print("Base de datos vacía")
    database.createDatabase()
    database.insertAllButtons()
    database.insertAllFunctions()

# Se reservan posiciones vacías. Los procesos se crean cuando se necesitan.
_calculation_workers = [_CalculationWorker() for _ in range(CALCULATION_WORKERS)]
_available_workers = queue.LifoQueue()
for _worker in _calculation_workers:
    _available_workers.put(_worker)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000,debug=True)
