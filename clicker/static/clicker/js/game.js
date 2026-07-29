// Orquestación del juego.
// Conecta los botones con la API y mantiene el estado local en marcha.
// Depende de api.js (postRequest) y ui.js (reconcile, render, accrueIdle, ...).

// Cada cuánto repinta el contador de monedas idle localmente (sin red).
const RENDER_INTERVAL_MS = 200;
// Cada cuánto se sincroniza con el server la producción idle (una escritura).
const SYNC_INTERVAL_MS = 20000;


clickButton.addEventListener("click", async () => {
    try {
        clickButton.classList.remove("clicked");

        void clickButton.offsetWidth;

        clickButton.classList.add("clicked");
        createFloatingCoin();

        const data = await postRequest(urls.click);

        reconcile(data.state);
    } catch (error) {
        showMessage(error.message, true);
    }
});


buyClickUpgradeButton.addEventListener("click", async () => {
    try {
        const data = await postRequest(urls.buyClickUpgrade);

        reconcile(data.state);
        showMessage(data.message);
    } catch (error) {
        showMessage(error.message, true);
    }
});


buyGeneratorButton.addEventListener("click", async () => {
    try {
        const data = await postRequest(urls.buyGenerator);

        reconcile(data.state);
        showMessage(data.message);
    } catch (error) {
        showMessage(error.message, true);
    }
});


resetButton.addEventListener("click", async () => {
    const confirmed = window.confirm(
        "¿Seguro que querés reiniciar toda la partida?"
    );

    if (!confirmed) {
        return;
    }

    try {
        const data = await postRequest(urls.reset);

        reconcile(data.state);
        showMessage(data.message);
    } catch (error) {
        showMessage(error.message, true);
    }
});


if (depositButton) {
    depositButton.addEventListener("click", async () => {
        try {
            const data = await postRequest(urls.deposit);

            reconcile(data.state);
            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


if (withdrawButton) {
    withdrawButton.addEventListener("click", async () => {
        try {
            const data = await postRequest(urls.withdraw);

            reconcile(data.state);
            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


// Sincroniza la producción idle con el server (fuente de verdad) y reconcilia.
async function syncWithServer() {
    try {
        const data = await postRequest(urls.collect);
        reconcile(data.state);
    } catch (error) {
        console.error("No se pudo sincronizar la producción:", error);
    }
}


// Arranque: partir del estado pintado por el server y poner en marcha los loops.
reconcile(initialState);
window.setInterval(accrueIdle, RENDER_INTERVAL_MS);
window.setInterval(syncWithServer, SYNC_INTERVAL_MS);
