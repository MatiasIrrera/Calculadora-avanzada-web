let last_result = "0"; // LaTeX of the last successful answer
let localAnsPending = false;
let evaluationSequence = 0;
let calculatorComputeEngine = null;
let computeEngineLoad = null;
// Mostramos hasta 15 cifras significativas. El motor usa algunas cifras
// adicionales durante el cálculo para reducir el error de redondeo.
const CALCULATOR_PRECISION = 15;
let buttonsData = []; //Save all the loaded buttons
let otherFunctionsData = [] //Save all the extra functions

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
const buttonsContainer = document.getElementById("buttons");
const otherFunctionsMenu = document.querySelector(".other-functions-menu");

const cursorLeft = document.getElementById("cursor-left");
const cursorRight = document.getElementById("cursor-right");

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
        this.result.value = this.defaultResult;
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
        this.result.value = this.defaultResult;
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
        this.result.value = value;
    }
    
    // OBTENER RESULTADO
    get_result() {
        return this.result.value;
    }
    
    // MOSTRAR ERROR
    show_error(message) {
        this.result.value = message;
    }

    // ENFOCAR EXPRESSION
    focus() {
        this.expression.focus();
    }
}
///////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////////

// Aritmética de fracciones con BigInt. Así, por ejemplo, 1/3 se conserva
// como fracción exacta hasta que haya que mostrar una aproximación.
const RationalMath = (() => {
    class MathFault extends Error {}
    function gcd(a, b) {
        a = a < 0n ? -a : a;
        b = b < 0n ? -b : b;
        while (b) [a, b] = [b, a % b];
        return a;
    }
    function make(n, d = 1n) {
        // Normalizamos el signo y reducimos la fracción con el MCD.
        if (!d) throw new MathFault("Math Error");
        if (d < 0n) { n = -n; d = -d; }
        const g = gcd(n, d);
        n /= g; d /= g;
        // Los cálculos demasiado grandes se delegan al backend.
        if (n.toString(2).length > 16384 || d.toString(2).length > 16384)
            throw new Error("Unsupported");
        return {n, d};
    }
    const add = (a, b) => make(a.n * b.d + b.n * a.d, a.d * b.d);
    const sub = (a, b) => make(a.n * b.d - b.n * a.d, a.d * b.d);
    const mul = (a, b) => make(a.n * b.n, a.d * b.d);
    const div = (a, b) => make(a.n * b.d, a.d * b.n);
    function pow(a, b) {
        // Solo resolvemos exponentes enteros dentro del límite local.
        if (b.d !== 1n || b.n > 512n || b.n < -512n) throw new Error("Unsupported");
        if (!a.n && b.n < 0n) throw new MathFault("Math Error");
        const exponent = b.n < 0n ? -b.n : b.n;
        if (BigInt(Math.max(a.n.toString(2).length, a.d.toString(2).length)) * exponent > 16384n)
            throw new Error("Unsupported");
        return b.n < 0n ? make(a.d ** exponent, a.n ** exponent)
                        : make(a.n ** exponent, a.d ** exponent);
    }
    function integerFunction(name, args) {
        if (args.length !== 2 || args.some(a => a.d !== 1n)) throw new Error("Unsupported");
        const [a, b] = args.map(v => v.n);
        if (name === "gcd") return make(gcd(a, b));
        if (name === "lcm") {
            const v = a && b ? (a / gcd(a, b)) * b : 0n;
            return make(v < 0n ? -v : v);
        }
        if (name === "rem") {
            if (!b) throw new MathFault("Math Error");
            return make(((a % b) + b) % b);
        }
        throw new Error("Unsupported");
    }
    function latex(value) {
        const sign = value.n < 0n ? "-" : "", n = value.n < 0n ? -value.n : value.n;
        return sign + (value.d === 1n ? String(n) : "\\frac{" + n + "}{" + value.d + "}");
    }
    function decimalLatex(value) {
        if (!value.n) return "0";
        const precision = CALCULATOR_PRECISION;
        const sign = value.n < 0n ? "-" : "", n = value.n < 0n ? -value.n : value.n, d = value.d;
        // Calculamos el exponente decimal sin convertir BigInt a Number.
        let exp = n.toString().length - d.toString().length;
        if (exp >= 0 ? n < d * 10n ** BigInt(exp) : n * 10n ** BigInt(-exp) < d) exp--;
        const scale = precision - 1 - exp;
        const top = scale >= 0 ? n * 10n ** BigInt(scale) : n;
        const bottom = scale >= 0 ? d : d * 10n ** BigInt(-scale);
        let rounded = (top * 2n + bottom) / (2n * bottom);
        if (rounded >= 10n ** BigInt(precision)) { rounded /= 10n; exp++; }
        const s = rounded.toString().padStart(precision, "0");
        // Usamos notación científica para magnitudes desde 10^15 o
        // menores o iguales a 10^-15.
        if (exp >= precision || exp <= -precision) {
            const tail = s.slice(1).replace(/0+$/, "");
            return sign + s[0] + (tail ? "." + tail : "") + "\\times 10^{" + exp + "}";
        }
        const point = exp + 1;
        let out = point <= 0 ? "0." + "0".repeat(-point) + s
                : point >= s.length ? s + "0".repeat(point - s.length)
                : s.slice(0, point) + "." + s.slice(point);
        if (out.includes(".")) out = out.replace(/0+$/, "").replace(/\.$/, "");
        return sign + out;
    }
    return {MathFault, make, add, sub, mul, div, pow, integerFunction, latex, decimalLatex};
})();


const display = new CalculatorDisplay(expressionDisplay, resultDisplay);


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

// Cargamos Compute Engine en segundo plano para no bloquear la interfaz.
// Si no carga, las operaciones se siguen enviando al backend.
function loadCalculatorComputeEngine() {
    if (!computeEngineLoad) {
        computeEngineLoad = import("https://esm.run/@cortex-js/compute-engine@0.224.0")
            .then(({ComputeEngine}) => {
                calculatorComputeEngine = new ComputeEngine({
                    precision: CALCULATOR_PRECISION + 6, tolerance: "auto"
                });
                return calculatorComputeEngine;
            })
            .catch(() => null);
    }
    return computeEngineLoad;
}
// =========================
// BUTTONS AND FUNCTIONS
// =========================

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

function deleteLastCharacter() {
    display.delete()
}

// =========================
// COMMUNICATION WITH SERVER
// =========================
function clearCalculator() {
    // AC limpia la pantalla y conserva Ans y las constantes guardadas.
    display.clear();
}

// MathJSON es el árbol de operaciones que produce Compute Engine al leer
// LaTeX. Cada nodo reconocido se convierte en una función que calcula con
// fracciones exactas. Si falta un operador, se conserva la expresión completa
// para intentar otro método o enviarla a SymPy.
function compileMathJson(json, mode, resolveSymbol, budget = {nodes: 0}, depth = 0) {
    // Los límites evitan recorrer árboles demasiado grandes en el navegador.
    if (++budget.nodes > 512 || depth > 64) throw new Error("Unsupported");
    const compile = node => compileMathJson(node, mode, resolveSymbol, budget, depth + 1);

    function number(text) {
        const match = String(text).match(/^(-?)(\d+)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/);
        if (!match || match[2].length + (match[3] || "").length > 256)
            throw new Error("Unsupported");
        const fraction = match[3] || "", exponent = Number(match[4] || 0) - fraction.length;
        if (!Number.isSafeInteger(exponent) || Math.abs(exponent) > 1024) throw new Error("Unsupported");
        let n = BigInt(match[2] + fraction) * (match[1] ? -1n : 1n);
        return exponent >= 0 ? RationalMath.make(n * 10n ** BigInt(exponent))
                             : RationalMath.make(n, 10n ** BigInt(-exponent));
    }

    if (typeof json === "number") {
        if (!Number.isFinite(json) || (Number.isInteger(json) && !Number.isSafeInteger(json)))
            throw new Error("Unsupported");
        const value = number(json);
        return () => value;
    }
    if (typeof json === "string") {
        if (/^-?\d/.test(json)) {
            const value = number(json);
            return () => value;
        }
        return resolveSymbol(json);
    }
    if (json && !Array.isArray(json) && typeof json === "object") {
        if (typeof json.num === "string") {
            const value = number(json.num);
            return () => value;
        }
        if (typeof json.sym === "string") return resolveSymbol(json.sym);
        if (Array.isArray(json.fn)) return compile(json.fn);
        throw new Error("Unsupported");
    }
    if (!Array.isArray(json) || !json.length) throw new Error("Unsupported");
    const [head, ...args] = json;
    if (head === "Delimiter" &&
        (args.length === 1 || (args.length === 2 && args[1] === "()"))) return compile(args[0]);

    // Compute Engine representa rem(a,b) como un operador invisible
    // aplicado a una secuencia entre paréntesis.
    if (head === "InvisibleOperator" && args.length === 2 && args[0] === "rem") {
        const group = args[1];
        if (!Array.isArray(group) || group[0] !== "Delimiter" ||
            !Array.isArray(group[1]) || group[1][0] !== "Sequence" || group[1].length !== 3)
            throw new Error("Unsupported");
        const operands = group[1].slice(1).map(compile);
        return () => RationalMath.integerFunction("rem", operands.map(f => f()));
    }

    const operations = {
        Add: {min: 2, run: values => values.reduce(RationalMath.add)},
        Multiply: {min: 2, run: values => values.reduce(RationalMath.mul)},
        InvisibleOperator: {n: 2, run: values => RationalMath.mul(...values)},
        Subtract: {n: 2, run: values => RationalMath.sub(...values)},
        Divide: {n: 2, run: values => RationalMath.div(...values)},
        Rational: {n: 2, run: values => RationalMath.div(...values)},
        Negate: {n: 1, run: values => RationalMath.sub(RationalMath.make(0n), values[0])},
        Percent: {n: 1, run: values => RationalMath.div(values[0], RationalMath.make(100n))},
        Square: {n: 1, run: values => RationalMath.pow(values[0], RationalMath.make(2n))},
        Power: {n: 2, run: values => RationalMath.pow(...values)},
        GCD: {n: 2, run: values => RationalMath.integerFunction("gcd", values)},
        LCM: {n: 2, run: values => RationalMath.integerFunction("lcm", values)},
        Mod: {n: 2, run: values => RationalMath.integerFunction("rem", values)},
        Remainder: {n: 2, run: values => RationalMath.integerFunction("rem", values)}
    };
    const operation = Object.prototype.hasOwnProperty.call(operations, head) ? operations[head] : null;
    if (!operation || (operation.n && args.length !== operation.n) ||
        (operation.min && args.length < operation.min)) throw new Error("Unsupported");
    const operands = args.map(compile);
    return () => operation.run(operands.map(f => f()));
}

function compileCalculatorLatex(latex, mode, depth = 0) {
    if (!calculatorComputeEngine || typeof latex !== "string" || latex.length > 1024 || depth > 4)
        throw new Error("Unsupported");
    const normalized = latex.replace(/\^([+-]?\d+)/g, "^{$1}");
    // El modo raw conserva la estructura de las operaciones antes de que
    // Compute Engine las simplifique o aproxime.
    const json = calculatorComputeEngine.parse(normalized, {form: "raw"}).json;
    // Ans y las constantes guardadas se vuelven a leer como expresiones.
    // En Advanced, x, y y z permanecen como variables y se delegan a SymPy.
    const resolve = name => {
        const constants = ["A", "B", "C", "D", "F", "G", "x", "y", "z"];
        if (mode === "Advanced" && ["x", "y", "z"].includes(name)) throw new Error("Unsupported");
        if (name !== "ans" && !constants.includes(name)) throw new Error("Unsupported");
        const value = name === "ans" ? last_result : getConstant(name);
        return compileCalculatorLatex(value, mode, depth + 1);
    };
    return compileMathJson(json, mode, resolve);
}

// Compute Engine puede omitir la base 10 de Log o representar la base 2
// como Lb. Conservamos la base escrita en LaTeX agregando un cero al
// subíndice antes de analizarlo. Por ejemplo, log_{10+0} mantiene la base
// explícita en MathJSON. Esta transformación solo se usa en el frontend.
function preserveLogBases(latex) {
    const pattern = /\\log(?![A-Za-z])\s*_\s*/g;
    let result = "", cursor = 0, match;
    while ((match = pattern.exec(latex))) {
        const start = pattern.lastIndex;
        let end = start, base;
        if (latex[start] === "{") {
            let depth = 1;
            end++;
            while (end < latex.length && depth) {
                if (latex[end] === "\\" && /[{}]/.test(latex[end + 1] || "")) {
                    end += 2;
                    continue;
                }
                if (latex[end] === "{") depth++;
                if (latex[end] === "}") depth--;
                end++;
            }
            if (depth) throw new Error("Unsupported");
            base = latex.slice(start + 1, end - 1);
        } else {
            // LaTeX también permite escribir _2 o _e sin llaves.
            const token = latex.slice(start).match(/^(?:\\[A-Za-z]+|[^{}\s])/);
            if (!token) throw new Error("Unsupported");
            base = token[0];
            end = start + base.length;
        }
        if (!base.trim()) throw new Error("Unsupported");
        result += latex.slice(cursor, match.index) + "\\log_{" + preserveLogBases(base) + "+0}";
        cursor = end;
        pattern.lastIndex = end;
    }
    return result + latex.slice(cursor);
}

// Revisamos el árbol y permitimos solo operaciones conocidas. La notación
// que no podamos manejar se envía intacta al backend.
function scientificExpression(latex, mode) {
    const ce = calculatorComputeEngine;
    if (!ce) throw new Error("Unsupported");
    const budget = {nodes: 0};
    const arities = {
        Add: -2, Multiply: -2, InvisibleOperator: 2, Subtract: 2,
        Divide: 2, Rational: 2, Negate: 1, Percent: 1, Square: 1,
        Power: 2, Sqrt: 1, Root: 2, Abs: 1, Argument: 1, Conjugate: 1,
        Sin: 1, Cos: 1, Tan: 1, Arcsin: 1, Arccos: 1, Arctan: 1,
        Ln: 1, Log: -1, Lb: 1, Exp: 1
    };
    function parse(text, depth, insidePower = false) {
        if (typeof text !== "string" || text.length > 1024 || depth > 4)
            throw new Error("Unsupported");
        const normalized = preserveLogBases(text)
            .replace(/\\(?:mathrm|mathit)\{j\}|(?<![\\A-Za-z])j(?![A-Za-z])/g, "\\mathrm{i}")
            .replace(/\^([+-]?\d+)/g, "^{$1}");
        return visit(ce.parse(normalized, {form: "raw"}).json, depth, 0, false, insidePower);
    }
    function visit(node, depth, level, exponent, insidePower) {
        if (++budget.nodes > 256 || level > 32) throw new Error("Unsupported");
        if (typeof node === "number" || (node && typeof node === "object" && !Array.isArray(node) && typeof node.num === "string")) {
            const value = typeof node === "number" ? node : node.num;
            const text = String(value);
            if (!/^-?\d+(?:\.\d*)?(?:e[+-]?\d+)?$/i.test(text) || text.length > 256 ||
                (typeof value === "number" && (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value)))) ||
                Math.abs(Number(value)) > (exponent ? 512 : insidePower ? 1e12 : 1e100))
                throw new Error("Unsupported");
            return node;
        }
        if (node && !Array.isArray(node) && typeof node === "object" && typeof node.sym === "string")
            return visit(node.sym, depth, level + 1, exponent, insidePower);
        if (typeof node === "string") {
            if (/^-?\d/.test(node)) return visit({num: node}, depth, level + 1, exponent, insidePower);
            if (node === "e" || node === "ExponentialE") return "ExponentialE";
            if (node === "i" || node === "ImaginaryUnit") return "ImaginaryUnit";
            if (node === "Pi") return node;
            const constants = ["A", "B", "C", "D", "F", "G", "x", "y", "z"];
            if (node === "ans" || (constants.includes(node) &&
                !(mode === "Advanced" && ["x", "y", "z"].includes(node))))
                return parse(node === "ans" ? last_result : getConstant(node), depth + 1, insidePower);
            throw new Error("Unsupported");
        }
        if (!Array.isArray(node) || !node.length) throw new Error("Unsupported");
        const [head, ...args] = node;
        if (head === "Delimiter" && (args.length === 1 || (args.length === 2 && args[1] === "()")))
            return visit(args[0], depth, level + 1, exponent, insidePower);
        const arity = Object.prototype.hasOwnProperty.call(arities, head) ? arities[head] : null;
        const power = ["Power", "Root", "Square"].includes(head);
        if (arity === null || (arity > 0 && args.length !== arity) ||
            (arity === -2 && args.length < 2) || (arity === -1 && ![1, 2].includes(args.length)) ||
            (power && insidePower))
            throw new Error("Unsupported");
        const operands = args.map((arg, index) =>
            visit(arg, depth, level + 1, exponent || ((head === "Power" || head === "Root") && index === 1),
                insidePower || power));
        // Algunas entradas antiguas todavía llegan como Lb. Las convertimos
        // antes de validar para que usen las mismas reglas que Log.
        if (head === "Lb") operands.push(2);
        if ((head === "Log" || head === "Lb") && operands.length === 2) {
            // La base 0 o 1 invalida el logaritmo, incluso si la base está
            // escrita como una operación, por ejemplo 2-1.
            const base = ce.box(operands[1]).evaluate().json;
            const value = ce.box(operands[0]).evaluate().json;
            const isNumber = (node, n) =>
                (typeof node === "number" && node === n) ||
                (node && typeof node.num === "string" && Number(node.num) === n);
            if (isNumber(base, 0) || isNumber(base, 1) || isNumber(value, 0))
                throw new RationalMath.MathFault("Math Error");
        }
        // Sin subíndice, el proyecto interpreta log como logaritmo natural.
        if (head === "Lb") return ["Log", ...operands];
        const normalizedHead = head === "InvisibleOperator" ? "Multiply"
            : head === "Log" && args.length === 1 ? "Ln" : head;
        return [normalizedHead, ...operands];
    }
    return ce.box(parse(latex, 0));
}

// Da formato a números de Compute Engine usando las mismas reglas que
// las fracciones exactas. Los complejos se formatean por componente.
function scientificNumericLatex(json) {
    function scalar(node) {
        const literal = typeof node === "number" || typeof node === "string" ? String(node)
            : node && typeof node.num === "string" ? node.num : "";
        const match = literal.match(/^(-?)(\d+)(?:\.(\d*))?(?:e([+-]?\d+))?$/i);
        if (!match || literal.length > 1024) return null;
        const fraction = match[3] || "";
        const exponent = Number(match[4] || 0) - fraction.length;
        if (!Number.isSafeInteger(exponent) || Math.abs(exponent) > 4096) return null;
        try {
            const n = BigInt(match[2] + fraction) * (match[1] ? -1n : 1n);
            const value = exponent >= 0
                ? RationalMath.make(n * 10n ** BigInt(exponent))
                : RationalMath.make(n, 10n ** BigInt(-exponent));
            return RationalMath.decimalLatex(value);
        } catch (_) {
            return null;
        }
    }
    if (Array.isArray(json) && json[0] === "Complex" && json.length === 3) {
        const real = scalar(json[1]), imaginary = scalar(json[2]);
        if (real === null || imaginary === null) return null;
        if (imaginary === "0") return real;
        const negative = imaginary.startsWith("-");
        const magnitude = negative ? imaginary.slice(1) : imaginary;
        const term = (magnitude === "1" ? "" : magnitude) + "j";
        return real === "0" ? (negative ? "-" : "") + term : real + (negative ? "-" : "+") + term;
    }
    return scalar(json);
}

function formatBackendNumericResult(latex) {
    // Solo formateamos números y fracciones simples. Las expresiones
    // simbólicas se muestran tal como las devuelve SymPy.
    if (typeof latex !== "string" || latex.length > 1024) return latex;
    const text = latex.trim();
    const scalar = scientificNumericLatex(text);
    if (scalar !== null) return scalar;
    const fraction = text.match(/^(-?)\\frac\{(-?\d+)\}\{(-?\d+)\}$/);
    if (!fraction) return latex;
    try {
        const value = RationalMath.make(BigInt(fraction[2]) * (fraction[1] ? -1n : 1n), BigInt(fraction[3]));
        return RationalMath.decimalLatex(value);
    } catch (_) {
        return latex;
    }
}

function scientificResult(latex, mode) {
    const ce = calculatorComputeEngine;
    const expression = scientificExpression(latex, mode);
    // Conservamos también constantes y expresiones exactas, como sqrt(2)
    // o ln(2). La aproximación decimal se usa únicamente para la pantalla.
    const isExact = node => {
        if (typeof node === "number") return Number.isSafeInteger(node);
        if (typeof node === "string")
            return ["ImaginaryUnit", "Pi", "ExponentialE"].includes(node) || /^-?\d+$/.test(node);
        if (node && !Array.isArray(node) && typeof node.num === "string") return /^-?\d+$/.test(node.num);
        return Array.isArray(node) &&
            ["Complex", "Rational", "Add", "Multiply", "Negate", "Power", "Square",
             "Sqrt", "Root", "Divide", "Abs", "Ln", "Log", "Exp", "Sin", "Cos", "Tan",
             "Arcsin", "Arccos", "Arctan"].includes(node[0]) &&
            node.slice(1).every(isExact);
    };
    const format = json => ce.box(json).latex
        .replace(/\\imaginaryI/g, "j").replace(/\\exponentialE/g, "e").replace(/\\,/g, "");
    // Intentamos primero una respuesta exacta. Solo pedimos N() cuando
    // Calculate necesita una aproximación numérica.
    const exact = expression.evaluate().json;
    let exactAnswer = null;
    if (isExact(exact)) {
        exactAnswer = format(exact);
        const answer = exactAnswer;
        if (answer.length > 1024) throw new Error("Unsupported");
        if (mode !== "Advanced") {
            try {
                const value = compileCalculatorLatex(answer, mode)();
                return {answer, display: RationalMath.decimalLatex(value)};
            } catch (_) {}
            const numericDisplay = scientificNumericLatex(exact);
            if (numericDisplay !== null) return {answer, display: numericDisplay};
        } else return {answer, display: answer};
    }
    if (mode === "Advanced") throw new Error("Unsupported");
    // N() obtiene una aproximación para Calculate. Advanced delega las
    // expresiones que requieren simplificación simbólica a SymPy.
    const numeric = expression.N();
    const json = numeric.json;
    const invalid = node => typeof node === "string" &&
        ["NaN", "ComplexInfinity", "PositiveInfinity", "NegativeInfinity", "Infinity"].includes(node)
        || Array.isArray(node) && node.some(invalid);
    if (invalid(json)) throw new RationalMath.MathFault("Math Error");
    const numericScalar = node => typeof node === "number" && Number.isFinite(node) ||
        typeof node === "string" && /^-?\d+(?:\.\d*)?(?:e[+-]?\d+)?$/i.test(node) ||
        node && !Array.isArray(node) && typeof node.num === "string" &&
            /^-?\d+(?:\.\d*)?(?:e[+-]?\d+)?$/i.test(node.num);
    if (!numericScalar(json) && !(Array.isArray(json) && json[0] === "Complex" &&
        json.length === 3 && json.slice(1).every(numericScalar))) throw new Error("Unsupported");
    const rounded = numeric.toMathJson({digits: {significant: CALCULATOR_PRECISION}});
    const display = scientificNumericLatex(rounded) ?? format(rounded);
    const answer = exactAnswer ?? display;
    if (!answer || !display || answer.length > 1024) throw new Error("Unsupported");
    return {answer, display};
}

function planCalculatorExpression(latex, mode) {
    // Primero intentamos aritmética racional exacta; después, funciones
    // científicas. Si ambas fallan, calculate() consulta el backend.
    try {
        const evaluate = compileCalculatorLatex(latex, mode);
        return {destination: "frontend", evaluate: () => {
            try {
                const value = evaluate();
                const answer = RationalMath.latex(value);
                if (answer.length > 1024) throw new Error("Unsupported");
                return {answer, display: mode === "Advanced" ? answer : RationalMath.decimalLatex(value)};
            } catch (error) {
                if (error instanceof RationalMath.MathFault) throw error;
                return scientificResult(latex, mode);
            }
        }};
    } catch (_) {
        return {destination: "frontend", evaluate: () => scientificResult(latex, mode)};
    }
}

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
// CURSOR BUTTONS
// =========================
cursorLeft.addEventListener("mousedown", e => e.preventDefault());
cursorRight.addEventListener("mousedown", e => e.preventDefault());

cursorLeft.addEventListener("click", () => {
    expressionDisplay.executeCommand("moveToPreviousChar");
});

cursorRight.addEventListener("click", () => {
    expressionDisplay.executeCommand("moveToNextChar");
});

// LISTENER TO SAVE CONSTANT
document.querySelectorAll("[data-store-key]").forEach(button => {

    button.addEventListener("click", () => {
        const constantName = button.dataset.storeKey;
        
        //console.log(`Se guardo en ${constantName}`);
        setConstant(constantName, last_result)
        document.querySelector(".store-menu").removeAttribute('open');
    });

});

// =========================
// INITIALIZATION
// =========================
document.addEventListener("DOMContentLoaded", async () => {
    loadCalculatorComputeEngine();
    await loadButtons();
    renderButtons();
    await loadOtherFunctions();
    initializeOtherFunctions();

    display.initialize()
    display.focus()

    updateConstantsPanel();
});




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

async function calculate() {
    const latex = expressionDisplay.getValue("latex");
    // El número identifica la solicitud más reciente para ignorar respuestas
    // atrasadas cuando el usuario ya inició otro cálculo.
    const sequence = ++evaluationSequence;
    if (!latex.trim()) {
        display.set_result("0");
        return;
    }

    display.set_result("Calculating...");
    try {
        const plan = planCalculatorExpression(latex, modeSelect.value);
        if (plan.destination === "backend") throw new Error("Unsupported");
        const result = plan.evaluate();
        // Ans se actualiza en el navegador. Se enviará al servidor si una
        // operación posterior necesita evaluarse allí.
        last_result = result.answer;
        localAnsPending = true;
        display.set_result(result.display);
        setStatus("Ready");
        return;
    } catch (error) {
        if (error instanceof RationalMath.MathFault) {
            display.set_result("Math Error");
            return;
        }
        // Si el navegador no reconoce la operación, probamos con SymPy.
    }

    const constants = {};
    for (const name of ["A", "B", "C", "D", "F", "G", "x", "y", "z"])
        constants[name] = getConstant(name);

    try {
        const payload = {expression: latex, mode: modeSelect.value, constants};
        if (localAnsPending) payload.ans = last_result;
        // La solicitud puede esperar su turno o estar calculándose en el servidor.
        //display.set_result("Wait...");
        const response = await fetch("/api/evaluate", {
            method: "POST", headers: {"Content-Type": "application/json"},
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        if (sequence !== evaluationSequence) return;
        if (!response.ok) {
            display.set_result(data.error || "Process Error");
            return;
        }
        display.set_result(payload.mode === "Calculate" ? formatBackendNumericResult(data.result) : data.result);
        if (typeof data.ans === "string") {
            last_result = data.ans;
            localAnsPending = false;
        } else {
            await getAns();
            localAnsPending = false;
        }
        setStatus("Ready");
    } catch (error) {
        if (sequence === evaluationSequence) display.set_result("Process Error");
    }
}

// Compatibilidad con servidores que devuelven Ans en una petición separada.
async function getAns() {
    const response = await fetch("/api/get_ans");
    if (!response.ok) throw new Error("Could not retrieve Ans");
    const data = await response.json();
    last_result = data.ans;
}
