"""
Puente entre el clicker (monedas del juego) y el banco (monedas en BD).

Vive en el app `clicker` a propósito: es el juego el que decide llevar sus
monedas al banco, así la dependencia va `clicker -> bank` (lo específico
depende de lo genérico) y no al revés. `bank` no sabe que existe el clicker.

`deposit` y `withdraw` son espejo: ambos acreditan primero la producción idle
pendiente del clicker (regla del proyecto) antes de tocar el estado, y devuelven
el estado serializado del juego junto al nuevo saldo del banco. Todo corre
dentro de una única `transaction.atomic()` con la partida bloqueada
(`lock=True`), así dos requests concurrentes no pueden duplicar monedas.
"""

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from bank.services.deposits import deposit_coins
from bank.services.provisioning import get_or_create_coin_account
from bank.services.withdrawals import withdraw_coins
from config.http import json_endpoint

from ..services.game_state import (
    get_game_state,
    save_game_state,
    serialize_state,
)
from ..services.production import calculate_offline_production


@login_required
@require_POST
@json_endpoint
@transaction.atomic
def deposit(request):
    """Deposita en el banco todas las monedas de la partida del jugador."""
    state = get_game_state(request, lock=True)
    calculate_offline_production(state)

    coins = state.coins

    if coins <= 0:
        raise ValueError("No tenés monedas para depositar.")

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


@login_required
@require_POST
@json_endpoint
@transaction.atomic
def withdraw(request):
    """
    Retira monedas del banco de vuelta a la partida del clicker.

    Acepta `amount` (POST); si no viene, retira todo el saldo. Se trabaja en
    monedas enteras a ambos lados para no "evaporar" fracciones al pasar al
    clicker (las monedas del juego son int).
    """
    account = get_or_create_coin_account(request.user)
    available = int(account.balance)

    raw_amount = request.POST.get("amount")
    try:
        amount = int(raw_amount) if raw_amount else available
    except (TypeError, ValueError):
        raise ValueError("Monto inválido.")

    if amount <= 0:
        raise ValueError("No tenés saldo para retirar.")

    withdraw_coins(request.user, amount, description="Retiro hacia Coin Forge")

    state = get_game_state(request, lock=True)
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
