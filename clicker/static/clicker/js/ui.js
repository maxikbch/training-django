// Capa de presentación.
// Referencias al DOM, estado local del juego y funciones que pintan la interfaz.
//
// El estado autoritativo lo tiene el server, pero para no pegarle a la BD cada
// segundo, el cliente mantiene su propia cuenta de monedas idle (`CoinForge`) y
// la reconcilia con el server cada tanto (ver game.js). `render()` pinta desde
// ese estado local; `reconcile(state)` lo pisa con lo que devuelve el server.

const coinsElement = document.querySelector("#coins");
const coinsPerClickElement = document.querySelector("#coins-per-click");
const coinsPerSecondElement = document.querySelector("#coins-per-second");
const clickValueElement = document.querySelector("#click-value");

const clickUpgradeLevelElement = document.querySelector(
    "#click-upgrade-level"
);
const clickUpgradeCostElement = document.querySelector(
    "#click-upgrade-cost"
);
const generatorCountElement = document.querySelector("#generator-count");
const generatorCostElement = document.querySelector("#generator-cost");

const clickButton = document.querySelector("#click-button");
const buyClickUpgradeButton = document.querySelector(
    "#buy-click-upgrade"
);
const buyGeneratorButton = document.querySelector("#buy-generator");
const resetButton = document.querySelector("#reset-button");
const messageElement = document.querySelector("#message");

// El banco solo existe para usuarios logueados; pueden ser null.
const depositButton = document.querySelector("#deposit-button");
const withdrawButton = document.querySelector("#withdraw-button");
const bankBalanceElement = document.querySelector("#bank-balance");


// Estado local del juego. `coins` es un float que sube localmente entre syncs;
// `state` es el último estado autoritativo del server (costos, niveles, etc.).
const CoinForge = {
    coins: 0,
    coinsPerSecond: 0,
    state: null,
    lastTickTs: null,
};


// Reconcilia el estado local con el autoritativo del server (respuesta de un
// endpoint). Snapea las monedas al valor real y reinicia el reloj del tick.
function reconcile(state) {
    CoinForge.state = state;
    CoinForge.coins = state.coins;
    CoinForge.coinsPerSecond = state.coins_per_second;
    CoinForge.lastTickTs = Date.now();

    render();
}


// Suma la producción idle transcurrida desde el último tick, en base al tiempo
// real (así no se descuenta cuando la pestaña estuvo en segundo plano).
function accrueIdle() {
    if (CoinForge.lastTickTs === null) {
        CoinForge.lastTickTs = Date.now();
        return;
    }

    const now = Date.now();
    const elapsedSeconds = (now - CoinForge.lastTickTs) / 1000;
    CoinForge.lastTickTs = now;

    CoinForge.coins += CoinForge.coinsPerSecond * elapsedSeconds;

    render();
}


// Pinta la interfaz desde el estado local. Las monedas se muestran redondeadas
// hacia abajo (enteras, como las trata el server) y la afordabilidad se evalúa
// contra ese entero.
function render() {
    const state = CoinForge.state;
    if (!state) {
        return;
    }

    const coins = Math.floor(CoinForge.coins);

    coinsElement.textContent = coins;
    coinsPerClickElement.textContent = state.coins_per_click;
    coinsPerSecondElement.textContent = state.coins_per_second;
    clickValueElement.textContent = state.coins_per_click;

    clickUpgradeLevelElement.textContent = state.click_upgrade_level;
    clickUpgradeCostElement.textContent = state.click_upgrade_cost;

    generatorCountElement.textContent = state.generators;
    generatorCostElement.textContent = state.generator_cost;

    buyClickUpgradeButton.disabled = coins < state.click_upgrade_cost;
    buyGeneratorButton.disabled = coins < state.generator_cost;
}


function showMessage(message, isError = false) {
    messageElement.textContent = message;
    messageElement.classList.toggle("error", isError);

    window.clearTimeout(showMessage.timeout);

    showMessage.timeout = window.setTimeout(() => {
        messageElement.textContent = "";
        messageElement.classList.remove("error");
    }, 2500);
}


function createFloatingCoin() {
    const floatingCoin = document.createElement("span");

    floatingCoin.className = "floating-coin";
    floatingCoin.textContent = `+${clickValueElement.textContent}`;

    clickButton.appendChild(floatingCoin);

    window.setTimeout(() => {
        floatingCoin.remove();
    }, 700);
}
