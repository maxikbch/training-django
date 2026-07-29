"""
Compras: mejora de click y generador automático.

Ambas devuelven HTTP 400 con `success: False` cuando el jugador no
puede pagar el costo.
"""

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..services.costs import get_click_upgrade_cost, get_generator_cost
from ..services.game_state import (
    get_game_state,
    save_game_state,
    serialize_state,
)
from ..services.production import calculate_offline_production


@login_required
@require_POST
def buy_click_upgrade(request):
    state = get_game_state(request)
    calculate_offline_production(state)

    cost = get_click_upgrade_cost(state.click_upgrade_level)

    if state.coins < cost:
        return JsonResponse(
            {
                "success": False,
                "message": "No tenés suficientes monedas.",
                "state": serialize_state(state),
            },
            status=400,
        )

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
def buy_generator(request):
    state = get_game_state(request)
    calculate_offline_production(state)

    cost = get_generator_cost(state.generators)

    if state.coins < cost:
        return JsonResponse(
            {
                "success": False,
                "message": "No tenés suficientes monedas.",
                "state": serialize_state(state),
            },
            status=400,
        )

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
