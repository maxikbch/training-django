"""
Vistas del mercado de acciones.

- `market` (HTML): página con la tabla de acciones, el gráfico y la cartera.
- `prices` (GET JSON): avanza los precios y devuelve las series para el polling.
- `buy` / `sell` (POST JSON): operan contra la cuenta del usuario.
"""

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from ..models import Stock
from ..services import market
from ..services.provisioning import get_or_create_coin_account
from .helpers import require_login


@login_required
def market_page(request):
    market.advance_all_active()

    stocks = Stock.objects.filter(is_active=True)
    stock_rows = [
        {"stock": stock, "series": market.price_series(stock)} for stock in stocks
    ]
    account = get_or_create_coin_account(request.user)

    context = {
        "stock_rows": stock_rows,
        "portfolio": market.portfolio(request.user),
        "coin_balance": int(account.balance),
    }
    return render(request, "bank/market.html", context)


def prices(request):
    """Datos del mercado para el polling del gráfico (avanza los precios)."""
    market.advance_all_active()

    data = [
        {
            "ticker": stock.ticker,
            "price": float(stock.current_price),
            "series": market.price_series(stock),
        }
        for stock in Stock.objects.filter(is_active=True)
    ]
    return JsonResponse({"success": True, "stocks": data})


def _parse_operation(request):
    """Valida login/acción/cantidad; devuelve (stock, quantity) o un JsonResponse de error."""
    denied = require_login(request)
    if denied:
        return denied

    stock = get_object_or_404(Stock, ticker=request.POST.get("ticker"))

    try:
        quantity = int(request.POST.get("quantity"))
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "message": "Cantidad inválida."}, status=400
        )

    return stock, quantity


@require_POST
def buy(request):
    parsed = _parse_operation(request)
    if isinstance(parsed, JsonResponse):
        return parsed
    stock, quantity = parsed

    try:
        market.buy(request.user, stock, quantity)
    except ValueError as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    account = get_or_create_coin_account(request.user)
    return JsonResponse(
        {
            "success": True,
            "message": f"Compraste {quantity} {stock.ticker}.",
            "bank_balance": int(account.balance),
        }
    )


@require_POST
def sell(request):
    parsed = _parse_operation(request)
    if isinstance(parsed, JsonResponse):
        return parsed
    stock, quantity = parsed

    try:
        pnl = market.sell(request.user, stock, quantity)
    except ValueError as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    account = get_or_create_coin_account(request.user)
    verb = "Ganaste" if pnl >= 0 else "Perdiste"
    return JsonResponse(
        {
            "success": True,
            "message": f"Vendiste {quantity} {stock.ticker}. {verb} {abs(pnl)}.",
            "bank_balance": int(account.balance),
        }
    )
