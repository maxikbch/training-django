"""
Paquete de vistas del banco.

Se reexportan todas las vistas para que `urls.py` pueda seguir usándolas como
`views.<name>` (mismo patrón que `clicker/views/`).
"""

from .account_views import (
    AccountCreateView,
    AccountDeleteView,
    AccountListView,
    AccountUpdateView,
)
from .fixed_term_views import open_deposit, settle_deposit
from .market_views import buy, market_page, prices, sell
from .page_views import dashboard, statement
from .transaction_views import transfer_view

__all__ = [
    "dashboard",
    "statement",
    "transfer_view",
    "open_deposit",
    "settle_deposit",
    "market_page",
    "prices",
    "buy",
    "sell",
    "AccountListView",
    "AccountCreateView",
    "AccountUpdateView",
    "AccountDeleteView",
]
