"""
Gamificación: niveles (tiers) de empresa y ranking (leaderboard).

El `tier` de una empresa sale de su saldo total. El ranking se resuelve con el
QuerySet custom `Company.objects.leaderboard()`, que anota el saldo con una sola
query agregada (sin caer en N+1); ver `CompanyQuerySet` en `bank/models.py`.
"""

from decimal import Decimal

from ..models import Company


# (nombre, umbral mínimo de saldo). Ordenados de mayor a menor.
TIER_THRESHOLDS = [
    ("oro", Decimal("100000")),
    ("plata", Decimal("10000")),
    ("bronce", Decimal("0")),
]


def tier_for(balance):
    """Devuelve el nombre del nivel para un saldo dado."""
    for name, threshold in TIER_THRESHOLDS:
        if balance >= threshold:
            return name
    return "bronce"


def leaderboard(limit=20):
    """
    Empresas ordenadas por saldo total (desc), anotadas con `balance`.

    Fachada estable sobre `Company.objects.leaderboard()` para no atar los
    llamadores (vistas, tests) al manager.
    """
    return Company.objects.leaderboard(limit=limit)
