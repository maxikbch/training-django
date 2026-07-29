"""
Escritura del libro mayor (ledger).

Punto único donde se crean movimientos: normaliza el monto a `Decimal`,
valida que sea positivo y persiste la fila. El *signo* (si suma o resta al
saldo) lo decide el `kind` vía `BankTransaction.DEBIT_KINDS`, no el llamador;
por eso el monto guardado siempre es positivo.
"""

from decimal import Decimal

from ..models import BankTransaction


def record(account, kind, amount, description=""):
    """
    Registra un movimiento en `account` y devuelve el `BankTransaction`.

    `amount` se guarda siempre en positivo; que reste o sume depende de `kind`.
    """
    amount = Decimal(amount)

    if amount <= 0:
        raise ValueError("El monto del movimiento debe ser mayor a cero.")

    return BankTransaction.objects.create(
        account=account,
        kind=kind,
        amount=amount,
        description=description,
    )
