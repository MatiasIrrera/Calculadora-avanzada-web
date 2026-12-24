"""Evaluate a calculator request in a process that can be stopped independently."""

import multiprocessing
import threading
import time

import sympy as sp
from sympy.parsing.latex import parse_latex
from calculator.engine import CalculatorEngine

def _evaluate_in_child(connection, engine: CalculatorEngine, expression, mode, constants):
    try:
        engine.setMode(mode)
        for name, value in constants.items():
            if value:  # Empty constants leave the previous value unchanged.
                engine.storeConstant(name, parse_latex(value))
        result = engine.calculate(expression)
        if str(result).lower() in ("nan", "inf"):
            connection.send((400, {"error": "Math Error"}, None))
        elif result is None:
            connection.send((400, {"error": "Syntax Error"}, None))
        else:
            latex = "No Solutions" if str(result) == "[]" else sp.latex(
                sp.sympify(result), ln_notation=True, imaginary_unit="j"
            )
            connection.send((200, {"result": latex}, engine))
    except Exception as error:
        kind = "Math Error" if isinstance(error, (ValueError, NameError, AttributeError)) else "Syntax Error"
        connection.send((400, {"error": kind}, None))
    finally:
        connection.close()


def evaluate_in_process(engine: CalculatorEngine, expression, mode, constants, timeout):
    """Return (status, response, updated_engine); raise TimeoutError on expiry."""
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(
        target=_evaluate_in_child,
        args=(sender, engine, expression, mode, constants),
    )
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
        reader = threading.Thread(target=receive_result, daemon=True)
        reader.start()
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
