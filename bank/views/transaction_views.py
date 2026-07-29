"""
Endpoints JSON de movimientos internos del banco.

El puente con el clicker (depósito/retiro de monedas del juego) ya no vive acá:
se movió al app `clicker` (`clicker/views/bank_bridge_views.py`) para que la
dependencia vaya `clicker -> bank` y no al revés. Acá queda solo lo que es
propio del banco, como la transferencia entre cuentas.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..services.provisioning import get_or_create_coin_account
from ..services.transfers import resolve_account, transfer
from .helpers import require_login


@require_POST
def transfer_view(request):
    """Transfiere monedas de la cuenta del usuario a otra empresa/cuenta."""
    denied = require_login(request)
    if denied:
        return denied

    source = get_or_create_coin_account(request.user)

    raw_amount = request.POST.get("amount")
    try:
        amount = int(raw_amount)
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "message": "Monto inválido."}, status=400
        )

    try:
        dest = resolve_account(request.POST.get("destino"))
        transfer(source, dest, amount)
    except (ValueError, LookupError) as error:
        return JsonResponse({"success": False, "message": str(error)}, status=400)

    return JsonResponse(
        {
            "success": True,
            "message": f"Transferiste {amount} monedas a {dest.company.name}.",
            "bank_balance": int(source.balance),
        }
    )
