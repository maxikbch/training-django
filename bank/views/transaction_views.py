"""
Endpoints JSON que mueven monedas entre el clicker (sesión) y el banco (BD).

`deposit` y `withdraw` son espejo: ambos acreditan primero la producción idle
pendiente del clicker (regla del proyecto) antes de tocar el estado, y
devuelven el estado serializado del juego junto al nuevo saldo del banco.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from clicker.services.game_state import (
    get_game_state,
    save_game_state,
    serialize_state,
)
from clicker.services.production import calculate_offline_production

from ..services.deposits import deposit_coins
from ..services.provisioning import get_or_create_coin_account
from ..services.transfers import resolve_account, transfer
from ..services.withdrawals import withdraw_coins
from .helpers import require_login


@require_POST
def deposit(request):
    """Deposita en el banco todas las monedas de la sesión del jugador."""
    denied = require_login(request)
    if denied:
        return denied

    state = get_game_state(request)
    calculate_offline_production(state)

    coins = state.coins

    if coins <= 0:
        return JsonResponse(
            {"success": False, "message": "No tenés monedas para depositar."},
            status=400,
        )

    deposit_coins(request.user, coins, description="Depósito desde Coin Forge")

    state.coins = 0
    save_game_state(state)

    account = get_or_create_coin_account(request.user)

    return JsonResponse(
        {
            "success": True,
            "message": f"Depositaste {coins} monedas en el banco.",
            "bank_balance": int(account.balance),
            "state": serialize_state(state),
        }
    )


@require_POST
def withdraw(request):
    """
    Retira monedas del banco de vuelta a la sesión del clicker.

    Acepta `amount` (POST); si no viene, retira todo el saldo. Se trabaja en
    monedas enteras a ambos lados para no "evaporar" fracciones al pasar a la
    sesión (las monedas del clicker son int).
    """
    denied = require_login(request)
    if denied:
        return denied

    account = get_or_create_coin_account(request.user)
    available = int(account.balance)

    raw_amount = request.POST.get("amount")
    try:
        amount = int(raw_amount) if raw_amount else available
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "message": "Monto inválido."}, status=400
        )

    if amount <= 0:
        return JsonResponse(
            {"success": False, "message": "No tenés saldo para retirar."},
            status=400,
        )

    try:
        withdraw_coins(request.user, amount, description="Retiro hacia Coin Forge")
    except ValueError as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    state = get_game_state(request)
    calculate_offline_production(state)
    state.coins += amount
    save_game_state(state)

    return JsonResponse(
        {
            "success": True,
            "message": f"Retiraste {amount} monedas del banco.",
            "bank_balance": int(account.balance),
            "state": serialize_state(state),
        }
    )


@require_POST
def transfer_view(request):
    """Transfiere monedas de la cuenta del usuario a otra empresa/cuenta."""
    denied = require_login(request)
    if denied:
        return denied

    source = get_or_create_coin_account(request.user)

    raw_amount = request.POST.get("amount")
    try:
        amount = int(raw_amount)
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "message": "Monto inválido."}, status=400
        )

    try:
        dest = resolve_account(request.POST.get("destino"))
        transfer(source, dest, amount)
    except (ValueError, LookupError) as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    return JsonResponse(
        {
            "success": True,
            "message": f"Transferiste {amount} monedas a {dest.company.name}.",
            "bank_balance": int(source.balance),
        }
    )
