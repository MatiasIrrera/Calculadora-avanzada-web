
// =========================
// ELEMENTOS HTML
// =========================

let expressionDisplay;
let resultDisplay;
let buttonsContainer;
let inputBase;
let outputBase;

// =========================
// INITIALIZATION
// =========================

document.addEventListener("DOMContentLoaded", () => {

    expressionDisplay = document.getElementById("base-expression");
    resultDisplay = document.getElementById("base-result");
    buttonsContainer = document.getElementById("base-buttons");

    inputBase = document.getElementById("input-base");
    outputBase = document.getElementById("output-base");

    // Listener de los botones
    buttonsContainer.addEventListener("click", event => {
        const button = event.target.closest("button");
        if (!button)
            return;

        handleButton(button.textContent.trim());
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

    const number = expressionDisplay.value.toUpperCase();
    const base = Number(inputBase.value);

    if (!Number.isInteger(base) || base < 2 || base > 16){
        resultDisplay.value = "Invalid input base";
        return false;
    }

    if (!number || number === ".") {
        resultDisplay.value = "Invalid number";
        return false;
    }

    if (number.split(".").length > 2) {
        resultDisplay.value = "Invalid number";
        return false;
    }

    const digits = "0123456789ABCDEF";

    for (const character of number) {

        if (character === ".")
            continue;

        const digitValue = digits.indexOf(character);

        if (digitValue === -1 || digitValue >= base) {
            resultDisplay.value = `Invalid digit for base ${base}`;

            return false;
        }
    }

    const outBase = Number(outputBase.value);

    if (!Number.isInteger(outBase) || outBase < 2 || outBase > 16){
        resultDisplay.value = "Invalid output base";
        return false;
    }

    return true;
}


// =========================
// CALCULATE
// =========================

async function calculate() {

    if (!validateBase())
        return;

    const number = expressionDisplay.value.toUpperCase();

    const input_base = Number(inputBase.value);
    const output_base = Number(outputBase.value);

    resultDisplay.value = "Calculating...";

    try {
        const response = await fetch("/api/base-convert", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({number: number, input_base: input_base, output_base: output_base})

        });

        const data = await response.json();

        if (!response.ok) {
            resultDisplay.value = data.error || "Math Error";
            return;
        }

        resultDisplay.value = data.result;
    }

    catch (error) {
        console.error(error);
        resultDisplay.value = "Server Error";
    }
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

    if (!event.inputType.startsWith("insert"))
        return;

    let insertedText = event.data;

    // Obtener el texto cuando se pega desde el portapapeles
    if (event.inputType === "insertFromPaste" && event.dataTransfer) {
        insertedText = event.dataTransfer.getData("text");
    }

    if (insertedText === null)
        return;

    // Filtrar caracteres permitidos
    insertedText = insertedText.replace(/[^0-9A-Fa-f.]/g, "").toUpperCase();

    const start = expressionDisplay.selectionStart;
    const end = expressionDisplay.selectionEnd;

    const currentValue = expressionDisplay.value;

    const newValue = currentValue.substring(0, start) + insertedText + currentValue.substring(end);

    // Permitir un único punto decimal
    if (newValue.split(".").length > 2) {
        insertedText = insertedText.replace(/\./g, "");
    }

    event.preventDefault();

    expressionDisplay.setRangeText(insertedText, start, end, "end");

    resultDisplay.value = "";
}



