import sqlite3
from dataclasses import dataclass

DATABASE_FILE = "calculator.db"

@dataclass
class Button:
    text_content: str 
    text_display: str 
    calculate_mode: bool 
    advanced_mode: bool

def __exeQuery(query: str, args: tuple = ()):
    fetch = []
    connection = sqlite3.connect(DATABASE_FILE)
    cursor = connection.cursor()

    try:
        cursor.execute(query, args)
        connection.commit()
        fetch = cursor.fetchall()
        connection.close()

    except Exception as ex:
        print(str(ex))
        connection.close()

    return fetch

def isBaseEmpty():
    try:
        result = __exeQuery("SELECT COUNT(*) FROM Buttons;")
        return len(result) == 0
    
    except:
        return True

def createDatabase():
    __exeQuery("""
        CREATE TABLE IF NOT EXISTS Buttons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            text_content TEXT NOT NULL,
            text_display TEXT,
            calculate_mode BOOLEAN NOT NULL,
            advanced_mode BOOLEAN NOT NULL
        )
    """)   
    __exeQuery("""
        CREATE TABLE IF NOT EXISTS Other_functions(
            id_function INTEGER PRIMARY KEY AUTOINCREMENT,
            text_content TEXT NOT NULL,
            text_display TEXT NOT NULL,
            calculate_mode BOOLEAN NOT NULL,
            advanced_mode BOOLEAN NOT NULL
        );
    """)

def insertButton(text_content, text_display, calculate_mode, advanced_mode):
    __exeQuery("""INSERT INTO Buttons (text_content, text_display, calculate_mode, advanced_mode) VALUES (?, ?, ?, ?)""", (text_content, text_display, calculate_mode, advanced_mode))

def getButton(text_content: str) -> Button:
    register_button = __exeQuery("""SELECT text_content, text_display, calculate_mode, advanced_mode FROM Buttons WHERE text_content = ?""", (text_content,))
    if register_button:
        tuple_button = register_button[0]
        button = Button(tuple_button[0], tuple_button[1], bool(tuple_button[2]), bool(tuple_button[3]))

        return button

def getAllButtons():
    connection = sqlite3.connect(DATABASE_FILE)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            id,
            text_content,
            text_display,
            calculate_mode,
            advanced_mode
        FROM Buttons
        ORDER BY id
    """)

    buttons = cursor.fetchall()

    connection.close()

    return buttons

def getAllOtherFunctions():
    connection = sqlite3.connect(DATABASE_FILE)
    cursor = connection.cursor()
    
    cursor.execute("""
        SELECT
            id_function,
            text_content,
            text_display,
            calculate_mode,
            advanced_mode
        FROM Other_functions
        ORDER BY text_content ASC;
    """)

    functions = cursor.fetchall()
    connection.close()

    return functions

def insertAllButtons():
    ''' Saves all the information in the buttons table  '''
    buttons_registers = [
        ('df/dx', '\\frac{d}{dx}\\left(\\placeholder{}\\right)', 0, 1),
        ('ₐ∫ᵇ f dx', '\\int_{\\placeholder{}}^{\\placeholder{}}\\left(\\placeholder{}\\right)dx', 0, 1),
        ('x!', '!', 1, 1),
        ('Σ', '\\sum_{x=0}^{\\placeholder{}}\\left(\\placeholder{}\\right)', 0, 1),
        ('∏', '\\prod_{x=1}^{\\placeholder{}}\\left(\\placeholder{}\\right)', 0, 1),
        ('equa', '\\operatorname{equa}\\left(\\placeholder{}\\right)', 0, 1),
        ('base', '\\operatorname{base}\\left(\\placeholder{}\\right)', 0, 1),
        ('sin', '\\sin\\left(\\placeholder{}\\right)', 1, 1),
        ('cos', '\\cos\\left(\\placeholder{}\\right)', 1, 1),
        ('tan', '\\tan\\left(\\placeholder{}\\right)', 1, 1),
        ('|x|', '|\\placeholder{}|', 1, 1),
        ('ln', '\\ln\\left(\\placeholder{}\\right)', 1, 1),
        ('sin⁻¹', '\\arcsin\\left(\\placeholder{}\\right)', 1, 1),
        ('cos⁻¹', '\\arccos\\left(\\placeholder{}\\right)', 1, 1),
        ('tan⁻¹', '\\arctan\\left(\\placeholder{}\\right)', 1, 1),
        ('√x', '\\sqrt{\\left(\\placeholder{}\\right)}', 1, 1),
        ('eⁿ', 'e^\\placeholder{}', 1, 1),
        ('x', 'x', 1, 1),
        ('y', 'y', 1, 1),
        ('z', 'z', 1, 1),
        ('xⁿ', '^{\\left(\\placeholder{}\\right)}', 1, 1),
        ('x²', '^2', 1, 1),
        ('A', 'A', 1, 1),
        ('B', 'B', 1, 1),
        ('C', 'C', 1, 1),
        ('logᵦ', '\\log_{\\placeholder{}}\\left(\\placeholder{}\\right)', 1, 1),
        ('x⁻¹', '\\frac{1}{\\placeholder{}}', 1, 1),
        ('D', 'D', 1, 1),
        ('E', 'E', 1, 1),
        ('F', 'F', 1, 1),
        (',', ',', 1, 1),
        ('res', '\\operatorname{res}\\left(\\placeholder{}\\right)', 1, 0),
        ('%', '\\%', 1, 1),
        ('gcd', '\\operatorname{gcd}\\left(\\placeholder{}\\right)', 1, 1),
        ('lcm', '\\operatorname{lcm}\\left(\\placeholder{}\\right)', 1, 1),
        ('(', '(', 1, 1),
        (')', ')', 1, 1),
        ('π', '\\pi', 1, 1),
        ('e', 'e', 1, 1),
        ('j', 'j', 1, 1),
        ('DEL', None, 1, 1),
        ('AC', None, 1, 1),
        ('7', '7', 1, 1),
        ('8', '8', 1, 1),
        ('9', '9', 1, 1),
        ('÷', '\\frac{\\placeholder{}}{\\placeholder{}}', 1, 1),
        ('×', '⋅', 1, 1),
        ('4', '4', 1, 1),
        ('5', '5', 1, 1),
        ('6', '6', 1, 1),
        ('+', '+', 1, 1),
        ('−', '-', 1, 1),
        ('1', '1', 1, 1),
        ('2', '2', 1, 1),
        ('3', '3', 1, 1),
        ('Ans', '@', 1, 1),
        ('=', None, 1, 1),
        ('0', '0', 1, 1),
        ('.', '.', 1, 1),
        ('×10ˣ', '\\cdot10^{\\placeholder{}}', 1, 1),
        ('∫f dx', '\\int\\left(\\placeholder{}\\right)dx', 0, 1),
        ('∞', '\\infty', 0, 1),
        ('lim_x→x₀', '\\lim_{\\placeholder{}\\to\\placeholder{}}\\left(\\placeholder{}\\right)', 0, 1),
        ('arg', '\\operatorname{arg}\\left(\\placeholder{}\\right)', 1, 1),
        ('fun', '\\operatorname{fun}\\left(\\placeholder{}\\right)', 1, 0),
        ('taylor', '\\operatorname{taylor}\\left(\\placeholder{}\\right)', 0, 1)
    ]

    for button in buttons_registers:
        text_content = button[0]
        text_display = button[1]
        calculate_mode = button[2]
        advanced_mode = button[3]
        insertButton(text_content, text_display, calculate_mode, advanced_mode)

def insertAllFunctions():
    funcs_registers = [
        ('Unit Step', 'operatorname{θ}\\left(\\placeholder{}\\right)', 1, 1),
        ('Dirac Delta', 'operatorname{δ}\\left(\\placeholder{}\\right)', 1, 1),
        ('Ramp function', 'operatorname{ramp}\\left(\\placeholder{}\\right)', 1, 1),
        ('Fourier Transform', 'operatorname{fourier}\\left(\\placeholder{}\\right)', 0, 1),
        ('Laplace Transform', 'operatorname{laplace}\\left(\\placeholder{}\\right)', 0, 1),
        ('Unit Pulse', 'operatorname{pulse}\\left(\\placeholder{}\\right)', 1, 1),
        ('Inv Fourier Transform', '\\operatorname{invFourier}\\left(\\placeholder{}\\right)', 0, 1),
        ('Inv Laplace Transform', '\\operatorname{invLaplace}\\left(\\placeholder{}\\right)', 0, 1)
    ]

    for func in funcs_registers:
        text_content = func[0]
        text_display = func[1]
        calculate_mode = func[2]
        advanced_mode = func[3]
        __exeQuery("""INSERT INTO Other_functions (text_content, text_display, calculate_mode, advanced_mode) VALUES (?, ?, ?, ?)""", (text_content, text_display, calculate_mode, advanced_mode))

if __name__ == "__main__":
    with open("funciones.txt", "w", encoding="utf-8") as archivo:
        for register in getAllOtherFunctions():
            archivo.write(f"{register},\n")
    