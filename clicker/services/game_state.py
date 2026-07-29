"""
Estado del juego.

Todo el estado por visitante vive en la sesión (`request.session`),
no hay modelos de base de datos. Este módulo concentra cómo se lee,
se guarda y se serializa ese estado.
"""

import time

from .costs import get_click_upgrade_cost, get_generator_cost


SESSION_KEY = "clicker_state"

INITIAL_STATE = {
    "coins": 0,
    "coins_per_click": 1,
    "click_upgrade_level": 0,
    "generators": 0,
    "last_collection": None,
}


def get_game_state(request):
    """
    Obtiene el estado del juego desde la sesión.

    Si todavía no existe, crea el estado inicial.
    """
    state = request.session.get(SESSION_KEY)

    if state is None:
        state = create_initial_state()
        save_game_state(request, state)

    return state


def save_game_state(request, state):
    request.session[SESSION_KEY] = state
    request.session.modified = True


def create_initial_state():
    """Crea una copia fresca del estado inicial con el reloj arrancado."""
    state = INITIAL_STATE.copy()
    state["last_collection"] = time.time()
    return state


def serialize_state(state):
    """
    Devuelve solamente la información que necesita el frontend.

    Es la única fuente de verdad del JSON que se manda: también calcula
    los costos de la *próxima* mejora/generador. Si cambia acá, hay que
    actualizar `updateInterface` en el frontend.
    """
    return {
        "coins": state["coins"],
        "coins_per_click": state["coins_per_click"],
        "click_upgrade_level": state["click_upgrade_level"],
        "click_upgrade_cost": get_click_upgrade_cost(
            state["click_upgrade_level"]
        ),
        "generators": state["generators"],
        "generator_cost": get_generator_cost(state["generators"]),
        "coins_per_second": state["generators"],
    }
