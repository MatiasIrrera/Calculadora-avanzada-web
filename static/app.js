let last_result //Save the last result for store in constants
let buttonsData = []; //Save all the loaded buttons
let otherFunctionsData = [] //Save all the extra functions

class CalculatorDisplay {
    constructor(expressionElement, resultElement) {
        this.expression = expressionElement;
        this.result = resultElement;
        this.defaultResult = "0";
        this.expression.addEventListener("beforeinput", (event) => this.handleBeforeInput(event));
        this.expression.addEventListener("keydown", (event) => this.handleKeydown(event));
    }
    
    // INICIALIZACIÓN
    initialize() {
        this.result.textContent = this.defaultResult;
    }

    // CONVERTIR TECLAS
    handleKeydown(event) {
        const key = event.key;
        const conversions = {
            "p": "\\pi",
            "P": "\\pi",
            "J": "j",
            "*": "\\cdot"
            //"(": "("
        };
        //console.log(event.key)
        if (key in conversions) {
            event.preventDefault();
            this.write(conversions[key]);
        }
    } 

    // VALIDAR ENTRADA
    handleBeforeInput(event) {
        this.set_result("");
        
        if (!event.inputType.startsWith("insert") || event.data == null)
            return;
        
        //console.log(event.data);
        
        if (event.data == "\\left(\\right?"){
            event.preventDefault();
            expressionDisplay.insert("\\left(");
            return;
        }
        
        //const invalid_keyboard_characters = " abcdfghiklmnopqrstuvwEHIKLMNOQRSTUVWXYZ#*$&@_;:?¿¡~`=[]{}ç'\"<>"
        //const valid_keyboard_characters = "0123456789.+-*/pPjJeπxyzABCDFG()%\\"

        for(let i=0; i < buttonsData.length; i++){
            if ((buttonsData[i].text_display == event.data))
                return;
        }
        for(let i=0; i < otherFunctionsData.length; i++){
            if ((otherFunctionsData[i].text_display == event.data))
                return;
        }
        event.preventDefault()
        //if (invalid_keyboard_characters.includes(event.data))
        //    event.preventDefault();
        //if (!(valid_keyboard_characters.includes(event.data) || event.data == "\\pi" || event.data == "\\cdot"))
        //    event.preventDefault();
        return;
    }

    // AGREGAR CARACTERES
    write(text) {
        this.expression.insert(text);
        this.focus();
    }
    // BORRAR CARACTERES
    delete() {
        this.expression.executeCommand("deleteBackward");
        this.focus();
    }

    // LIMPIAR CALCULADORA
    clear() {
        this.expression.value = "";
        this.result.textContent = this.defaultResult;
        this.focus();
    }
    
    // ESTABLECER EXPRESIÓN
    set_expression(text) {
        const previousValue = this.expression.value;
        this.expression.value = text;

        if (!this.expression.checkValidity()) {
            this.expression.value = previousValue;
            return false;
        }

        this.expression.setSelectionRange(text.length, text.length);
        this.focus();

        return true;
    }
    
    // OBTENER EXPRESIÓN
    get_expression() {
        return this.expression.value;
    }
    
    // ESTABLECER RESULTADO
    set_result(value) {
        this.result.textContent = value;
    }
    
    // OBTENER RESULTADO
    get_result() {
        return this.result.textContent;
    }
    
    // MOSTRAR ERROR
    show_error(message) {
        this.result.textContent = message;
    }

    // ENFOCAR EXPRESSION
    focus() {
        this.expression.focus();
    }
}
///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

// BUTTON MATRIX (in order of position)
const BUTTON_MATRIX = [
        ["lim_x→x₀", "df/dx","∫f dx", "ₐ∫ᵇ f dx", "dx"],
        ["Σaₙ", "∏aₙ", "∞", "equa", "taylor"],
        ["x!", "logᵦ", "ln", "|x|", "arg"],
        ["gcd", "lcm", "sin", "cos", "tan"],
        ["rem", "eⁿ", "sin⁻¹", "cos⁻¹", "tan⁻¹" ],
        ["x⁻¹" , "xⁿ", "x", "y", "z"],
        ["√x", "x²", "A", "B", "C",],
        [",", "×10ˣ", "D", "F", "G"],
        ["DEL", "AC","π", "e", "j"],
        ["(", ")", "7", "8", "9"],
        ["÷", "×", "4", "5", "6"],
        ["+", "−", "1", "2", "3"],
        ["%", "=", "0", ".", "Ans"],
    ]



// MODE SELECTOR ELEMENT
const modeSelect = document.getElementById("mode");

// =========================
// DISPLAY
// =========================
const expressionDisplay = document.getElementById("expression");
const resultDisplay = document.getElementById("result");
const display = new CalculatorDisplay(expressionDisplay, resultDisplay);

// MATH-FIELD EXPRESSION DISPLAY
expressionDisplay.inlineShortcuts = {}; // Desactiva los comandos de calculos en linea
expressionDisplay.menuItems = []; // Desactiva el menu para insertar elementos como matrices, simbolos, etc
expressionDisplay.addEventListener('paste', e => e.preventDefault()); // Evita que se pegue un texto en el display

/*
// HIDE RED BUTTONS
modeSelect.addEventListener("change", () => {
    const red_buttons = document.querySelectorAll(".red-color")

    console.log(red_buttons)
    red_buttons.forEach(button => {
        if (modeSelect.value === "Advanced")
            button.removeAttribute("hidden")
        else
            button.setAttribute("hidden", true)
    })
    
})
*/

// =========================
// BUTTONS AND FUNCTIONS
// =========================
const buttonsContainer = document.getElementById("buttons");
const otherFunctionsMenu = document.querySelector(".other-functions-menu");

async function loadButtons() {
    try {
        const response = await fetch("/api/buttons");

        if (!response.ok) {
            setStatus("ERROR: No se pudieron cargar los botones.")
            throw new Error("No se pudieron cargar los botones.");
        }

        buttonsData = await response.json();
        setStatus("Ready");

    } catch (error) {
        setStatus(error.message);
    }
}

async function loadOtherFunctions() {
    try {
        const response = await fetch("/api/other_functions");

        if (!response.ok)
            throw new Error("Error loading other functions");

        otherFunctionsData = await response.json();

    } catch (error) {
        setStatus(error.message);
    }
}


// CONSTRUIR TECLADO
function renderButtons() {
    buttonsContainer.innerHTML = "";

    BUTTON_MATRIX.forEach((row, row_index) => {
        row.forEach(buttonLabel => {
            const buttonData = buttonsData.find(item => item.text_content === buttonLabel);
            const button = document.createElement("button");

            button.type = "button";
            button.classList.add("calculator-button");
            button.textContent = buttonLabel;
            button.dataset.label = buttonLabel;
         
            if (row_index >= 2 && row_index <= 7) 
                button.classList.add("gray-color");

            if ( ["lim_x→x₀", "df/dx", "∫f dx", "ₐ∫ᵇ f dx", "dx", "x!", "|x|", "√x", "ⁿ√", "x", "y", "z", "xⁿ", "x²", "x⁻¹", "π", "e", "j"].includes(buttonLabel)) 
                    button.classList.add("italic");
                
            if (["lim_x→x₀", "df/dx", "∫f dx", "ₐ∫ᵇ f dx", "Σaₙ", "∏aₙ", "∞", "equa", "dx", "taylor"].includes(buttonLabel)){
                button.classList.add("red-color");
                //button.setAttribute("hidden", true)
            }

            if (buttonLabel == "∞")
                button.style.fontSize = "150%";

            if (buttonLabel == "÷")
                button.style.fontSize = "22px";

            if (buttonLabel == "+")
                button.style.fontSize = "22px";
            
            if (buttonLabel === "AC" || buttonLabel === "DEL")
                button.classList.add("special");

            if (buttonLabel === "=")
                button.classList.add("equals");
            
            if (row_index > 7) 
                button.classList.add("basic");
            
            button.addEventListener("click", () => {
                handleButton(buttonLabel, buttonData);
            });

            buttonsContainer.appendChild(button);
        });
    });
}

// MANEJAR BOTONES
function handleButton(label, buttonData) {
    const currentMode = modeSelect.value;
    if (!buttonData) {
        setStatus("Botón no encontrado en la base de datos.");
        return;
    }

    // Verificar si el botón está disponible en el modo actual
    const isAvailable = currentMode === "Calculate" ? buttonData.calculate_mode : buttonData.advanced_mode;
    if (!isAvailable) {
        return;
    }
    switch (label) {
        case "AC":
            clearCalculator();
            display.focus()
            return;

        case "DEL":
            deleteLastCharacter();
            return;

        case "=":
            calculate();
            return;

        default:
            display.write(buttonData.text_display)
            //display.set_result("")
            return;
    }

}

// CARGAR FUNCIONES EXTRAS
async function initializeOtherFunctions() {

    const container = document.querySelector(".other-functions-content");

    container.innerHTML = "";

    otherFunctionsData.forEach(func => {

        const button = document.createElement("button");

        button.type = "button";
        button.textContent = func.text_content;
        button.dataset.function = func.text_display;
        button.addEventListener("click", () => {
            handleOtherFunction(func)
            document.querySelector(".other-functions-menu").removeAttribute('open');
        })
        

        container.appendChild(button);

    });

}
// Manejador de las funciones extras
function handleOtherFunction(func){
    const currentMode = modeSelect.value;
    if (!func) {
        setStatus("Funcion no encontrado en la base de datos.");
        return;
    }

    // Verificar si la funcion extra está disponible en el modo actual
    const isAvailable = currentMode === "Calculate" ? func.calculate_mode : func.advanced_mode;
    if (!isAvailable) {
        return;
    }
    
    display.write(func.text_display)

    return;
    
}

// =========================
// CURSOR BUTTONS
// =========================
const cursorLeft = document.getElementById("cursor-left");
const cursorRight = document.getElementById("cursor-right");

cursorLeft.addEventListener("mousedown", e => e.preventDefault());
cursorRight.addEventListener("mousedown", e => e.preventDefault());

cursorLeft.addEventListener("click", () => {
    expressionDisplay.executeCommand("moveToPreviousChar");
});

cursorRight.addEventListener("click", () => {
    expressionDisplay.executeCommand("moveToNextChar");
});

// =========================
// CONSTANTS
// =========================

// SAVE CONSTANT IN LOCALSTORAGE
function setConstant(name, value) {
    const constants_name = ["A", "B", "C", "D", "F", "G"]
    const variables_name = ["x", "y", "z"]

    if (constants_name.includes(name) || variables_name.includes(name))
        localStorage.setItem(name, value)

    updateConstantsPanel();
    
}

// READ CONSTANT IN LOCALSTORAGE
function getConstant(name) {
    let value

    const constants_name = ["A", "B", "C", "D", "F", "G", "x", "y", "z"]
    if (constants_name.includes(name))
    {
        if(localStorage.getItem(name) == null)
            value = "0";
        else
            value = localStorage.getItem(name);
    }    
    return value
}


// LISTENER TO SAVE CONSTANT
document.querySelectorAll("[data-store-key]").forEach(button => {

    button.addEventListener("click", () => {
        const constantName = button.dataset.storeKey;
        
        //console.log(`Se guardo en ${constantName}`);
        setConstant(constantName, last_result)
        document.querySelector(".store-menu").removeAttribute('open');
    });

});

// UPDATE CONSTANTS
function updateConstantsPanel() {

    const constants = ["A", "B", "C", "D", "F", "G", "x", "y", "z"];

    constants.forEach(name => {
        const field = document.getElementById(`constant-${name}`);
        if (!field)
            return;

        const value = getConstant(name);
        field.value = value ?? "";
    });
}

// ESTADO
function setStatus(message) {
    //statusDisplay.textContent = message;
    //console.log(message)
}

// =========================
// INITIALIZATION
// =========================
document.addEventListener("DOMContentLoaded", async () => {
    await loadButtons();
    renderButtons();
    await loadOtherFunctions();
    initializeOtherFunctions();

    display.initialize()
    display.focus()

    updateConstantsPanel();
    last_result = "0"
});


function deleteLastCharacter() {
    display.delete()
}

// =========================
// COMMUNICATION WITH SERVER
// =========================
async function clearCalculator() {
    display.clear();

    try {
        await fetch("/api/reset", {
            method: "POST"
        });

    } catch (error) {
        setStatus("No se pudo reiniciar el motor.");
    }
}
// =========================
// CALCULAR
// =========================
async function calculate() {
    const latex = expressionDisplay.getValue("latex");

    // If expression is an empty string
    if (!latex.trim()){
        resultDisplay.textContent = "0"
        return;
    }

    //console.log(latex);
    setStatus("Calculating...");
    display.set_result("Calculating...");

    const constants = {};
    const constants_name = ["A", "B", "C", "D", "F", "G", "x", "y", "z"];

    constants_name.forEach(name => {constants[name] = getConstant(name);});

    try {
        const response = await fetch("/api/evaluate", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify({expression: latex, mode: modeSelect.value, constants: constants})
        });

        const data = await response.json();

        if (!response.ok) {
            //throw new Error(data.error || "Math ERROR");
            display.set_result(data.error);
            return;
        }
        result = data.result;
        resultDisplay.textContent = result

        //Save the last answer in the last_result variable
        getAns()    
        setStatus("Ready");

    } 
    catch (error) {
        result = error.message;
        //updateDisplay();
        setStatus("Math ERROR");
    }
}

// GET LAST ANSWER
async function getAns() {
    const response = await fetch("/api/get_ans");
    if (!response.ok)
        throw new Error("Could not retrieve Ans");

    const data = await response.json();
    last_result = data.ans;
}


// =========================
// FISIC KEYBOARD
// =========================
document.addEventListener("keydown", event => {
    if (event.key === "Enter" || event.key === "=") {
        event.preventDefault();
        calculate();
        display.focus()
    }
    //else if (event.key === "Escape") {
    //    clearCalculator();
    //}
});

