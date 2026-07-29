"""
Lógica de retiros: sacar monedas de la cuenta del banco (vuelven al clicker).

Espejo de `deposits.deposit_coins`, pero valida que haya saldo suficiente
antes de escribir el débito.
"""

from decimal import Decimal

from django.db import transaction

from ..models import BankAccount, BankTransaction
from .ledger import record
from .provisioning import get_or_create_coin_account


def withdraw_coins(user, amount, description=""):
    """
    Registra un retiro de `amount` monedas de la cuenta del usuario.

    Valida saldo suficiente (lanza `ValueError` si no alcanza) y devuelve la
    transacción creada. El chequeo de saldo y el débito corren dentro de una
    transacción con la cuenta bloqueada (`select_for_update`), así dos retiros
    concurrentes no pueden sobregirar leyendo el mismo saldo (en SQLite el lock
    es no-op y la garantía la da el `atomic`; en Postgres serializa de verdad).
    """
    amount = Decimal(amount)

    if amount <= 0:
        raise ValueError("El monto a retirar debe ser mayor a cero.")

    account = get_or_create_coin_account(user)

    with transaction.atomic():
        # Re-tomamos la cuenta con lock dentro de la transacción: el saldo se
        # deriva del ledger, así que bloqueamos la fila de la cuenta para
        # serializar los retiros que compiten por ese mismo saldo.
        account = BankAccount.objects.select_for_update().get(pk=account.pk)

        if account.balance < amount:
            raise ValueError("No tenés saldo suficiente para retirar ese monto.")

        return record(
            account,
            BankTransaction.Kind.WITHDRAWAL,
            amount,
            description=description,
        )
