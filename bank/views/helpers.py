"""Utilidades compartidas por las vistas JSON del banco."""

from django.http import JsonResponse


def require_login(request):
    """Devuelve un JsonResponse 403 si no hay sesión, o None si está logueado."""
    if not request.user.is_authenticated:
        return JsonResponse(
            {"success": False, "message": "Iniciá sesión para operar con el banco."},
            status=403,
        )
    return None
