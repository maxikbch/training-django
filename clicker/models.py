"""
Estado del juego persistido en base de datos.

Antes cada partida vivía en `request.session`; ahora cada usuario tiene
una única fila `GameState` (relación 1:1 con `User`, igual que `Company`
en el banco). El estado deja de ser anónimo: hay que estar logueado para
jugar.
"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class GameState(models.Model):
    """
    Partida de un usuario: monedas, poder de click y generadores.

    `last_collection` es el reloj desde el que se calcula la producción
    idle acumulada (análogo al `price_anchor` de `Stock` en el banco).
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="game_state",
        verbose_name="usuario",
    )
    # Las monedas pueden crecer mucho con producción idle: BigInteger.
    coins = models.BigIntegerField("monedas", default=0)
    coins_per_click = models.IntegerField("monedas por click", default=1)
    click_upgrade_level = models.IntegerField("nivel de mejora de click", default=0)
    generators = models.IntegerField("generadores", default=0)
    last_collection = models.DateTimeField(
        "último cobro", default=timezone.now
    )

    class Meta:
        verbose_name = "partida"
        verbose_name_plural = "partidas"

    def __str__(self):
        return f"Partida de {self.user} ({self.coins} monedas)"
