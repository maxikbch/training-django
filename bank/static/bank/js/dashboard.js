// Orquestación del dashboard del banco.
// Depende de api.js (postRequest, lee el CSRF de #csrf-form).

const messageElement = document.querySelector("#message");
const bankBalanceElement = document.querySelector("#bank-balance");


function showMessage(message, isError = false) {
    messageElement.textContent = message;
    messageElement.classList.toggle("error", isError);
}


const withdrawForm = document.querySelector("#withdraw-form");

if (withdrawForm) {
    withdrawForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const amount = document.querySelector("#withdraw-amount").value;

        try {
            const data = await postRequest(
                urls.withdraw,
                amount ? { amount } : null
            );

            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);

            // Recargar para refrescar tablas de movimientos y ranking.
            window.setTimeout(() => window.location.reload(), 700);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


const transferForm = document.querySelector("#transfer-form");

if (transferForm) {
    transferForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const destino = document.querySelector("#transfer-destino").value;
        const amount = document.querySelector("#transfer-amount").value;

        try {
            const data = await postRequest(urls.transfer, { destino, amount });

            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);

            window.setTimeout(() => window.location.reload(), 700);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


const fixedTermForm = document.querySelector("#fixed-term-form");

if (fixedTermForm) {
    fixedTermForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const amount = document.querySelector("#fixed-term-amount").value;
        const plan = document.querySelector("#fixed-term-plan").value;

        try {
            const data = await postRequest(urls.openFixedTerm, { amount, plan });

            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);

            window.setTimeout(() => window.location.reload(), 700);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


// Botones "Liquidar" de cada plazo fijo (la URL viene en data-url).
document.querySelectorAll(".settle-fixed-term").forEach((button) => {
    button.addEventListener("click", async () => {
        try {
            const data = await postRequest(button.dataset.url);

            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);

            window.setTimeout(() => window.location.reload(), 700);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
});
