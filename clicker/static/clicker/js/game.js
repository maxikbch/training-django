// Orquestación del juego.
// Conecta los botones con la API y refresca la interfaz.
// Depende de api.js (postRequest) y ui.js (updateInterface, showMessage, ...).

clickButton.addEventListener("click", async () => {
    try {
        clickButton.classList.remove("clicked");

        void clickButton.offsetWidth;

        clickButton.classList.add("clicked");
        createFloatingCoin();

        const data = await postRequest(urls.click);

        updateInterface(data.state);
    } catch (error) {
        showMessage(error.message, true);
    }
});


buyClickUpgradeButton.addEventListener("click", async () => {
    try {
        const data = await postRequest(urls.buyClickUpgrade);

        updateInterface(data.state);
        showMessage(data.message);
    } catch (error) {
        showMessage(error.message, true);
    }
});


buyGeneratorButton.addEventListener("click", async () => {
    try {
        const data = await postRequest(urls.buyGenerator);

        updateInterface(data.state);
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

        updateInterface(data.state);
        showMessage(data.message);
    } catch (error) {
        showMessage(error.message, true);
    }
});


if (depositButton) {
    depositButton.addEventListener("click", async () => {
        try {
            const data = await postRequest(urls.deposit);

            updateInterface(data.state);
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

            updateInterface(data.state);
            bankBalanceElement.textContent = data.bank_balance;
            showMessage(data.message);
        } catch (error) {
            showMessage(error.message, true);
        }
    });
}


async function collectAutomaticProduction() {
    try {
        const data = await postRequest(urls.collect);
        updateInterface(data.state);
    } catch (error) {
        console.error("No se pudo actualizar la producción:", error);
    }
}


window.setInterval(collectAutomaticProduction, 1000);
