"""
Migración de DATOS: normaliza filas que podrían violar las CheckConstraint /
UniqueConstraint que agrega la migración siguiente (0007).

Se corre ANTES de crear las constraints para que `migrate` no falle sobre datos
preexistentes. En una base limpia no toca nada (es idempotente); la función
reversa es un no-op porque no se puede "des-normalizar".
"""

from django.db import migrations
from django.db.models import Count


def normalize(apps, schema_editor):
    BankTransaction = apps.get_model("bank", "BankTransaction")
    Holding = apps.get_model("bank", "Holding")
    FixedTermDeposit = apps.get_model("bank", "FixedTermDeposit")
    BankAccount = apps.get_model("bank", "BankAccount")

    # amount > 0: el monto siempre es positivo (el signo lo da el kind).
    BankTransaction.objects.filter(amount__lte=0).delete()

    # quantity >= 0: no puede haber tenencias con cantidad negativa.
    Holding.objects.filter(quantity__lt=0).update(quantity=0)

    # principal > 0: plazos fijos sin capital no tienen sentido.
    FixedTermDeposit.objects.filter(principal__lte=0).delete()

    # Una sola cuenta COIN por empresa: si hubiera duplicados, se conserva la
    # más antigua y se desactivan las demás cambiándolas de moneda no-COIN.
    duplicated = (
        BankAccount.objects.filter(currency="COIN")
        .values("company")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
    )
    for row in duplicated:
        coin_accounts = list(
            BankAccount.objects.filter(
                company_id=row["company"], currency="COIN"
            ).order_by("opened_at", "id")
        )
        for extra in coin_accounts[1:]:
            extra.currency = "ARS"
            extra.save(update_fields=["currency"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("bank", "0005_seed_stocks"),
    ]

    operations = [
        migrations.RunPython(normalize, noop),
    ]
