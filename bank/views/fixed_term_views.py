"""Endpoints JSON para abrir y liquidar plazos fijos."""

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from ..models import FixedTermDeposit
from ..services.fixed_term import open_fixed_term, settle_fixed_term
from ..services.provisioning import get_or_create_coin_account
from .helpers import require_login


@require_POST
def open_deposit(request):
    """Abre un plazo fijo con el capital y plan indicados."""
    denied = require_login(request)
    if denied:
        return denied

    try:
        amount = int(request.POST.get("amount"))
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "message": "Monto inválido."}, status=400
        )

    try:
        open_fixed_term(request.user, amount, request.POST.get("plan"))
    except ValueError as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    account = get_or_create_coin_account(request.user)
    return JsonResponse(
        {
            "success": True,
            "message": "Plazo fijo abierto.",
            "bank_balance": int(account.balance),
        }
    )


@require_POST
def settle_deposit(request, pk):
    """Liquida un plazo fijo del usuario (valida que sea el dueño)."""
    denied = require_login(request)
    if denied:
        return denied

    deposit = get_object_or_404(
        FixedTermDeposit, pk=pk, account__company__user=request.user
    )

    try:
        net = settle_fixed_term(deposit)
    except ValueError as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    account = deposit.account
    if net >= 0:
        message = f"Plazo fijo liquidado. Ganaste {net} de interés."
    else:
        message = f"Plazo fijo liquidado con penalidad de {-net}."

    return JsonResponse(
        {
            "success": True,
            "message": message,
            "bank_balance": int(account.balance),
        }
    )
