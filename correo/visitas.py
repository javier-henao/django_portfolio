"""Consultas del panel para las visitas públicas (solo lectura, privadas)."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Count
from django.utils import timezone

from portfolio.models import VisitaPublica

PERIODOS = {
    "7": ("Últimos 7 días", 7),
    "30": ("Últimos 30 días", 30),
    "90": ("Últimos 90 días", 90),
    "todo": ("Todo", None),
}
POR_PAGINA = 50


def _inicio_dia(fecha=None):
    fecha = fecha or timezone.localdate()
    return timezone.make_aware(
        datetime.combine(fecha, time.min), timezone.get_current_timezone()
    )


def resumen_hoy(ahora=None) -> dict:
    """Contadores para la tarjeta de Hoy y la cabecera de /panel/visitas/."""
    ahora = ahora or timezone.now()
    hoy_local = timezone.localdate(ahora)
    inicio_hoy = _inicio_dia(hoy_local)
    fin_hoy = inicio_hoy + timedelta(days=1)
    qs = VisitaPublica.objects.all()
    hoy_qs = qs.filter(visitado_en__gte=inicio_hoy, visitado_en__lt=fin_hoy)
    return {
        "hoy": hoy_qs.count(),
        "unicos_hoy": hoy_qs.exclude(visitante_hash="")
        .values("visitante_hash")
        .distinct()
        .count(),
        "ultimos_7": qs.filter(
            visitado_en__gte=inicio_hoy - timedelta(days=6)
        ).count(),
        "ultimos_30": qs.filter(
            visitado_en__gte=inicio_hoy - timedelta(days=29)
        ).count(),
        "total": qs.count(),
        "ultima": qs.order_by("-visitado_en", "-id").first(),
    }


def _etiqueta_pais(item) -> str:
    return item["pais_nombre"] or item["pais_codigo"] or "No disponible"


def _etiqueta_ciudad(item) -> str:
    ciudad = item["ciudad"]
    pais = item["pais_nombre"] or item["pais_codigo"]
    if ciudad and pais:
        return f"{ciudad}, {pais}"
    if ciudad:
        return ciudad
    return f"Sin ciudad · {pais}" if pais else "No disponible"


def contexto_panel(periodo: str = "7", pagina: int = 1) -> dict:
    """Contexto completo de la página privada de visitas."""
    if periodo not in PERIODOS:
        periodo = "7"
    etiqueta_periodo, dias = PERIODOS[periodo]
    resumen = resumen_hoy()
    inicio_hoy = _inicio_dia()
    qs = VisitaPublica.objects.all()
    if dias is not None:
        qs = qs.filter(
            visitado_en__gte=inicio_hoy - timedelta(days=dias - 1),
            visitado_en__lt=inicio_hoy + timedelta(days=1),
        )
    total_periodo = qs.count()
    por_pais = [
        {
            "nombre": _etiqueta_pais(item),
            "codigo": item["pais_codigo"],
            "total": item["total"],
        }
        for item in (
            qs.values("pais_codigo", "pais_nombre")
            .annotate(total=Count("id"))
            .order_by("-total", "pais_nombre", "pais_codigo")[:8]
        )
    ]
    por_ciudad = [
        {"nombre": _etiqueta_ciudad(item), "total": item["total"]}
        for item in (
            qs.values("ciudad", "region", "pais_nombre", "pais_codigo")
            .annotate(total=Count("id"))
            .order_by("-total", "ciudad", "pais_nombre")[:8]
        )
    ]
    paginator = Paginator(qs.order_by("-visitado_en", "-id"), POR_PAGINA)
    page_obj = paginator.get_page(pagina)
    periodos = [
        {"clave": clave, "nombre": nombre, "activo": clave == periodo}
        for clave, (nombre, _dias) in PERIODOS.items()
    ]
    return {
        "periodo": periodo,
        "periodo_nombre": etiqueta_periodo,
        "periodos": periodos,
        "resumen": resumen,
        "total_periodo": total_periodo,
        "por_pais": por_pais,
        "por_ciudad": por_ciudad,
        "page_obj": page_obj,
        "visitas": page_obj.object_list,
        "retencion_dias": int(settings.VISITAS_RETENCION_DIAS),
    }
