import sympy as sp
from sympy.parsing.latex import parse_latex

CALCULATE_MODE = "Calculate"
ADVANCED_MODE = "Advanced"

class CalculatorEngine:
    """First-stage evaluator for basic complex-number expressions."""

    class ComplexNumber:
        """Representa un resultado de SymPy y prepara su texto para mostrarlo."""

        def __init__(self, value):
            self.value = sp.sympify(value)
            self.real, self.imag = self.value.as_real_imag()

        def __formatComplex(self):
            """Formatea las dos componentes con 15 cifras significativas."""
            from decimal import Decimal, localcontext

            def formatComponent(value, imaginary=False):
                if value == 0:
                    return "0"
                if imaginary and value == 1:
                    return "j"
                if imaginary and value == -1:
                    return "-j"
                if value.is_real is not True or value.is_finite is not True:
                    raise ValueError("Expected a finite real number")

                with localcontext() as context:
                    context.prec = 15
                    number = +Decimal(f"{sp.N(value, 20)}")
                    if number.is_zero():
                        return "0"
                    if abs(number) >= Decimal("1e15") or abs(number) <= Decimal("1e-15"):
                        mantissa, exponent = format(number, ".14E").split("E")
                        text = mantissa.rstrip("0").rstrip(".") + f"e{int(exponent)}"
                    else:
                        text = format(number, "f")
                        if "." in text:
                            text = text.rstrip("0").rstrip(".")

                return text + "j" if imaginary else text

            if self.imag == 0:
                return formatComponent(self.real)
            if self.real == 0:
                return formatComponent(self.imag, imaginary=True)
            sign = "-" if self.imag.is_negative else "+"
            return (
                formatComponent(self.real)
                + sign
                + formatComponent(abs(self.imag), imaginary=True)
            )

        def getStr(self):
            return self.__formatComplex()

    # -----------------------------------------------------
    # Constantes numéricas
    # -----------------------------------------------------
    def __init__(self):
        self.__mode = CALCULATE_MODE
        self.__last_result = 0
        
        self.__math_vars = {
            "x": 10,
            "y": 11,
            "z": 12
        }

        self.__FUNCTIONS = {
            "A": 1,
            "B": 2,
            "C": 3,
            "D": 4,
            "F": 6,
            "G": 7,
            
            "pi": sp.pi,
            "e": sp.E,
            "E": sp.E,
            "j": sp.I,
            "I": sp.I,

            "ans": 0,

            "sin": sp.sin,
            "cos": sp.cos,
            "tan": sp.tan,
            "asin": sp.asin,
            "acos": sp.acos,
            "atan": sp.atan,

            "log": self.log_b,
            "exp": sp.exp,

            "abs": sp.Abs,
            "Abs": sp.Abs,
            "sqrt": sp.sqrt,
            "factorial": sp.factorial,
            "arg": sp.arg,
            "mcd": sp.igcd,
            "mcm": sp.ilcm,
            "baseN": self.baseNum,
    
            "equa": sp.Eq,
            "rem": self.res,
            #"fun": self.fun,
            "delta": self.diracDelta,
            "theta": sp.Heaviside,
            "ramp": self.ramp,
            "pulse": self.pulse,
            "fourier": sp.fourier_transform,
            "laplace": self.laplace,
            "invFourier": sp.inverse_fourier_transform,
            "invLaplace": sp.inverse_laplace_transform,
            "taylor": self.taylor
        }

    def getEngineComplex(self, string):
        number = self.ComplexNumber(string)
        return number.getStr()
    
    # -----------------------------------------------------
    # Cambio de modo
    # -----------------------------------------------------
    def setMode(self, mode):
        self.__mode = mode

    def getMode(self):
        return self.__mode

    def storeConstant(self, name:str, value:str):
        value = sp.sympify(value, locals=self.__FUNCTIONS)
        #value = self.evaluate2(value)
    
        if name in "ABCDFG":
            self.__FUNCTIONS[name] = value

        elif name in "xyz":
            self.__math_vars[name] = value
    
    def calculate(self, expression: str):
        """Evaluate a LaTeX expression and make the operations."""

        expression = expression.replace("\\operatorname{ans}", "\\operatorname{\\mathrm{ans}}\\left(\\right)")

        for operation_name in ["ans", "rem", "baseN", "gcd", "lcm", "arg", "fun", "equa", "ramp", "pulse", "fourier", "laplace", "invFourier", "invLaplace", "taylor"]:
            original_text = "operatorname{\\mathrm{" + f"{operation_name}" + r"}}"
            expression = expression.replace(original_text, operation_name)

        for operation_name in ["\\theta", "\\delta"]:
            original_text = "\\operatorname{\\mathrm{" + f"{operation_name}" + r"}}"
            expression = expression.replace(original_text, operation_name)

        #print(f"Expresion sin operatorname: {expression}")
        
        expression = expression.replace(r"\ln", r"\log_{e}")
        expression = expression.replace(r"\%", r"\cdot{0.01}")
        expression = expression.replace(r"δ\left", r"\delta\left")
        expression = expression.replace(r"u\left", r"\theta\left")
                
        # If operation is base, make a diferent parsing without latex. Otherwise, convert LaTeX
        if expression.startswith("\\baseN") and expression.endswith(")"):
            expression = expression.replace("\\","")
            expression = expression.replace("left","")
            expression = expression.replace("right","")
            expression = expression.replace("}{","/").replace("{","").replace("}","")
          

        else:
            expression = str(parse_latex(expression)).strip()

        #print(f"Expression parseado: {expression}")

        if expression.startswith("fun(") and expression.endswith(")"):
            expression_replaced = expression[:4] + "'" + expression[4:-1] + "'" + ")"
            expression = expression_replaced

        # If expression doesn´t parse correctly
        if "operatorname" in expression:
            return

        expression = expression.replace("ans", f"{self.__FUNCTIONS["ans"]}")
        # Working in Calculate mode
        if self.__mode == CALCULATE_MODE:
            result = sp.sympify(expression, locals=self.__FUNCTIONS | self.__math_vars,rational=True)
            # Los resultados no finitos se comunican como Math Error.
            if result in (sp.nan, sp.zoo, sp.oo, -sp.oo) or getattr(result, "is_finite", None) is False:
                raise ZeroDivisionError("Undefined or infinite result")

            # Reconocer ceros simbólicos en expresiones exactas pequeñas.
            if (
                isinstance(result, sp.Expr)
                and result.is_zero is None
                and not result.has(sp.Float)
                and result.has(sp.sin, sp.cos, sp.sinh, sp.cosh, sp.exp)
                and sp.count_ops(result) <= 80
            ):
                simplified = sp.simplify(result)
                if simplified.is_zero is True:
                    result = sp.S.Zero

            result_str = str(result)
            result_str = result_str.replace("E", "e")

            #self.__FUNCTIONS["ans"] = sp.N(result, 50)
            self.__FUNCTIONS["ans"] = result
            

            try:
                return self.ComplexNumber(result).getStr()
            except ValueError:
                # Algunos valores complejos requieren una aproximación para
                # mostrarse. Ans conserva el resultado original de SymPy.
                approximate = sp.N(result, 50)
                if approximate in (sp.nan, sp.zoo, sp.oo, -sp.oo) or getattr(approximate, "is_finite", None) is False:
                    raise ZeroDivisionError("Undefined or infinite result")
                return self.ComplexNumber(approximate).getStr()

        # Working in Expression mode
        if self.__mode == ADVANCED_MODE:
            # Si la operacion es un base(), se evalua y opera sin sympify
            if expression.startswith("baseN(") and expression.endswith(")"):
                # Put the '' in the number, so sympy can interpretate it as a string
                first_coma = expression.index(",")
                expression_args_stringfied = expression[:6] + "'" + expression[6:first_coma] + "'" + expression[first_coma:] 

                locals_dict = {"baseN": self.baseNum}
                result = eval(expression_args_stringfied, {"__builtins__": {}}, locals_dict)
                return result

            # Operar con equa()
            if expression.startswith("equa(") and expression.endswith(")"):
                #expression_args_stringfied = expression[:5] + "'" + expression[5:-1] + "'" + ")"
                #expression = expression_args_stringfied
                equation = sp.sympify(expression, locals=self.__FUNCTIONS,rational=True)
                result = sp.solve(equation)
                return result

            '''
            if expression.startswith("laplace(") and expression.endswith(")"):
                result = sp.sympify(expression, locals=self.__FUNCTIONS,rational=True)
                return result
            '''
            
            result = sp.sympify(expression, locals=self.__FUNCTIONS,rational=True).doit()
            
            if str(result).lower() != "zoo" and str(result).lower() != "nan" and str(result).lower() != "inf":
                self.__FUNCTIONS["ans"] = result
                

            result = str(result)
            
            result = result.replace("I", "j")
            result = result.replace("jntegral", "Integral")
            result = result.replace("jnverse", "inverse")
            result = result.replace("zoo", f"{sp.oo}")
            result = result.replace("inf", f"{sp.oo}")
            

            return result

    def getLastResult(self):
        return self.__FUNCTIONS["ans"]

    #################################################################################################################
    # ENGINE MATHEMATICAL OPERATIONS
            
    @staticmethod
    def log_b(value, b = sp.E):
        if b != 0 and b != 1:
            result = sp.log(value, b)
            if str(result) != "zoo":
                return result
    
    @staticmethod
    def res(a, b):
        a = int(a)
        b = int(b)
        return a%b

    @staticmethod
    def ramp(t: float):
        return t*sp.Heaviside(t)

    @staticmethod
    def pulse(t: float):
        return sp.Heaviside(t + sp.Rational(1, 2)) - sp.Heaviside(t - sp.Rational(1, 2))

    @staticmethod
    def diracDelta(t: float):
        if t == 0:
            return sp.oo
        else:
            return sp.DiracDelta(t)
    '''
    def fun(self, operation:str):
        #result = sp.sympify(operation, locals=self.__FUNCTIONS | self.__math_vars,rational=True).doit()
        #result = sp.N(result, 50)
        expr_A = str(self.__FUNCTIONS["A"])
        expr_B = str(self.__FUNCTIONS["B"])
        expr_C = str(self.__FUNCTIONS["C"])
        expr_D = str(self.__FUNCTIONS["D"])
        #expr_E = str(self.__FUNCTIONS["E"])
        expr_F = str(self.__FUNCTIONS["F"])
        const_x = str(self.__math_vars["x"])
        const_y = str(self.__math_vars["y"])
        const_z = str(self.__math_vars["z"])

        operation = operation.replace("A", expr_A)
        operation = operation.replace("B", expr_B)
        operation = operation.replace("C", expr_C)
        operation = operation.replace("D", expr_D)
        #operation = operation.replace("E", expr_E)
        operation = operation.replace("F", expr_F)

        operation = operation.replace("x", const_x)
        operation = operation.replace("y", const_y)
        operation = operation.replace("z", const_z)

        return operation
    '''

    def baseOperation(self, operation, input_base: int, output_base: int = 10):
        operators = ["+", "-", "*", "/", "^"]
        numbers = []
        operation_operators = []
        current_number = ""
        operation = operation.replace(" ","")
        operation = operation.replace("**", "^")

        for character in operation:
            if character in operators:
                if not current_number:
                    raise ValueError("Número inválido.")

                numbers.append(current_number)
                operation_operators.append(character)

                current_number = ""

            else:
                current_number += character

        if not current_number:
            raise ValueError("Número inválido.")

        numbers.append(current_number)

        # Convertir todos los números a base 10
        decimal_numbers = []
        for number in numbers:
            decimal_number = self.baseNum(number,input_base,10)
            #decimal_numbers.append(sp.sympify(decimal_number))
            decimal_numbers.append(float(decimal_number))

        # Realizar las operaciones
        result = decimal_numbers[0]

        for index, operator in enumerate(operation_operators):
            number = decimal_numbers[index + 1]

            if operator == "+":
                result += number

            elif operator == "-":
                result -= number

            elif operator == "*":
                result *= number

            elif operator == "/":
                if number == 0:
                    raise ZeroDivisionError("No se puede dividir por cero.")

                result /= number

            elif operator == "^":
                result **= number

        # Convertir el resultado a la base de salida
        return self.baseNum(result, 10,output_base)
    
    @staticmethod
    def baseNum(number: str, input_base: int, output_base: int = 10):
        digits = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "A", "B", "C", "D", "E", "F"]
        if input_base == output_base:
            return number

        if not isinstance(input_base, int) or not isinstance(output_base, int):
            raise TypeError("Las bases deben ser números enteros.")

        if not 2 <= input_base <= 16:
            raise ValueError("La base de entrada debe estar entre 2 y 16.")

        if not 2 <= output_base <= 16:
            raise ValueError("La base de salida debe estar entre 2 y 16.")

        number = str(number).upper()
        number = number.replace(" - ","")
        negative = number.startswith("-")

        if negative:
            number = number[1:]

        if not number:
            raise ValueError("Número inválido.")

        if number.count(".") > 1:
            raise ValueError("Número inválido.")

        parts = number.split(".")
        integer_part = parts[0]
        fraction_part = parts[1] if len(parts) == 2 else ""

        if integer_part == "":
            integer_part = "0"

        # ---------------------------------
        # Conversión de la parte entera
        # ---------------------------------
        integer_value = 0

        for digit in integer_part:
            if digit not in digits:
                raise ValueError(f"Dígito inválido: {digit}")

            digit_value = digits.index(digit)

            if digit_value >= input_base:
                raise ValueError(f"El dígito {digit} no pertenece a la base {input_base}.")

            integer_value = integer_value * input_base + digit_value

        # ---------------------------------
        # Conversión de la parte fraccionaria
        # ---------------------------------
        fraction_value = sp.Rational(0)
        power = input_base

        for digit in fraction_part:

            if digit not in digits:
                raise ValueError(f"Dígito inválido: {digit}")

            digit_value = digits.index(digit)

            if digit_value >= input_base:
                raise ValueError(f"El dígito {digit} no pertenece a la base {input_base}.")

            fraction_value += sp.Rational(digit_value, power)

            power *= input_base

        # Número completo en base 10
        decimal_value = (sp.Integer(integer_value)+ fraction_value)

        # ---------------------------------
        # Conversión de la parte entera a la base de salida
        # ---------------------------------
        output_integer = integer_value

        if output_integer == 0:
            result_integer = "0"

        else:
            result_integer = ""
            while output_integer > 0:
                remainder = output_integer % output_base

                result_integer = digits[remainder] + result_integer

                output_integer //= output_base

        # ---------------------------------
        # Conversión de la parte fraccionaria
        # ---------------------------------
        fraction_value = decimal_value - integer_value
        result_fraction = ""

        precision = 16
        for _ in range(precision):

            if fraction_value == 0:
                break

            fraction_value *= output_base
            digit_value = int(fraction_value)
            result_fraction += digits[digit_value]
            fraction_value -= digit_value

        # ---------------------------------
        # Construcción del resultado
        # ---------------------------------
        result = result_integer
        if result_fraction:
            result += "." + result_fraction

        if negative:
            result = "-" + result

        return result

    @staticmethod
    def equationSystem(tup_eqs, tup_vars):
        eqs = list(tup_eqs)
        results: dict = sp.solve(eqs, tup_vars, dict=True)

        variables = list(results.keys())
        result_str = ""
        for var in variables:
            result_str += f"{var} = " + "{"
            for result in results:
                result_str += f"{result},"
            result_str = "}"

        return result_str

    @staticmethod
    def laplace(func, in_var, out_var):
        result = sp.laplace_transform(func, in_var, out_var)
        return result[0]

    @staticmethod
    def inverseLaplace(func, in_var, out_var):
        result = sp.inverse_laplace_transform(func, in_var, out_var, noconds=True)
        return result

    @staticmethod
    def inverseFourier(func, in_var, out_var):
        result = sp.inverse_fourier_transform(func, in_var, out_var, noconds=True)
        return result

    @staticmethod
    def taylor(expression, variable, center, terms):
        result = expression.series(variable, x0=center,n=terms).removeO()
        result = sp.collect(result, variable - center)
        return result
    
#########################################################################################################################################
if __name__ == "__main__":
    calc = CalculatorEngine()

    result = calc.ComplexNumber("e").getStr()
    print(result)
