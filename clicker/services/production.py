"""
Producción automática (idle) de los generadores.

La producción es en base al tiempo transcurrido, no a "ticks":
se compara el reloj actual contra el último `last_collection`
guardado en el estado.
"""

import time


def calculate_offline_production(state):
    """
    Calcula cuántas monedas generaron automáticamente los generadores
    desde la última actualización, las acredita en el estado y reinicia
    el `last_collection`.

    IMPORTANTE: toda vista que modifique el estado debe llamar a esta
    función ANTES de aplicar su propio cambio, para no descartar las
    monedas idle pendientes.
    """
    current_time = time.time()
    last_collection = state.get("last_collection") or current_time

    elapsed_seconds = max(0, current_time - last_collection)
    produced_coins = int(elapsed_seconds * state["generators"])

    state["last_collection"] = current_time

    if produced_coins > 0:
        state["coins"] += produced_coins

    return produced_coins
