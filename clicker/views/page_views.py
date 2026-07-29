"""Vistas que renderizan páginas HTML (pintado inicial)."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from bank.services.provisioning import get_or_create_coin_account

from ..services.game_state import (
    get_game_state,
    save_game_state,
    serialize_state,
)
from ..services.production import calculate_offline_production


@login_required
def index(request):
    state = get_game_state(request)
    calculate_offline_production(state)
    save_game_state(state)

    context = serialize_state(state)

    # Saldo de la bóveda de monedas del banco (crea empresa+cuenta la
    # primera vez, de forma idempotente).
    account = get_or_create_coin_account(request.user)
    context["bank_balance"] = int(account.balance)

    return render(request, "clicker/index.html", context)
