"""
Vistas HTML del banco (pintado de páginas).

- `dashboard`: resumen de la empresa del usuario (saldo, nivel, cuentas,
  últimos movimientos, ranking).
- `statement`: extracto completo, paginado y con filtros.

Ambas requieren estar logueado (la empresa es el usuario).
"""

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render

from ..models import BankTransaction, FixedTermDeposit
from ..services.fixed_term import PLANS
from ..services.gamification import leaderboard
from ..services.provisioning import get_or_create_coin_account, get_or_create_company


@login_required
def dashboard(request):
    company = get_or_create_company(request.user)
    coin_account = get_or_create_coin_account(request.user)

    # `with_balance()` anota el saldo de cada cuenta en la misma query; sin esto
    # el template dispara un aggregate por fila al leer `account.balance` (N+1).
    accounts = list(company.accounts.with_balance())
    recent = (
        BankTransaction.objects.filter(account__company=company)
        .select_related("account")
        .order_by("-created_at")[:10]
    )

    fixed_terms = FixedTermDeposit.objects.filter(
        account__company=company, status=FixedTermDeposit.Status.OPEN
    ).order_by("matures_at")

    # Planes de plazo fijo para el <select> del formulario (clave + etiqueta).
    fixed_term_plans = [(key, value[0]) for key, value in PLANS.items()]

    context = {
        "company": company,
        "coin_balance": int(coin_account.balance),
        "tier": company.tier,
        "accounts": accounts,
        "recent_transactions": recent,
        "fixed_terms": fixed_terms,
        "fixed_term_plans": fixed_term_plans,
        "leaderboard": leaderboard(),
    }
    return render(request, "bank/dashboard.html", context)


@login_required
def statement(request):
    """Extracto paginado con filtros opcionales por tipo y rango de fechas."""
    company = get_or_create_company(request.user)

    transactions = (
        BankTransaction.objects.filter(account__company=company)
        .select_related("account")
        .order_by("-created_at")
    )

    kind = request.GET.get("kind") or ""
    date_from = request.GET.get("desde") or ""
    date_to = request.GET.get("hasta") or ""

    if kind:
        transactions = transactions.filter(kind=kind)
    if date_from:
        transactions = transactions.filter(created_at__date__gte=date_from)
    if date_to:
        transactions = transactions.filter(created_at__date__lte=date_to)

    paginator = Paginator(transactions, 20)
    page = paginator.get_page(request.GET.get("page"))

    context = {
        "company": company,
        "page": page,
        "kinds": BankTransaction.Kind.choices,
        "selected_kind": kind,
        "date_from": date_from,
        "date_to": date_to,
    }
    return render(request, "bank/statement.html", context)
