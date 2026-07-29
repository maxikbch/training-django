"""Vistas que renderizan páginas HTML (pintado inicial)."""

from django.shortcuts import render

from ..services.game_state import (
    get_game_state,
    save_game_state,
    serialize_state,
)
from ..services.production import calculate_offline_production


def index(request):
    state = get_game_state(request)
    calculate_offline_production(state)
    save_game_state(request, state)

    context = serialize_state(state)

    return render(request, "clicker/index.html", context)
