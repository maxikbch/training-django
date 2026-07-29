// Mercado de acciones: dibuja los gráficos, hace polling de precios y
// conecta los botones de comprar/vender. Depende de api.js (postRequest).

const messageElement = document.querySelector("#message");
const bankBalanceElement = document.querySelector("#bank-balance");

const GREEN = "#9EE6AE";
const RED = "#FF9292";


function showMessage(message, isError = false) {
    messageElement.textContent = message;
    messageElement.classList.toggle("error", isError);

    window.clearTimeout(showMessage.timeout);
    showMessage.timeout = window.setTimeout(() => {
        messageElement.textContent = "";
        messageElement.classList.remove("error");
    }, 2500);
}


// Dibuja la serie en el <polyline> del SVG, normalizada al viewBox 100x30.
function renderChart(card, series) {
    const polyline = card.querySelector("polyline");

    if (!series || series.length < 2) {
        return;
    }

    const min = Math.min(...series);
    const max = Math.max(...series);
    const range = max - min || 1;

    const points = series
        .map((value, index) => {
            const x = (index / (series.length - 1)) * 100;
            const y = 30 - ((value - min) / range) * 28 - 1;
            return `${x.toFixed(2)},${y.toFixed(2)}`;
        })
        .join(" ");

    polyline.setAttribute("points", points);
    polyline.setAttribute(
        "stroke",
        series[series.length - 1] >= series[0] ? GREEN : RED
    );
}


async function refreshPrices() {
    try {
        const response = await fetch(urls.prices);
        const data = await response.json();

        data.stocks.forEach((stock) => {
            const card = document.querySelector(
                `.market-card[data-ticker="${stock.ticker}"]`
            );
            if (!card) {
                return;
            }

            card.querySelector(".market-price").textContent =
                stock.price.toFixed(2);
            renderChart(card, stock.series);
        });
    } catch (error) {
        console.error("No se pudieron actualizar los precios:", error);
    }
}


async function operate(url, ticker, quantity) {
    try {
        const data = await postRequest(url, { ticker, quantity });

        bankBalanceElement.textContent = data.bank_balance;
        showMessage(data.message);

        // Recargar para refrescar la cartera y su P&L.
        window.setTimeout(() => window.location.reload(), 800);
    } catch (error) {
        showMessage(error.message, true);
    }
}


document.querySelectorAll(".market-form").forEach((form) => {
    const ticker = form.dataset.ticker;
    const qtyInput = form.querySelector(".market-qty");

    form.querySelector(".market-buy").addEventListener("click", () => {
        operate(urls.buy, ticker, qtyInput.value);
    });

    form.querySelector(".market-sell").addEventListener("click", () => {
        operate(urls.sell, ticker, qtyInput.value);
    });
});


refreshPrices();
window.setInterval(refreshPrices, 4000);
