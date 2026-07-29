"""
Compras: mejora de click y generador automático.

Ambas levantan `ValueError` cuando el jugador no puede pagar el costo; el
decorador `json_endpoint` lo traduce a un HTTP 400 con `success: False`. Corren
dentro de una transacción con la partida bloqueada (ver `action_views`).
"""

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from config.http import json_endpoint

from ..services.costs import get_click_upgrade_cost, get_generator_cost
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
def buy_click_upgrade(request):
    state = get_game_state(request, lock=True)
    calculate_offline_production(state)

    cost = get_click_upgrade_cost(state.click_upgrade_level)

    if state.coins < cost:
        raise ValueError("No tenés suficientes monedas.")

    state.coins -= cost
    state.click_upgrade_level += 1
    state.coins_per_click += 1

    save_game_state(state)

    return JsonResponse(
        {
            "success": True,
            "message": "¡Poder por click mejorado!",
            "state": serialize_state(state),
        }
    )


@login_required
@require_POST
@json_endpoint
@transaction.atomic
def buy_generator(request):
    state = get_game_state(request, lock=True)
    calculate_offline_production(state)

    cost = get_generator_cost(state.generators)

    if state.coins < cost:
        raise ValueError("No tenés suficientes monedas.")

    state.coins -= cost
    state.generators += 1

    save_game_state(state)

    return JsonResponse(
        {
            "success": True,
            "message": "¡Generador comprado!",
            "state": serialize_state(state),
        }
    )
