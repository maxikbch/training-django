"""
Paquete de vistas del clicker.

Se reexportan todas las vistas para que el resto del proyecto pueda
seguir importándolas como `views.index`, `views.click`, etc.
"""

from .page_views import index
from .action_views import click, collect_generators, reset_game
from .upgrade_views import buy_click_upgrade, buy_generator
from .bank_bridge_views import deposit, withdraw

__all__ = [
    "index",
    "click",
    "collect_generators",
    "reset_game",
    "buy_click_upgrade",
    "buy_generator",
    "deposit",
    "withdraw",
]
