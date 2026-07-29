"""
Modelos del banco de Coin Forge.

Jerarquía: cada usuario **es** una empresa (`Company`, relación 1:1 con
`User`); una empresa tiene cuentas (`BankAccount`) y cada cuenta lleva un
libro mayor de movimientos (`BankTransaction`).

Decisión de diseño: el *saldo* no se guarda en la base, se **calcula** a
partir de las transacciones (depósitos menos retiros). Así nunca se puede
desincronizar con el ledger, que es la fuente de verdad.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Case, DecimalField, F, Q, Sum, Value, When
from django.db.models.functions import Coalesce
from django.utils import timezone


def _balance_expression(prefix):
    """
    Expresión de saldo reutilizable: suma los créditos y resta los débitos de
    un conjunto de movimientos. `prefix` es el path al related de transacciones
    (`"transactions"` desde una cuenta, `"accounts__transactions"` desde una
    empresa). La clasificación crédito/débito sale de `BankTransaction.DEBIT_KINDS`.
    """
    return Coalesce(
        Sum(
            Case(
                When(
                    **{f"{prefix}__kind__in": BankTransaction.DEBIT_KINDS},
                    then=-F(f"{prefix}__amount"),
                ),
                default=F(f"{prefix}__amount"),
            )
        ),
        Value(Decimal("0")),
        output_field=DecimalField(max_digits=18, decimal_places=2),
    )


class CompanyQuerySet(models.QuerySet):
    """QuerySet de empresas con métodos reutilizables (saldo, ranking)."""

    def with_balance(self):
        """Anota el saldo total de cada empresa en una sola query (evita N+1)."""
        return self.annotate(balance=_balance_expression("accounts__transactions"))

    def leaderboard(self, limit=20):
        """Empresas ordenadas por saldo total (desc), anotadas con `balance`."""
        return self.with_balance().order_by("-balance", "name")[:limit]


class BankAccountQuerySet(models.QuerySet):
    """QuerySet de cuentas con el saldo anotable desde la base."""

    def with_balance(self):
        """
        Anota el saldo de cada cuenta (campo `saldo`) en una sola query. La
        propiedad `BankAccount.balance` usa ese valor anotado si está presente,
        así listar varias cuentas no dispara un aggregate por fila (N+1).
        """
        return self.annotate(saldo=_balance_expression("transactions"))


class Company(models.Model):
    """
    Empresa dueña de las cuentas. Es la contraparte en base de datos de un
    usuario del juego: relación uno a uno con `User`.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="company",
        verbose_name="usuario",
    )
    name = models.CharField("nombre", max_length=120)
    # El CUIT es opcional al crear la empresa (se autogenera junto al alta del
    # usuario) y se completa después desde el admin; único cuando está cargado.
    tax_id = models.CharField(
        "CUIT",
        max_length=20,
        unique=True,
        null=True,
        blank=True,
    )
    is_active = models.BooleanField("activa", default=True)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    # Relación muchos-a-muchos con las acciones que tiene la empresa. La tabla
    # intermedia es `Holding` (que además guarda cantidad y costo promedio), así
    # que se declara con `through=`. Permite `company.stocks.all()`.
    stocks = models.ManyToManyField(
        "Stock",
        through="Holding",
        related_name="companies",
        verbose_name="acciones",
        blank=True,
    )

    objects = CompanyQuerySet.as_manager()

    class Meta:
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def total_balance(self):
        """
        Suma de los saldos de todas las cuentas de la empresa.

        OJO: recorre las cuentas (una query de saldo por cuenta). Sirve para
        mostrar el total de *una* empresa, pero para rankings de muchas
        empresas usar un queryset anotado (ver `services/gamification.py`).
        """
        return sum(
            (account.balance for account in self.accounts.all()),
            Decimal("0"),
        )

    @property
    def tier(self):
        """Nivel de la empresa según su saldo total (gamificación)."""
        from .services.gamification import tier_for

        return tier_for(self.total_balance)


class BankAccount(models.Model):
    """Cuenta bancaria de una empresa."""

    class Currency(models.TextChoices):
        COIN = "COIN", "Monedas"
        ARS = "ARS", "Peso argentino"
        USD = "USD", "Dólar"

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="accounts",
        verbose_name="empresa",
    )
    alias = models.CharField("alias", max_length=60)
    number = models.CharField("número", max_length=30, unique=True)
    currency = models.CharField(
        "moneda",
        max_length=4,
        choices=Currency.choices,
        default=Currency.COIN,
    )
    is_active = models.BooleanField("activa", default=True)
    opened_at = models.DateTimeField("apertura", auto_now_add=True)

    objects = BankAccountQuerySet.as_manager()

    class Meta:
        verbose_name = "cuenta"
        verbose_name_plural = "cuentas"
        ordering = ["company__name", "alias"]
        constraints = [
            # Una sola cuenta de monedas (la que alimenta el clicker) por
            # empresa: refuerza en la base lo que hace `get_or_create_coin_account`.
            models.UniqueConstraint(
                fields=["company"],
                condition=Q(currency="COIN"),
                name="uniq_coin_account_por_empresa",
            ),
        ]

    def __str__(self):
        return f"{self.alias} ({self.number})"

    @property
    def balance(self):
        """
        Saldo calculado desde el ledger: los créditos suman, los débitos restan.

        Si el queryset trajo la cuenta con `with_balance()`, devuelve el saldo
        ya anotado (`saldo`) sin otra query; si no, lo calcula con un solo
        `aggregate`. La clasificación crédito/débito vive en
        `BankTransaction.DEBIT_KINDS`, así agregar un tipo es un solo lugar.
        """
        annotated = self.__dict__.get("saldo")
        if annotated is not None:
            return annotated

        total = self.transactions.aggregate(
            balance=Sum(
                Case(
                    When(
                        kind__in=BankTransaction.DEBIT_KINDS,
                        then=-models.F("amount"),
                    ),
                    default=models.F("amount"),
                )
            )
        )["balance"]

        return total or Decimal("0")


class BankTransaction(models.Model):
    """
    Movimiento sobre una cuenta. Libro mayor (ledger) append-only: es la
    fuente de verdad del saldo, que nunca se guarda sino que se deriva de acá.
    """

    class Kind(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Depósito"
        WITHDRAWAL = "WITHDRAWAL", "Retiro"
        TRANSFER_IN = "TRANSFER_IN", "Transferencia recibida"
        TRANSFER_OUT = "TRANSFER_OUT", "Transferencia enviada"
        INVEST_BUY = "INVEST_BUY", "Compra de acciones"
        INVEST_SELL = "INVEST_SELL", "Venta de acciones"
        FIXED_TERM_OPEN = "FIXED_TERM_OPEN", "Apertura de plazo fijo"
        FIXED_TERM_SETTLE = "FIXED_TERM_SETTLE", "Liquidación de plazo fijo"
        INTEREST = "INTEREST", "Interés"
        FEE = "FEE", "Comisión / penalidad"

    # Tipos que RESTAN del saldo (débitos). Todo lo demás suma (créditos).
    # Fuente de verdad única usada por `BankAccount.balance`.
    DEBIT_KINDS = frozenset(
        {
            Kind.WITHDRAWAL,
            Kind.TRANSFER_OUT,
            Kind.INVEST_BUY,
            Kind.FIXED_TERM_OPEN,
            Kind.FEE,
        }
    )

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="transactions",
        verbose_name="cuenta",
    )
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    amount = models.DecimalField("monto", max_digits=18, decimal_places=2)
    description = models.CharField("descripción", max_length=200, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "movimiento"
        verbose_name_plural = "movimientos"
        ordering = ["-created_at"]
        constraints = [
            # El monto siempre se guarda en positivo (el signo lo da el `kind`).
            # Refuerza en la base la validación que hoy hace `ledger.record`.
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="tx_monto_positivo",
            ),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} de {self.amount} en {self.account}"

    @property
    def is_debit(self):
        """True si el movimiento resta del saldo."""
        return self.kind in self.DEBIT_KINDS

    @property
    def signed_amount(self):
        """Monto con signo según sume o reste (útil para mostrarlo)."""
        return -self.amount if self.is_debit else self.amount


class FixedTermDeposit(models.Model):
    """
    Plazo fijo: se bloquea un capital por un tiempo y al vencer se devuelve
    con un interés. El capital NO vive en un campo de saldo aparte: al abrir
    sale de la cuenta como débito `FIXED_TERM_OPEN`, y al liquidar vuelve como
    crédito. El estado del bloqueo lo llevan `status` + `matures_at`.
    """

    class Status(models.TextChoices):
        OPEN = "OPEN", "Vigente"
        SETTLED = "SETTLED", "Liquidado"

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="fixed_terms",
        verbose_name="cuenta",
    )
    principal = models.DecimalField("capital", max_digits=18, decimal_places=2)
    rate = models.DecimalField("tasa", max_digits=5, decimal_places=4)
    penalty_rate = models.DecimalField(
        "tasa de penalidad", max_digits=5, decimal_places=4, default=Decimal("0")
    )
    opened_at = models.DateTimeField("apertura", auto_now_add=True)
    matures_at = models.DateTimeField("vencimiento")
    settled_at = models.DateTimeField("liquidación", null=True, blank=True)
    status = models.CharField(
        "estado", max_length=10, choices=Status.choices, default=Status.OPEN
    )

    class Meta:
        verbose_name = "plazo fijo"
        verbose_name_plural = "plazos fijos"
        ordering = ["-opened_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(principal__gt=0),
                name="pf_principal_positivo",
            ),
        ]

    def __str__(self):
        return f"Plazo fijo de {self.principal} ({self.get_status_display()})"

    @property
    def is_mature(self):
        return timezone.now() >= self.matures_at

    @property
    def projected_interest(self):
        """Interés que se cobra si se espera al vencimiento."""
        return (self.principal * self.rate).quantize(Decimal("0.01"))

    @property
    def projected_total(self):
        return self.principal + self.projected_interest

    @property
    def penalty_amount(self):
        """Penalidad si se retira antes de tiempo."""
        return (self.principal * self.penalty_rate).quantize(Decimal("0.01"))


class Stock(models.Model):
    """
    Acción de una compañía (ficticia) del mercado. Es GLOBAL: el precio es el
    mismo para todos. El precio se mueve "al leerlo" (ver `services/market.py`),
    sin proceso de fondo: `price_anchor` es el reloj desde el que se generan
    los ticks pendientes, análogo al `last_collection` del clicker.
    """

    ticker = models.CharField("símbolo", max_length=10, unique=True)
    name = models.CharField("nombre", max_length=120)
    current_price = models.DecimalField(
        "precio actual", max_digits=18, decimal_places=2
    )
    volatility = models.DecimalField(
        "volatilidad", max_digits=5, decimal_places=4, default=Decimal("0.05")
    )
    drift = models.DecimalField(
        "tendencia", max_digits=6, decimal_places=5, default=Decimal("0")
    )
    price_anchor = models.DateTimeField("reloj de precios", default=timezone.now)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "acción"
        verbose_name_plural = "acciones"
        ordering = ["ticker"]

    def __str__(self):
        return f"{self.ticker} ({self.name})"


class StockPrice(models.Model):
    """Un punto de la serie histórica de precios de una acción (para el gráfico)."""

    stock = models.ForeignKey(
        Stock,
        on_delete=models.CASCADE,
        related_name="prices",
        verbose_name="acción",
    )
    price = models.DecimalField("precio", max_digits=18, decimal_places=2)
    at = models.DateTimeField("momento", db_index=True)

    class Meta:
        verbose_name = "precio histórico"
        verbose_name_plural = "precios históricos"
        ordering = ["at"]
        indexes = [models.Index(fields=["stock", "at"])]

    def __str__(self):
        return f"{self.stock.ticker} @ {self.price}"


class Holding(models.Model):
    """Tenencia de acciones de una empresa (cartera / portfolio)."""

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="holdings",
        verbose_name="empresa",
    )
    stock = models.ForeignKey(
        Stock,
        on_delete=models.CASCADE,
        related_name="holdings",
        verbose_name="acción",
    )
    quantity = models.IntegerField("cantidad", default=0)
    avg_cost = models.DecimalField(
        "costo promedio", max_digits=18, decimal_places=2, default=Decimal("0")
    )

    class Meta:
        verbose_name = "tenencia"
        verbose_name_plural = "tenencias"
        ordering = ["stock__ticker"]
        constraints = [
            # Una tenencia por (empresa, acción): reemplaza al viejo
            # unique_together, ahora explícito en Meta.constraints.
            models.UniqueConstraint(
                fields=["company", "stock"],
                name="uniq_holding_company_stock",
            ),
            # La cantidad de acciones nunca puede ser negativa.
            models.CheckConstraint(
                condition=Q(quantity__gte=0),
                name="holding_quantity_no_negativa",
            ),
        ]

    def __str__(self):
        return f"{self.quantity} de {self.stock.ticker} ({self.company.name})"

    @property
    def market_value(self):
        return (self.quantity * self.stock.current_price).quantize(Decimal("0.01"))

    @property
    def cost_basis(self):
        return (self.quantity * self.avg_cost).quantize(Decimal("0.01"))

    @property
    def unrealized_pnl(self):
        """Ganancia/pérdida no realizada (a precio de mercado actual)."""
        return self.market_value - self.cost_basis
