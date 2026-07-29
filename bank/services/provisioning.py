"""
Alta de la empresa y su cuenta principal para un usuario.

Se resuelve de forma perezosa (la primera vez que hace falta, p. ej. en el
primer depósito) con `get_or_create`, así que es idempotente: llamarlo mil
veces deja siempre una sola empresa y una sola cuenta de monedas por usuario.
"""

from ..models import BankAccount, Company


def get_or_create_company(user):
    """Devuelve la empresa del usuario, creándola si todavía no existe."""
    company, _ = Company.objects.get_or_create(
        user=user,
        defaults={"name": user.username},
    )
    return company


def get_or_create_coin_account(user):
    """
    Devuelve la cuenta en monedas del usuario (la que alimenta el clicker),
    creando la empresa y/o la cuenta si hace falta.
    """
    company = get_or_create_company(user)

    account, _ = BankAccount.objects.get_or_create(
        company=company,
        currency=BankAccount.Currency.COIN,
        defaults={
            "alias": "Bóveda de monedas",
            "number": f"COIN-{user.pk:08d}",
        },
    )
    return account
