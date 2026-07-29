"""
Lógica de depósitos: acreditar monedas en la cuenta del usuario.

No sabe nada de HTTP ni de la sesión del clicker; recibe datos ya resueltos
y devuelve el `BankTransaction` creado. La vista es la que orquesta.
"""

from ..models import BankTransaction
from .ledger import record
from .provisioning import get_or_create_coin_account


def deposit_coins(user, amount, description=""):
    """
    Registra un depósito de `amount` monedas en la cuenta de monedas del
    usuario y devuelve la transacción creada.

    `amount` puede venir como int (monedas del clicker); `ledger.record` lo
    normaliza a Decimal y valida que sea positivo.
    """
    account = get_or_create_coin_account(user)

    return record(
        account,
        BankTransaction.Kind.DEPOSIT,
        amount,
        description=description,
    )
