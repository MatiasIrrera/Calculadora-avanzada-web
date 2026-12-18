import sympy as sp
from sympy.parsing.latex import parse_latex
from ast import literal_eval
from re import match

CALCULATE_MODE = "Calculate"
ADVANCED_MODE = "Advanced"

class CalculatorEngine:
    """First-stage evaluator for basic complex-number expressions."""
    # -----------------------------------------------------
    # Constantes numéricas
    # -----------------------------------------------------
    def __init__(self):
        self.__mode = CALCULATE_MODE
        self.last_result = 0
        self.show_decimal = True
        self.polar_form = False

        self.math_vars = {
            "x": 10,
            "y": 11,
            "z": 12
        }

        self.FUNCTIONS = {
            #"@": self.ans,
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

            #"ln": self.ln,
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
    # -----------------------------------------------------
    # Cambio de modo
    # -----------------------------------------------------
    def setMode(self, mode):
        self.__mode = mode

    def getMode(self):
        return self.__mode

    def storeConstant(self, name:str, value:str):
        value = sp.sympify(value, locals=self.FUNCTIONS)
        #value = self.evaluate2(value)
    
        if name in "ABCDFG":
            self.FUNCTIONS[name] = value

        elif name in "xyz":
            self.math_vars[name] = value
    
    def evaluate2(self, expression: str):
        """Evaluate a LaTeX expression and make the operations."""
        # Reemplazar el símbolo de último resultado antes de parsear LaTeX.
        '''
        if "@" in expression:
            if self.__mode == ADVANCED_MODE:
                last_result = sp.sympify(self.FUNCTIONS["ans"], locals=self.FUNCTIONS,rational=True).doit()
            elif self.__mode == CALCULATE_MODE:
                last_result = sp.sympify(self.FUNCTIONS["ans"], locals=self.FUNCTIONS | self.math_vars,rational=True)

            #expression = expression.replace("@", sp.latex(self.FUNCTIONS["ans"]))
            expression = expression.replace("exp", "e**")
            expression = expression.replace("@", f"({sp.latex(last_result, ln_notation=True, imaginary_unit='j')})")
        '''
        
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
            #print(f"Expresion detectada como baseN")
            expression = expression.replace("\\","")
            expression = expression.replace("left","")
            expression = expression.replace("right","")
            expression = expression.replace("}{","/").replace("{","").replace("}","")
            #print(f"sin latex: {expression}")

        else:
            expression = str(parse_latex(expression)).strip()

        print(f"Expression parseado: {expression}")

        if expression.startswith("fun(") and expression.endswith(")"):
            expression_replaced = expression[:4] + "'" + expression[4:-1] + "'" + ")"
            expression = expression_replaced

        # If expression doesn´t parse correctly
        if "operatorname" in expression:
            return

        # Working in Calculate mode
        if self.__mode == CALCULATE_MODE:
            #print(expression)
            result = sp.sympify(expression, locals=self.FUNCTIONS | self.math_vars,rational=True)
            #print(f"resultado actual {result}")
            result_str = str(result)
            result_str = result_str.replace("E", "e")

            #self.FUNCTIONS["ans"] = sp.N(result, 50)
            self.FUNCTIONS["ans"] = sp.N(result, 50)
            self.show_decimal = True

            return self._format_complex(sp.N(result, 50))

        # Working in Expression mode
        if self.__mode == ADVANCED_MODE:
            # Si la operacion es un base(), se evalua y opera sin sympify
            if expression.startswith("baseN(") and expression.endswith(")"):
                # Put the '' in the number, so sympy can interpretate it as a string
                first_coma = expression.index(",")
                expression_args_stringfied = expression[:6] + "'" + expression[6:first_coma] + "'" + expression[first_coma:] 
                #print(expression_args_stringfied)

                locals_dict = {"baseN": self.baseNum}
                print(f"Expresion en base: {expression}")
                result = eval(expression_args_stringfied, {"__builtins__": {}}, locals_dict)
                return result

            # Operar con equa()
            if expression.startswith("equa(") and expression.endswith(")"):
                #expression_args_stringfied = expression[:5] + "'" + expression[5:-1] + "'" + ")"
                #expression = expression_args_stringfied
                equation = sp.sympify(expression, locals=self.FUNCTIONS,rational=True)
                result = sp.solve(equation)
                return result
            
            if expression.startswith("laplace(") and expression.endswith(")"):
                result = sp.sympify(expression, locals=self.FUNCTIONS,rational=True)
                return result

            if expression.startswith("diffeq(") and expression.endswith(")"):
                result = sp.sympify(expression, locals=self.FUNCTIONS,rational=True)
                return result

            if expression.startswith("rem(") and expression.endswith(")"):
                result = sp.sympify(expression, locals=self.FUNCTIONS,rational=True)
                return result
            
            result = sp.sympify(expression, locals=self.FUNCTIONS,rational=True).doit()
            
            if str(result).lower() != "zoo" and str(result).lower() != "nan" and str(result).lower() != "inf":
                #self.FUNCTIONS["ans"] = result
                self.FUNCTIONS["ans"] = result
                self.show_decimal = True

            result = str(result)
            
            result = result.replace("I", "j")
            result = result.replace("jntegral", "Integral")
            result = result.replace("jnverse", "inverse")
            result = result.replace("zoo", f"{sp.oo}")
            result = result.replace("inf", f"{sp.oo}")
            

            return result
        
    def phase(self, value):
        value = sp.sympify(
            value,
            locals=self.FUNCTIONS
        )

        real_part = sp.re(value)
        imaginary_part = sp.im(value)

        return sp.atan2(
            imaginary_part,
            real_part
        )

    def ans(self):
        "Returns the last result"
        if self.FUNCTIONS["ans"] != None:
            return sp.simplify(self.FUNCTIONS["ans"])
        else:
            return sp.simplify("0")

    def showLastResult(self):
        print(self.FUNCTIONS["ans"])

    def getLastResult(self):
        return self.FUNCTIONS["ans"]

    # -----------------------------------------------------
    # Formateo complejo
    # -----------------------------------------------------

    
    def _format_complex(self, value_expr):
        "Format a complex number"
        value_format_str = str(value_expr).replace("*i","j").replace("*I","j").replace(" ", "").replace("*j","j")

        #If number is bj+a, this change to a+bj
        if self.__mode == CALCULATE_MODE:
            value_ordened = eval(value_format_str, self.FUNCTIONS | self.math_vars)
        elif self.__mode == ADVANCED_MODE:
            value_ordened = eval(value_format_str, self.FUNCTIONS)

        print(value_ordened)
        value = complex(value_ordened) 
        #print(value)

        #real = round(value.real, 10)
        #imag = round(value.imag, 10)
        real = value.real
        imag = value.imag

        # Tolerancia para evitar errores de punto flotante.
        tolerance = 1e-12

        # Si la parte imaginaria es prácticamente cero,
        # mostramos únicamente la parte real.
        
        if abs(imag) < tolerance:
            return CalculatorEngine._format_number(real)

        # Si la parte real es prácticamente cero,
        # mostramos solamente la parte imaginaria.
        if abs(real) < tolerance:
            return CalculatorEngine._format_imaginary(imag)
        
        real_text = CalculatorEngine._format_number(real)

        imag_text = CalculatorEngine._format_number(abs(imag))

        if imag_text == "1":
            imag_text = "j"

        else:
            imag_text += "j"

        if imag >= 0:
            sign = "+"

        else:
            sign = "-"

        #return (f"{real_text}" f"{sign}" f"{imag_text}")
        result = f"{real_text}{sign}{imag_text}"
        
        return result

    @staticmethod
    def _format_imaginary(value: float):
        "Format an imaginary number"
        if abs(value - 1) < 1e-12:
            return "j"

        if abs(value + 1) < 1e-12:
            return "-j"

        return (CalculatorEngine._format_number(value) + "j")

    @staticmethod
    def _format_number(value:float):
        "Format a float"
        #print(f"valor en format_number: {value}")
        if value == 0:
            return "0"

        # Si el número es prácticamente entero,
        # no mostramos .0.   
        if abs(value) >= 1e16 or abs(value) <= 1e-4:
            result = f"{value:.2e}"
            #print(f"numero en not.cientifica {result}")
            return result


        #if abs(value - round(value)) < 1e-12:
        #    result = str(int(round(value)))
        #    print(f"numero :{result}")
        #    return result

        if abs(value - round(value)) == 0:
            result = str(int(round(value)))
            #print(f"numero :{result}")
            return result
        # Limitamos la representación visual
        # para evitar cantidades absurdamente largas.
        
        #return num
        return f"{value:.15g}"
        

    #################################################################################################################
    # ENGINE MATHEMATICAL OPERATIONS
    '''
    @staticmethod
    def ln(value):
        print("Logaritmo natural")
        if value > 0:
            return sp.log(value)
    '''
            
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
        #result = sp.sympify(operation, locals=self.FUNCTIONS | self.math_vars,rational=True).doit()
        #result = sp.N(result, 50)
        expr_A = str(self.FUNCTIONS["A"])
        expr_B = str(self.FUNCTIONS["B"])
        expr_C = str(self.FUNCTIONS["C"])
        expr_D = str(self.FUNCTIONS["D"])
        #expr_E = str(self.FUNCTIONS["E"])
        expr_F = str(self.FUNCTIONS["F"])
        const_x = str(self.math_vars["x"])
        const_y = str(self.math_vars["y"])
        const_z = str(self.math_vars["z"])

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
                raise ValueError(
                    f"El dígito {digit} no pertenece a la base {input_base}."
                )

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
        # Conversión de la parte entera
        # a la base de salida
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
    
    result = calc.evaluate2("\\operatorname{\\mathrm{sin}")
    print(result)
    

    