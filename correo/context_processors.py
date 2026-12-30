"""Contexto compartido del panel privado."""

from . import contadores, quota


def panel(request):
    if request is None:
        return {}
    user = getattr(request, "user", None)
    authenticated = bool(user and user.is_authenticated)
    is_superuser = bool(authenticated and user.is_superuser)
    if not request.path.startswith("/panel/"):
        # Burbuja de no leídos de la cabecera pública (contador cacheado en BD
        # y compartido entre workers; se invalida con webhooks y al leer).
        try:
            return {"panel_unread": contadores.contar_no_leidos()}
        except Exception:  # noqa: BLE001
            return {"panel_unread": 0}
    from django.conf import settings

    idle_seconds = int(settings.SESSION_COOKIE_AGE)
    warn_seconds = max(
        1,
        min(int(getattr(settings, "SESSION_WARN_SECONDS", 60)), max(1, idle_seconds // 2)),
    )
    data = {
        "panel_authenticated": authenticated,
        "panel_is_superuser": is_superuser,
        "panel_idle_seconds": idle_seconds,
        "panel_idle_warn_seconds": warn_seconds,
    }
    if is_superuser:
        try:
            data["panel_quota"] = quota.resumen()
        except Exception:  # noqa: BLE001 - el panel no debe caerse por la cuota
            data["panel_quota"] = quota.resumen_local()
        try:
            from .models import BorradorCorreo

            data["panel_borradores_count"] = BorradorCorreo.objects.filter(
                oculto=False
            ).count()
        except Exception:  # noqa: BLE001
            data["panel_borradores_count"] = 0
    return data
