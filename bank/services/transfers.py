"""
Transferencias entre cuentas.

`resolve_account` encuentra la cuenta destino a partir de un identificador
flexible (número de cuenta, o empresa por username/CUIT → su cuenta de
monedas). `transfer` mueve el dinero de forma atómica: o se escriben las dos
patas (débito en origen + crédito en destino) o ninguna.
"""

from decimal import Decimal

from django.db import transaction
from django.db.models import Q

from ..models import BankAccount, BankTransaction
from .ledger import record


def resolve_account(identifier):
    """
    Resuelve la cuenta destino desde un identificador.

    Busca, en orden: número de cuenta exacto; si no, una empresa cuyo usuario
    o CUIT coincida, y devuelve su cuenta de monedas. Lanza `LookupError` si
    no hay match (o si es ambiguo).
    """
    identifier = (identifier or "").strip()

    if not identifier:
        raise LookupError("Indicá una cuenta o empresa destino.")

    account = BankAccount.objects.filter(number=identifier).first()
    if account:
        return account

    matches = BankAccount.objects.filter(
        Q(company__user__username__iexact=identifier)
        | Q(company__tax_id=identifier),
        currency=BankAccount.Currency.COIN,
    )

    if not matches:
        raise LookupError("No se encontró la cuenta o empresa destino.")
    if len(matches) > 1:
        raise LookupError("El destino es ambiguo; usá el número de cuenta.")

    return matches[0]


def transfer(source, dest, amount, description=""):
    """
    Transfiere `amount` de `source` a `dest` atómicamente.

    Valida monto positivo, que no sean la misma cuenta y saldo suficiente.
    Devuelve (movimiento_salida, movimiento_entrada).
    """
    amount = Decimal(amount)

    if amount <= 0:
        raise ValueError("El monto a transferir debe ser mayor a cero.")
    if source.pk == dest.pk:
        raise ValueError("No podés transferir a la misma cuenta.")

    with transaction.atomic():
        if source.balance < amount:
            raise ValueError("Saldo insuficiente para la transferencia.")

        out = record(
            source,
            BankTransaction.Kind.TRANSFER_OUT,
            amount,
            description=description or f"Transferencia a {dest.number}",
        )
        incoming = record(
            dest,
            BankTransaction.Kind.TRANSFER_IN,
            amount,
            description=description or f"Transferencia de {source.number}",
        )

    return out, incoming
