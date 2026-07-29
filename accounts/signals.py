"""
Provisioning de un usuario nuevo.

Cuando se crea un `User`, se le arma de una la empresa, la cuenta de monedas y
la partida del clicker. Antes esto pasaba de forma perezosa (la primera vez que
se usaba cada cosa, vía `get_or_create`); ahora se hace al alta para no dejar un
usuario a medio inicializar. Sigue siendo idempotente: todo usa `get_or_create`,
así que si algo ya existía no se duplica (los `get_or_create` perezosos quedan
como red de seguridad para usuarios creados antes de este signal).
"""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from bank.services.provisioning import (
    get_or_create_coin_account,
    get_or_create_company,
)
from clicker.models import GameState


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def provision_new_user(sender, instance, created, **kwargs):
    """Arma empresa + cuenta de monedas + partida para cada usuario nuevo."""
    if not created:
        return

    get_or_create_company(instance)
    get_or_create_coin_account(instance)
    GameState.objects.get_or_create(user=instance)
