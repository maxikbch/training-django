"""
Utilidades HTTP compartidas por los endpoints JSON de los apps.

Vive en el paquete del proyecto (no en un app puntual) porque el patrón de
"endpoint JSON que traduce errores de dominio a un 400" lo usan tanto el
clicker como el banco, y ninguno debería depender del otro por esto.
"""

from functools import wraps

from django.http import JsonResponse


def json_endpoint(view):
    """
    Traduce los errores de dominio de una vista JSON en una respuesta 400.

    Captura `ValueError` y `LookupError` (los que levantan los servicios cuando
    el jugador no puede hacer la operación: saldo insuficiente, destino
    inexistente, etc.) y devuelve `{"success": False, "message": <detalle>}`
    con estado 400. La vista sigue devolviendo su `JsonResponse` de éxito
    explícito; el decorador solo se encarga del camino de error, así deja de
    repetirse el `try/except` en cada vista.
    """

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except (ValueError, LookupError) as error:
            return JsonResponse(
                {"success": False, "message": str(error)},
                status=400,
            )

    return wrapper
