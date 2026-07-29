"""
Mercado de acciones simulado.

Los precios se mueven "al leerlos" (sin proceso de fondo): `advance_price`
genera los ticks del tiempo transcurrido desde `price_anchor`, los persiste
como historia (`StockPrice`) y actualiza el precio actual. Mismo patrón
time-based que `clicker.services.production.calculate_offline_production`,
pero sobre la base de datos y con caminata aleatoria (`random`, del lado del
servidor, así que el usuario no la puede influir).

Comprar/vender mueve monedas contra la cuenta del usuario vía el ledger
(`INVEST_BUY` / `INVEST_SELL`) y ajusta la tenencia (`Holding`) de forma
atómica.
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from ..models import BankTransaction, Holding, Stock, StockPrice
from .ledger import record
from .provisioning import get_or_create_coin_account, get_or_create_company


TICK_SECONDS = 15
MAX_TICKS_PER_READ = 500
MIN_PRICE = Decimal("0.01")


def advance_price(stock):
    """
    Avanza el precio de `stock` generando los ticks pendientes.

    Idempotente en el tiempo: si no pasó ni un tick completo, no hace nada.
    Avanza `price_anchor` por múltiplos exactos de `TICK_SECONDS` (no hasta
    'ahora') para no perder el remanente sub-tick.
    """
    with transaction.atomic():
        stock = Stock.objects.select_for_update().get(pk=stock.pk)

        now = timezone.now()
        elapsed = (now - stock.price_anchor).total_seconds()
        ticks = min(int(elapsed // TICK_SECONDS), MAX_TICKS_PER_READ)

        if ticks <= 0:
            return stock

        price = stock.current_price
        rows = []
        for i in range(1, ticks + 1):
            shock = stock.drift + stock.volatility * Decimal(
                str(random.uniform(-1, 1))
            )
            price = max(MIN_PRICE, (price * (Decimal("1") + shock)).quantize(
                Decimal("0.01")
            ))
            rows.append(
                StockPrice(
                    stock=stock,
                    price=price,
                    at=stock.price_anchor + timedelta(seconds=TICK_SECONDS * i),
                )
            )

        StockPrice.objects.bulk_create(rows)
        stock.current_price = price
        stock.price_anchor += timedelta(seconds=TICK_SECONDS * ticks)
        stock.save(update_fields=["current_price", "price_anchor"])

    return stock


def advance_all_active():
    """Avanza el precio de todas las acciones activas."""
    for stock in Stock.objects.filter(is_active=True):
        advance_price(stock)


def buy(user, stock, quantity):
    """
    Compra `quantity` acciones enteras de `stock`.

    Avanza el precio, valida saldo, debita el costo (`INVEST_BUY`) y actualiza
    la tenencia con costo promedio ponderado. Devuelve el `Holding`.
    """
    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor a cero.")

    account = get_or_create_coin_account(user)
    company = get_or_create_company(user)

    with transaction.atomic():
        stock = advance_price(stock)
        cost = (stock.current_price * quantity).quantize(Decimal("0.01"))

        if account.balance < cost:
            raise ValueError("Saldo insuficiente para la compra.")

        record(
            account,
            BankTransaction.Kind.INVEST_BUY,
            cost,
            description=f"Compra de {quantity} {stock.ticker}",
        )

        holding, _ = Holding.objects.select_for_update().get_or_create(
            company=company, stock=stock
        )
        # Costo promedio ponderado entre lo que ya tenía y lo nuevo.
        total_cost = holding.cost_basis + cost
        holding.quantity += quantity
        holding.avg_cost = (total_cost / holding.quantity).quantize(Decimal("0.01"))
        holding.save(update_fields=["quantity", "avg_cost"])

    return holding


def sell(user, stock, quantity):
    """
    Vende `quantity` acciones de `stock`.

    Avanza el precio, valida tenencia, acredita el ingreso (`INVEST_SELL`) y
    reduce la tenencia. Devuelve la ganancia/pérdida realizada.
    """
    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor a cero.")

    account = get_or_create_coin_account(user)
    company = get_or_create_company(user)

    with transaction.atomic():
        stock = advance_price(stock)

        holding = (
            Holding.objects.select_for_update()
            .filter(company=company, stock=stock)
            .first()
        )
        if holding is None or holding.quantity < quantity:
            raise ValueError("No tenés suficientes acciones para vender.")

        proceeds = (stock.current_price * quantity).quantize(Decimal("0.01"))
        realized_pnl = (
            (stock.current_price - holding.avg_cost) * quantity
        ).quantize(Decimal("0.01"))

        record(
            account,
            BankTransaction.Kind.INVEST_SELL,
            proceeds,
            description=f"Venta de {quantity} {stock.ticker}",
        )

        holding.quantity -= quantity
        if holding.quantity == 0:
            holding.avg_cost = Decimal("0")
        holding.save(update_fields=["quantity", "avg_cost"])

    return realized_pnl


def portfolio(user):
    """Tenencias con cantidad > 0 de la empresa del usuario."""
    company = get_or_create_company(user)
    return (
        Holding.objects.filter(company=company, quantity__gt=0)
        .select_related("stock")
        .order_by("stock__ticker")
    )


def price_series(stock, limit=120):
    """Últimos `limit` precios de la acción, en orden cronológico, para el gráfico."""
    prices = list(
        stock.prices.order_by("-at").values_list("price", flat=True)[:limit]
    )
    prices.reverse()
    return [float(price) for price in prices]
