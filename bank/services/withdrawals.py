"""
Lógica de retiros: sacar monedas de la cuenta del banco (vuelven al clicker).

Espejo de `deposits.deposit_coins`, pero valida que haya saldo suficiente
antes de escribir el débito.
"""

from decimal import Decimal

from ..models import BankTransaction
from .ledger import record
from .provisioning import get_or_create_coin_account


def withdraw_coins(user, amount, description=""):
    """
    Registra un retiro de `amount` monedas de la cuenta del usuario.

    Valida saldo suficiente (lanza `ValueError` si no alcanza) y devuelve la
    transacción creada.
    """
    amount = Decimal(amount)

    if amount <= 0:
        raise ValueError("El monto a retirar debe ser mayor a cero.")

    account = get_or_create_coin_account(user)

    if account.balance < amount:
        raise ValueError("No tenés saldo suficiente para retirar ese monto.")

    return record(
        account,
        BankTransaction.Kind.WITHDRAWAL,
        amount,
        description=description,
    )
