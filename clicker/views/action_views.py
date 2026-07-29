"""
Acciones del juego que no son compras: click, cobro de producción idle
y reinicio de partida.

Todas son endpoints JSON que reciben POST. Cada vista corre dentro de una
transacción y toma la partida con `lock=True`, así el
`calculate_offline_production` + la mutación + el `save` no se pisan con otro
request del mismo usuario (ver `clicker.services.game_state.get_game_state`).
"""

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..services.game_state import (
    get_game_state,
    reset_game_state,
    save_game_state,
    serialize_state,
)
from ..services.production import calculate_offline_production


@login_required
@require_POST
@transaction.atomic
def click(request):
    state = get_game_state(request, lock=True)
    calculate_offline_production(state)

    state.coins += state.coins_per_click

    save_game_state(state)

    return JsonResponse(
        {
            "success": True,
            "state": serialize_state(state),
        }
    )


@login_required
@require_POST
@transaction.atomic
def collect_generators(request):
    state = get_game_state(request, lock=True)
    produced_coins = calculate_offline_production(state)

    save_game_state(state)

    return JsonResponse(
        {
            "success": True,
            "produced_coins": produced_coins,
            "state": serialize_state(state),
        }
    )


@login_required
@require_POST
@transaction.atomic
def reset_game(request):
    state = reset_game_state(request)

    return JsonResponse(
        {
            "success": True,
            "message": "Partida reiniciada.",
            "state": serialize_state(state),
        }
    )
