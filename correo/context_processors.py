"""Contexto compartido del panel privado."""

from . import quota


def panel(request):
    if request is None or not request.path.startswith("/panel/"):
        return {}
    user = getattr(request, "user", None)
    authenticated = bool(user and user.is_authenticated)
    data = {
        "panel_authenticated": authenticated,
        "panel_is_superuser": bool(authenticated and user.is_superuser),
    }
    if authenticated and user.is_superuser:
        try:
            data["panel_quota"] = quota.resumen()
        except Exception:  # noqa: BLE001 - el panel no debe caerse por la cuota
            data["panel_quota"] = quota.resumen_local()
        try:
            from .models import BorradorCorreo

            data["panel_borradores_count"] = BorradorCorreo.objects.count()
        except Exception:  # noqa: BLE001
            data["panel_borradores_count"] = 0
    return data
