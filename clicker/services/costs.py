"""
Cálculo de costos del juego.

Funciones puras: reciben números y devuelven números, sin tocar
la sesión ni el request.
"""

import math


def get_click_upgrade_cost(level):
    """
    Cada mejora cuesta más que la anterior.
    Nivel 0: 10
    Nivel 1: 15
    Nivel 2: 22
    """
    return math.floor(10 * (1.5 ** level))


def get_generator_cost(generator_count):
    """
    El precio del generador aumenta según cuántos tenga el jugador.
    """
    return math.floor(25 * (1.7 ** generator_count))
