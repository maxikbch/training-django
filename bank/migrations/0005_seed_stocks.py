"""Siembra el catálogo de acciones (ficticias) del mercado."""

from decimal import Decimal

from django.db import migrations
from django.utils import timezone


# (ticker, nombre, precio inicial, volatilidad, tendencia)
STOCKS = [
    ("FORG", "Coin Forge Industries", Decimal("100.00"), Decimal("0.04"), Decimal("0.002")),
    ("PXEL", "Pixel Dynamics", Decimal("45.00"), Decimal("0.08"), Decimal("0.000")),
    ("GOLD", "Aurum Reserve", Decimal("250.00"), Decimal("0.02"), Decimal("0.001")),
    ("MEME", "Memetics Corp", Decimal("12.00"), Decimal("0.15"), Decimal("-0.001")),
    ("NOVA", "Nova Energy", Decimal("78.00"), Decimal("0.06"), Decimal("0.003")),
    ("BANK", "Gleni Financial", Decimal("60.00"), Decimal("0.03"), Decimal("0.000")),
]


def seed_stocks(apps, schema_editor):
    Stock = apps.get_model("bank", "Stock")
    now = timezone.now()

    for ticker, name, price, volatility, drift in STOCKS:
        Stock.objects.get_or_create(
            ticker=ticker,
            defaults={
                "name": name,
                "current_price": price,
                "volatility": volatility,
                "drift": drift,
                "price_anchor": now,
                "is_active": True,
            },
        )


def unseed_stocks(apps, schema_editor):
    Stock = apps.get_model("bank", "Stock")
    Stock.objects.filter(ticker__in=[row[0] for row in STOCKS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("bank", "0004_stock_holding_stockprice"),
    ]

    operations = [
        migrations.RunPython(seed_stocks, unseed_stocks),
    ]
