"""
Producción automática (idle) de los generadores.

La producción es en base al tiempo transcurrido, no a "ticks":
se compara el reloj actual contra el último `last_collection`
guardado en el estado (un `DateTimeField`).
"""

from django.utils import timezone


def calculate_offline_production(state):
    """
    Calcula cuántas monedas generaron automáticamente los generadores
    desde la última actualización, las acredita en el estado y reinicia
    el `last_collection`.

    IMPORTANTE: toda vista que modifique el estado debe llamar a esta
    función ANTES de aplicar su propio cambio, para no descartar las
    monedas idle pendientes. No persiste sola: el `save` lo hace la vista.
    """
    now = timezone.now()
    last_collection = state.last_collection or now

    elapsed_seconds = max(0.0, (now - last_collection).total_seconds())
    produced_coins = int(elapsed_seconds * state.generators)

    state.last_collection = now

    if produced_coins > 0:
        state.coins += produced_coins

    return produced_coins
