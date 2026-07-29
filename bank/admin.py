"""
Configuración del Django Admin para el banco.

Cubre lo que pide el training: crear, editar, buscar y filtrar registros.
Los inlines dejan administrar la jerarquía completa desde una sola pantalla
(las cuentas dentro de la empresa, los movimientos dentro de la cuenta).
"""

from django.contrib import admin

from .models import (
    BankAccount,
    BankTransaction,
    Company,
    FixedTermDeposit,
    Holding,
    Stock,
    StockPrice,
)


class BankAccountInline(admin.TabularInline):
    """Cuentas editables desde la ficha de la empresa."""

    model = BankAccount
    extra = 0
    fields = ("alias", "number", "currency", "balance", "is_active")
    readonly_fields = ("balance",)


class BankTransactionInline(admin.TabularInline):
    """Movimientos visibles desde la ficha de la cuenta."""

    model = BankTransaction
    extra = 0
    fields = ("kind", "amount", "description", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "tax_id", "total_balance", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    search_fields = ("name", "tax_id", "user__username")
    readonly_fields = ("created_at", "total_balance")
    inlines = [BankAccountInline]

    @admin.display(description="saldo total")
    def total_balance(self, company):
        return company.total_balance


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("alias", "number", "company", "currency", "balance", "is_active", "opened_at")
    list_filter = ("currency", "is_active", "opened_at")
    search_fields = ("alias", "number", "company__name")
    readonly_fields = ("opened_at", "balance")
    autocomplete_fields = ("company",)
    inlines = [BankTransactionInline]

    @admin.display(description="saldo")
    def balance(self, account):
        return account.balance


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ("account", "kind", "amount", "created_at", "description")
    list_filter = ("kind", "created_at", "account__currency")
    search_fields = ("account__alias", "account__number", "description")
    date_hierarchy = "created_at"
    readonly_fields = ("created_at",)
    autocomplete_fields = ("account",)


@admin.register(FixedTermDeposit)
class FixedTermDepositAdmin(admin.ModelAdmin):
    list_display = (
        "account",
        "principal",
        "rate",
        "status",
        "opened_at",
        "matures_at",
    )
    list_filter = ("status", "opened_at")
    search_fields = ("account__alias", "account__number", "account__company__name")
    date_hierarchy = "opened_at"
    readonly_fields = ("opened_at", "settled_at")
    autocomplete_fields = ("account",)


class StockPriceInline(admin.TabularInline):
    """Últimos precios de la acción (solo lectura)."""

    model = StockPrice
    extra = 0
    fields = ("price", "at")
    readonly_fields = ("price", "at")
    ordering = ("-at",)

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = (
        "ticker",
        "name",
        "current_price",
        "volatility",
        "drift",
        "price_anchor",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("ticker", "name")
    inlines = [StockPriceInline]


@admin.register(Holding)
class HoldingAdmin(admin.ModelAdmin):
    list_display = ("company", "stock", "quantity", "avg_cost", "market_value")
    search_fields = ("company__name", "stock__ticker")
    autocomplete_fields = ("company", "stock")

    @admin.display(description="valor de mercado")
    def market_value(self, holding):
        return holding.market_value
