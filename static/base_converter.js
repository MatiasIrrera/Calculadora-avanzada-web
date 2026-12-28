
// =========================
// ELEMENTOS HTML
// =========================

let expressionDisplay;
let resultDisplay;
let buttonsContainer;
let outputBase;

// La posición de cada text_content determina la posición de la tecla.
// null deja una celda vacía del teclado.
const BUTTON_MATRIX = [
    ["DEL", "AC", "^", "F"],
    ["(", ")", "÷", "E"],
    ["+", "−", "×", "D"],
    ["7", "8", "9", "C"],
    ["4", "5", "6", "B"],
    ["1", "2", "3", "A"],
    ["0", ".", "=", "#"]
];

const BUTTONS_DATA = [
    ..."0123456789ABCDEF".split("").map(text_content => ({text_content, text_display: text_content})),
    ...["AC", "DEL", ".", "#", "+", "−", "×", "÷", "^", "(", ")", "="].map(text_content => ({
        text_content, text_display: text_content
    })),
];

function renderButtons() {
    buttonsContainer.replaceChildren();
    buttonsContainer.style.gridTemplateColumns = `repeat(${Math.max(...BUTTON_MATRIX.map(row => row.length))}, minmax(0, 1fr))`;
    buttonsContainer.style.gridTemplateRows = `repeat(${BUTTON_MATRIX.length}, 45px)`;

    BUTTON_MATRIX.forEach((row, rowIndex) => row.forEach((text_content, columnIndex) => {
        if (text_content === null) return;
        const data = BUTTONS_DATA.find(button => button.text_content === text_content);
        if (!data) return;
        const button = document.createElement("button");
        button.type = "button";
        button.className = "calculator-button";
        button.textContent = data.text_display;
        button.dataset.textContent = data.text_content;
        button.style.gridRow = String(rowIndex + 1);
        button.style.gridColumn = String(columnIndex + 1);
        if (["AC", "DEL"].includes(text_content)) button.classList.add("special");
        if (text_content === "=") button.classList.add("equals");
        buttonsContainer.appendChild(button);
    }));
}

// =========================
// INITIALIZATION
// =========================

document.addEventListener("DOMContentLoaded", () => {

    expressionDisplay = document.getElementById("base-expression");
    resultDisplay = document.getElementById("base-result");
    buttonsContainer = document.getElementById("base-buttons");

    outputBase = document.getElementById("output-base");
    expressionDisplay.placeholder = "";
    document.getElementById("input-base")?.closest(".base-input")?.remove();
    renderButtons();

    // Listener de los botones
    buttonsContainer.addEventListener("click", event => {
        const button = event.target.closest("button");
        if (!button)
            return;

        handleButton(button.dataset.textContent);
    });

    // Listener de entrada
    expressionDisplay.addEventListener("beforeinput", filterInput);

    // Calcular al presionar Enter
    expressionDisplay.addEventListener("keydown", event => {

        if (event.key === "Enter") {
            event.preventDefault();
            calculate();
        }

    });

});

// =========================
// WRITE
// =========================
function write(text) {
    const start = expressionDisplay.selectionStart;
    const end = expressionDisplay.selectionEnd;

    expressionDisplay.setRangeText(text, start, end, "end");

    expressionDisplay.focus();
    resultDisplay.value = "";
}


// =========================
// DELETE
// =========================
// Uso el nombre deleteValue porque "delete"
// es una palabra reservada de JavaScript.
function deleteValue() {

    const start = expressionDisplay.selectionStart;
    const end = expressionDisplay.selectionEnd;

    if (start !== end) {
        expressionDisplay.setRangeText("", start, end, "start");
    } 
    else if (start > 0) {
        expressionDisplay.setRangeText("", start - 1, start, "start");
    }

    expressionDisplay.focus();
    resultDisplay.value = "";
}

// =========================
// CLEAR
// =========================
function clear() {

    expressionDisplay.value = "";
    resultDisplay.value = "";

    expressionDisplay.focus();
}


// =========================
// VALIDATE BASE
// =========================
function validateBase() {
    const out = Number(outputBase.value);
    if (!Number.isInteger(out) || out < 2 || out > 16) {
        resultDisplay.value = "Syntax Error";
        resultDisplay.title = "";
        return false;
    }
    return true;
}

function tokenizeBaseExpression(expression) {
    const text = expression.toUpperCase().replace(/−/g, "-").replace(/×/g, "*").replace(/÷/g, "/");
    if (!text.trim() || text.length > 1024) throw new Error("Syntax Error");
    const tokens = [];
    let pos = 0;
    while (pos < text.length) {
        const rest = text.slice(pos);
        const space = rest.match(/^\s+/);
        if (space) { pos += space[0].length; continue; }
        // An explicit prefix such as 16#A.8 overrides the input base.
        const prefixed = rest.match(/^(\d{1,2})#([+-]?)((?:[0-9A-F]+(?:\.[0-9A-F]*)?|\.[0-9A-F]+))/);
        if (prefixed) {
            if (typeof tokens[tokens.length - 1] === "object") throw new Error("Syntax Error");
            const value = RationalMath.parseNumber(prefixed[3], Number(prefixed[1]));
            tokens.push(prefixed[2] === "-" ? RationalMath.make(-value.n, value.d) : value);
            pos += prefixed[0].length;
            continue;
        }
        const number = rest.match(/^(?:[0-9A-F]+(?:\.[0-9A-F]*)?|\.[0-9A-F]+)/);
        if (number) {
            if (typeof tokens[tokens.length - 1] === "object") throw new Error("Syntax Error");
            // Sin prefijo, el número se interpreta en base 10.
            tokens.push(RationalMath.parseNumber(number[0], 10));
            pos += number[0].length;
        } else if ("()+-*/^".includes(text[pos])) {
            tokens.push(text[pos++]);
        } else throw new Error("Syntax Error");
    }
    return tokens;
}

function calculate() {
    if (!validateBase()) return;
    resultDisplay.title = "";
    try {
        const tokens = tokenizeBaseExpression(expressionDisplay.value);
        let approximate = false;
        const result = RationalMath.evaluate(tokens, undefined, (a, b) => {
            if (b.d === 1n) return RationalMath.power(a, b);
            approximate = true;
            return approximateBasePower(a, b);
        });
        resultDisplay.value = RationalMath.formatBase(result, Number(outputBase.value));
        resultDisplay.title = approximate ? "Approximate result" : "";
    } catch (error) {
        resultDisplay.value = error instanceof RationalMath.MathFault ? "Math Error"
            : error.message === "Unsupported" ? "Process Error" : "Syntax Error";
    }
}

function approximateBasePower(a, b) {
    if (!a.n && b.n < 0n) throw new RationalMath.MathFault("Math Error");
    if (a.n < 0n) throw new Error("Unsupported");
    const base = Number(a.n) / Number(a.d), exponent = Number(b.n) / Number(b.d);
    const value = Math.pow(base, exponent);
    if (!Number.isFinite(value) || (value === 0 && a.n !== 0n)) throw new Error("Unsupported");
    const [mantissa, exp] = value.toExponential(15).split("e");
    const [whole, fraction] = mantissa.split(".");
    const n = BigInt(whole + fraction), scale = Number(exp) - fraction.length;
    return scale >= 0 ? RationalMath.make(n * 10n ** BigInt(scale))
                      : RationalMath.make(n, 10n ** BigInt(-scale));
}


// =========================
// HANDLE BUTTON
// =========================
function handleButton(label) {
    switch (label) {

        case "AC":
            clear();
            break;

        case "DEL":
            deleteValue();
            break;

        case "=":
            calculate();
            break;

        default:
            write(label);
            break;
    }
}

// =========================
// CURSOR BUTTONS
// =========================
function moveCursorLeft() {
    const position = expressionDisplay.selectionStart;

    if (position > 0) 
        expressionDisplay.setSelectionRange(position - 1, position - 1);
    
    expressionDisplay.focus();
}

function moveCursorRight() {
    const position = expressionDisplay.selectionEnd;
    const length = expressionDisplay.value.length;

    if (position < length) 
        expressionDisplay.setSelectionRange(position + 1,position + 1);
    
    expressionDisplay.focus();
}

const cursorLeft = document.getElementById("cursor-left");
const cursorRight = document.getElementById("cursor-right");

cursorLeft.addEventListener("mousedown", event => event.preventDefault());
cursorRight.addEventListener("mousedown", event => event.preventDefault());

cursorLeft.addEventListener("click", moveCursorLeft);
cursorRight.addEventListener("click", moveCursorRight);


// =========================
// BEFOREINPUT
// =========================
function filterInput(event) {
    if (!event.inputType.startsWith("insert")) return;
    const inserted = event.data ?? event.dataTransfer?.getData("text");
    if (inserted == null) return;
    event.preventDefault();
    const text = inserted.toUpperCase().replace(/−/g, "-").replace(/×/g, "*").replace(/÷/g, "/");
    if (!/^[0-9A-F.#()+\-*/^\s]*$/.test(text)) return;
    const start = expressionDisplay.selectionStart, end = expressionDisplay.selectionEnd;
    expressionDisplay.setRangeText(text, start, end, "end");
    resultDisplay.value = "";
}



// Exact rational arithmetic shared by the two calculator pages.
const RationalMath = (() => {
    const digits = "0123456789ABCDEF";
    class MathFault extends Error {}
    function gcd(a, b) {
        a = a < 0n ? -a : a;
        b = b < 0n ? -b : b;
        while (b) [a, b] = [b, a % b];
        return a;
    }
    function make(n, d = 1n) {
        if (!d) throw new MathFault("Math Error");
        if (d < 0n) { n = -n; d = -d; }
        const g = gcd(n, d);
        n /= g; d /= g;
        if (n.toString(2).length > 16384 || d.toString(2).length > 16384)
            throw new Error("Unsupported");
        return {n, d};
    }
    function parseNumber(text, base = 10) {
        // Una base fuera de 2..16 es una entrada inválida.
        if (!Number.isInteger(base) || base < 2 || base > 16)
            throw new Error("Syntax Error");
        if (text.length > 256) throw new Error("Unsupported");
        const parts = text.toUpperCase().split(".");
        if (parts.length > 2 || !parts.join("")) throw new Error("Syntax Error");
        let n = 0n, d = 1n;
        for (const ch of parts.join("")) {
            const v = digits.indexOf(ch);
            if (v < 0 || v >= base) throw new Error("Syntax Error");
            n = n * BigInt(base) + BigInt(v);
        }
        for (let i = 0; i < (parts[1] || "").length; i++) d *= BigInt(base);
        return make(n, d);
    }
    const add = (a, b) => make(a.n * b.d + b.n * a.d, a.d * b.d);
    const sub = (a, b) => make(a.n * b.d - b.n * a.d, a.d * b.d);
    const mul = (a, b) => make(a.n * b.n, a.d * b.d);
    const div = (a, b) => make(a.n * b.d, a.d * b.n);
    function pow(a, b) {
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
    function evaluate(tokens, resolve = () => { throw new Error("Unsupported"); }, powerFn = pow) {
        let pos = 0;
        const functions = ["rem", "gcd", "lcm"];
        const peek = () => tokens[pos];
        const take = value => {
            if (peek() !== value) throw new Error("Syntax Error");
            pos++;
        };
        function primary() {
            const t = tokens[pos++];
            if (typeof t === "object" && t !== null) return t;
            if (t === "(") {
                const value = sum(); take(")"); return value;
            }
            if (functions.includes(t)) {
                take("(");
                const args = [sum()];
                while (peek() === ",") { pos++; args.push(sum()); }
                take(")");
                return integerFunction(t, args);
            }
            if (typeof t === "string" && /^[a-zA-Z]+$/.test(t)) return resolve(t);
            throw new Error("Unsupported");
        }
        function power() {
            let a = primary();
            while (peek() === "%") { pos++; a = div(a, make(100n)); }
            if (peek() === "^") { pos++; a = powerFn(a, unary()); }
            return a;
        }
        function unary() {
            if (peek() === "+") { pos++; return unary(); }
            if (peek() === "-") { pos++; return sub(make(0n), unary()); }
            return power();
        }
        function product() {
            let a = unary();
            while (true) {
                const t = peek();
                if (t === "*" || t === "/") {
                    pos++; const b = unary(); a = t === "*" ? mul(a, b) : div(a, b);
                } else if (typeof t === "object" || t === "(" ||
                           (typeof t === "string" && /^[a-zA-Z]+$/.test(t))) {
                    a = mul(a, unary());
                } else break;
            }
            return a;
        }
        function sum() {
            let a = product();
            while (peek() === "+" || peek() === "-") {
                const op = tokens[pos++], b = product();
                a = op === "+" ? add(a, b) : sub(a, b);
            }
            return a;
        }
        const result = sum();
        if (pos !== tokens.length) throw new Error("Unsupported");
        return result;
    }
    function formatBase(value, base, places = 16) {
        if (!Number.isInteger(base) || base < 2 || base > 16) throw new Error("Syntax Error");
        const negative = value.n < 0n, n = negative ? -value.n : value.n;
        const b = BigInt(base), whole = (n / value.d).toString(base).toUpperCase();
        let remainder = n % value.d, fraction = "";
        for (let i = 0; remainder && i < places; i++) {
            remainder *= b;
            fraction += digits[Number(remainder / value.d)];
            remainder %= value.d;
        }
        return (negative ? "-" : "") + whole + (fraction ? "." + fraction : "");
    }
    function latex(value) {
        const sign = value.n < 0n ? "-" : "", n = value.n < 0n ? -value.n : value.n;
        return sign + (value.d === 1n ? String(n) : "\\frac{" + n + "}{" + value.d + "}");
    }
    function decimalLatex(value) {
        if (!value.n) return "0";
        const sign = value.n < 0n ? "-" : "", n = value.n < 0n ? -value.n : value.n, d = value.d;
        let exp = n.toString().length - d.toString().length;
        if (exp >= 0 ? n < d * 10n ** BigInt(exp) : n * 10n ** BigInt(-exp) < d) exp--;
        const scale = 14 - exp;
        const top = scale >= 0 ? n * 10n ** BigInt(scale) : n;
        const bottom = scale >= 0 ? d : d * 10n ** BigInt(-scale);
        let rounded = (top * 2n + bottom) / (2n * bottom);
        if (rounded >= 10n ** 15n) { rounded /= 10n; exp++; }
        const s = rounded.toString().padStart(15, "0");
        if (exp >= 16 || n * 10000n <= d) {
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
    return {MathFault, make, parseNumber, evaluate, power: pow, formatBase, latex, decimalLatex};
})();

