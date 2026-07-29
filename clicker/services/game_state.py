"""
Estado del juego.

El estado por usuario vive en la base de datos (modelo `GameState`),
no en la sesión. Este módulo concentra cómo se lee, se guarda, se
reinicia y se serializa ese estado.
"""

from django.utils import timezone

from ..models import GameState
from .costs import get_click_upgrade_cost, get_generator_cost


# Valores de una partida recién empezada. La fuente de verdad son los
# `default=` del modelo; esto es solo para reiniciar campos en un reset.
INITIAL_VALUES = {
    "coins": 0,
    "coins_per_click": 1,
    "click_upgrade_level": 0,
    "generators": 0,
}


def get_game_state(request, *, lock=False):
    """
    Obtiene la partida del usuario logueado, creándola la primera vez.

    Requiere `request.user` autenticado (las vistas usan `@login_required`).

    Con `lock=True` bloquea la fila (`SELECT ... FOR UPDATE`) para serializar
    lecturas-modificación-escritura concurrentes sobre la misma partida (p. ej.
    un click y el depósito llegando a la vez). Debe llamarse dentro de un
    bloque `transaction.atomic()`; en SQLite el lock es un no-op y la garantía
    la da la transacción, en Postgres serializa de verdad.
    """
    manager = GameState.objects
    if lock:
        manager = manager.select_for_update()

    state, _ = manager.get_or_create(user=request.user)
    return state


def save_game_state(state):
    state.save()


def reset_game_state(request):
    """
    Reinicia la partida del usuario a los valores iniciales.

    La vista que lo llama corre dentro de `transaction.atomic()`, así que toma
    la fila con lock para no pisarse con otro request en curso.
    """
    state = get_game_state(request, lock=True)

    for field, value in INITIAL_VALUES.items():
        setattr(state, field, value)
    state.last_collection = timezone.now()

    state.save()
    return state


def serialize_state(state):
    """
    Devuelve solamente la información que necesita el frontend.

    Es la única fuente de verdad del JSON que se manda: también calcula
    los costos de la *próxima* mejora/generador. Si cambia acá, hay que
    actualizar `updateInterface` en el frontend.
    """
    return {
        "coins": state.coins,
        "coins_per_click": state.coins_per_click,
        "click_upgrade_level": state.click_upgrade_level,
        "click_upgrade_cost": get_click_upgrade_cost(
            state.click_upgrade_level
        ),
        "generators": state.generators,
        "generator_cost": get_generator_cost(state.generators),
        "coins_per_second": state.generators,
    }
