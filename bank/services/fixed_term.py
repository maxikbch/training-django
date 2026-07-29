"""
Plazos fijos: abrir y liquidar.

Los planes corren en tiempo real (segundos/minutos) para que se sientan vivos
dentro de una sesión de juego. Abrir un plazo debita el capital de la cuenta;
liquidarlo lo devuelve, con interés si venció o con penalidad si se retira
antes.
"""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from ..models import BankTransaction, FixedTermDeposit
from .ledger import record
from .provisioning import get_or_create_coin_account


# clave -> (etiqueta, duración en segundos, tasa de interés, tasa de penalidad)
PLANS = {
    "corto": ("30 segundos · 5%", 30, Decimal("0.05"), Decimal("0.05")),
    "medio": ("2 minutos · 15%", 120, Decimal("0.15"), Decimal("0.05")),
    "largo": ("5 minutos · 40%", 300, Decimal("0.40"), Decimal("0.05")),
}


def open_fixed_term(user, amount, plan_key):
    """
    Abre un plazo fijo por `amount` usando el plan `plan_key`.

    Debita el capital de la cuenta de monedas (atómico con la creación del
    plazo) y devuelve el `FixedTermDeposit`.
    """
    if plan_key not in PLANS:
        raise ValueError("Plan de plazo fijo inválido.")

    amount = Decimal(amount)
    if amount <= 0:
        raise ValueError("El capital debe ser mayor a cero.")

    _label, seconds, rate, penalty_rate = PLANS[plan_key]
    account = get_or_create_coin_account(user)

    with transaction.atomic():
        if account.balance < amount:
            raise ValueError("Saldo insuficiente para abrir el plazo fijo.")

        record(
            account,
            BankTransaction.Kind.FIXED_TERM_OPEN,
            amount,
            description=f"Apertura de plazo fijo ({PLANS[plan_key][0]})",
        )
        deposit = FixedTermDeposit.objects.create(
            account=account,
            principal=amount,
            rate=rate,
            penalty_rate=penalty_rate,
            matures_at=timezone.now() + timedelta(seconds=seconds),
        )

    return deposit


def settle_fixed_term(deposit):
    """
    Liquida un plazo fijo y devuelve el capital a la cuenta.

    - Si venció: capital (`FIXED_TERM_SETTLE`) + interés (`INTEREST`).
    - Si es anticipado: capital (`FIXED_TERM_SETTLE`) − penalidad (`FEE`).

    Devuelve el interés neto acreditado (negativo si hubo penalidad).
    """
    if deposit.status != FixedTermDeposit.Status.OPEN:
        raise ValueError("Este plazo fijo ya fue liquidado.")

    account = deposit.account

    with transaction.atomic():
        record(
            account,
            BankTransaction.Kind.FIXED_TERM_SETTLE,
            deposit.principal,
            description="Liquidación de plazo fijo",
        )

        if deposit.is_mature:
            net = deposit.projected_interest
            record(
                account,
                BankTransaction.Kind.INTEREST,
                deposit.projected_interest,
                description="Interés de plazo fijo",
            )
        else:
            net = -deposit.penalty_amount
            if deposit.penalty_amount > 0:
                record(
                    account,
                    BankTransaction.Kind.FEE,
                    deposit.penalty_amount,
                    description="Penalidad por retiro anticipado",
                )

        deposit.status = FixedTermDeposit.Status.SETTLED
        deposit.settled_at = timezone.now()
        deposit.save(update_fields=["status", "settled_at"])

    return net
