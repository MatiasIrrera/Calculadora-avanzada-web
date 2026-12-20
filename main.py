import os
import uuid
import threading
import database
import sympy as sp

from sympy.parsing.latex import parse_latex
from flask import Flask, jsonify, render_template, request, session
from calculator.engine import CalculatorEngine

app = Flask(__name__)

app.secret_key = os.environ.get("FLASK_SECRET_KEY","change-this-secret-key")

_engines = {}
_lock = threading.Lock()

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

    expression = data.get("expression")
    mode = data.get("mode", "Calculate")
    constants:dict = data.get("constants")

    if not isinstance(expression, str) or not expression.strip():
        return jsonify({"error": "No hay ninguna operación para resolver."}), 400

    if mode not in ("Calculate", "Advanced"):
        return jsonify({"error": "Modo de calculadora inválido."}), 400

    try:
        engine = get_engine()
        engine.setMode(mode)
        for constant, value in constants.items():
            value_formated = parse_latex(value)
            #print(f"{constant} = {value_formated}")
            engine.storeConstant(constant, value_formated)

        #print(f"Expresión recibida: {expression}")
        result = engine.calculate(expression)

        # Return math error if result is indeterminate
        if str(result).lower() in ["nan", "inf"]:
            return jsonify({"error": "Math Error"}), 400

        if result == None:
            return jsonify({"error": "Syntax Error"}), 400

        if str(result) == "[]":
            return jsonify({"result": "No Solutions"}), 200

        result = sp.latex(sp.sympify(result), ln_notation=True, imaginary_unit='j')
        #print(f"resultado a mostrar en display: {result}")
        return jsonify({"result": result})

    except Exception as error:
        app.logger.exception("Error al evaluar la expresión")

        #return jsonify({"error": str(error) or "Math ERROR"}), 400
        if type(error).__name__ == "ValueError" or type(error).__name__ == "NameError" or type(error).__name__ == "AttributeError":
            return jsonify({"error": "Math Error"}), 400
        else:
            return jsonify({"error": "Syntax Error"}), 400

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