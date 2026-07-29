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


def get_game_state(request):
    """
    Obtiene la partida del usuario logueado, creándola la primera vez.

    Requiere `request.user` autenticado (las vistas usan `@login_required`).
    """
    state, _ = GameState.objects.get_or_create(user=request.user)
    return state


def save_game_state(state):
    state.save()


def reset_game_state(request):
    """Reinicia la partida del usuario a los valores iniciales."""
    state = get_game_state(request)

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
