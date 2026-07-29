// Capa de presentación.
// Referencias al DOM y funciones que actualizan la interfaz.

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


function updateInterface(state) {
    coinsElement.textContent = state.coins;
    coinsPerClickElement.textContent = state.coins_per_click;
    coinsPerSecondElement.textContent = state.coins_per_second;
    clickValueElement.textContent = state.coins_per_click;

    clickUpgradeLevelElement.textContent =
        state.click_upgrade_level;

    clickUpgradeCostElement.textContent =
        state.click_upgrade_cost;

    generatorCountElement.textContent = state.generators;
    generatorCostElement.textContent = state.generator_cost;

    buyClickUpgradeButton.disabled =
        state.coins < state.click_upgrade_cost;

    buyGeneratorButton.disabled =
        state.coins < state.generator_cost;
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
