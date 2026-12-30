"""Cuota diaria y mensual de Resend (enviados + recibidos)."""

from __future__ import annotations

import calendar
from datetime import UTC, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from . import resend_client
from .models import EventoCuota

UTC = UTC
CACHE_SECONDS = 300


def _iso_utc(dt) -> str:
    """Fecha-hora ISO UTC que Resend interpreta como instante exacto."""
    return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _day_bounds(now=None):
    now = now or timezone.now()
    day_start = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)
    month_start = day_start.replace(day=1)
    if month_start.month == 12:
        month_end = month_start.replace(year=month_start.year + 1, month=1)
    else:
        month_end = month_start.replace(month=month_start.month + 1)
    return now, day_start, day_end, month_start, month_end


def _local_totals(start, end):
    rows = (
        EventoCuota.objects.filter(ocurrido__gte=start, ocurrido__lt=end)
        .values("tipo")
        .annotate(total=Sum("cantidad"))
    )
    sent = received = 0
    for row in rows:
        if row["tipo"] == EventoCuota.TIPO_ENVIADO:
            sent += row["total"] or 0
        elif row["tipo"] == EventoCuota.TIPO_RECIBIDO:
            received += row["total"] or 0
    return sent, received


def _next_reset_label(day_start):
    reset_utc = day_start + timedelta(days=1)
    local = timezone.localtime(reset_utc)
    hour = local.hour % 12 or 12
    suffix = "a. m." if local.hour < 12 else "p. m."
    label = f"{hour}:{local.minute:02d} {suffix}"
    return label, reset_utc.isoformat()


def _estado(daily_used, monthly_used, daily_limit, monthly_limit):
    ratios = []
    if daily_limit > 0:
        ratios.append(daily_used / daily_limit)
    if monthly_limit > 0:
        ratios.append(monthly_used / monthly_limit)
    ratio = max(ratios) if ratios else 0
    if ratio >= 1:
        return "agotado"
    if ratio >= 0.95:
        return "critico"
    if ratio >= 0.8:
        return "aviso"
    return "ok"


def _build(fuente, daily, monthly, now, day_start, *, nota="", error=""):
    daily_limit = settings.RESEND_DAILY_LIMIT
    monthly_limit = settings.RESEND_MONTHLY_LIMIT
    daily_sent, daily_recv = daily
    monthly_sent, monthly_recv = monthly
    daily_used = daily_sent + daily_recv
    monthly_used = monthly_sent + monthly_recv
    reset_label, reset_iso = _next_reset_label(day_start)

    days_in_month = calendar.monthrange(month_start_year(now), month_start_month(now))[1]
    elapsed_days = max(1, now.astimezone(UTC).day)
    remaining_days = max(0, days_in_month - now.astimezone(UTC).day)
    promedio = round(monthly_used / elapsed_days, 1)
    proyeccion = round(promedio * days_in_month)

    return {
        "fuente": fuente,
        "nota": nota,
        "error": error,
        "actualizado": timezone.localtime(now).isoformat(),
        "estado": _estado(daily_used, monthly_used, daily_limit, monthly_limit),
        "diaria": {
            "usado": daily_used,
            "limite": daily_limit,
            "restante": max(0, daily_limit - daily_used),
            "porcentaje": min(100, round(daily_used * 100 / daily_limit)) if daily_limit else 0,
            "enviados": daily_sent,
            "recibidos": daily_recv,
            "reinicio": reset_label,
            "reinicio_iso": reset_iso,
        },
        "mensual": {
            "usado": monthly_used,
            "limite": monthly_limit,
            "restante": max(0, monthly_limit - monthly_used),
            "porcentaje": min(100, round(monthly_used * 100 / monthly_limit)) if monthly_limit else 0,
            "enviados": monthly_sent,
            "recibidos": monthly_recv,
            "promedio": promedio,
            "proyeccion": proyeccion,
            "dias_restantes": remaining_days,
        },
    }


def month_start_year(now):
    return now.astimezone(UTC).year


def month_start_month(now):
    return now.astimezone(UTC).month


def resumen_local(now=None):
    now, day_start, day_end, month_start, month_end = _day_bounds(now)
    daily = _local_totals(day_start, day_end)
    monthly = _local_totals(month_start, month_end)
    return _build(
        "local",
        daily,
        monthly,
        now,
        day_start,
        nota="Contador local del panel (Resend no configurado o sin acceso a métricas).",
    )


def resumen(now=None, use_cache=True):
    if not resend_client.is_configured():
        return resumen_local(now)

    now, day_start, day_end, month_start, month_end = _day_bounds(now)
    cache_key = (
        f"correo:quota:{settings.RESEND_INBOX_ID}:"
        f"{day_start.date().isoformat()}:{month_start.date().isoformat()}"
    )
    if use_cache:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    api = resend_client.client()
    now_utc = now.astimezone(UTC)
    try:
        # Resend interpreta start_date=end_date (solo fecha) como un rango
        # vacío 00:00→00:00; con fecha-hora explícita el día y el mes incluyen
        # el momento actual.
        daily_payload = api.metrics(
            start_date=_iso_utc(day_start),
            end_date=_iso_utc(now_utc),
            timezone_name="UTC",
            metrics=("sent", "received"),
        )
        monthly_payload = api.metrics(
            start_date=_iso_utc(month_start),
            end_date=_iso_utc(now_utc),
            timezone_name="UTC",
            metrics=("sent", "received"),
        )
        daily_totals = daily_payload.get("totals") or {}
        monthly_totals = monthly_payload.get("totals") or {}
        daily = (
            int(daily_totals.get("sent") or 0),
            int(daily_totals.get("received") or 0),
        )
        monthly = (
            int(monthly_totals.get("sent") or 0),
            int(monthly_totals.get("received") or 0),
        )
    except Exception as exc:  # noqa: BLE001
        local = resumen_local(now)
        local["error"] = str(exc)[:200]
        local["nota"] = (
            "No se pudieron leer las métricas de Resend; se muestra el contador local."
        )
        return local

    data = _build(
        "resend",
        daily,
        monthly,
        now,
        day_start,
        nota="Métricas de Resend (caché de 5 minutos; Resend actualiza cada 15 minutos).",
    )
    # Guardar siempre, también cuando se fuerza la actualización: así la
    # siguiente carga de página no vuelve a un valor viejo de la caché.
    cache.set(cache_key, data, CACHE_SECONDS)
    return data


def registrar_evento(tipo, origen="", cantidad=1, externo_id="", ocurrido=None):
    """Suma un evento al contador local; idempotente si externo_id está presente."""
    cantidad = max(1, int(cantidad or 1))
    if externo_id:
        clave = externo_id[:160]
        try:
            with transaction.atomic():
                evento, _ = EventoCuota.objects.get_or_create(
                    externo_id=clave,
                    tipo=tipo,
                    defaults={
                        "origen": origen,
                        "cantidad": cantidad,
                        "ocurrido": ocurrido or timezone.now(),
                    },
                )
            return evento
        except IntegrityError:
            return EventoCuota.objects.get(externo_id=clave, tipo=tipo)
    return EventoCuota.objects.create(
        tipo=tipo,
        origen=origen,
        cantidad=cantidad,
        ocurrido=ocurrido or timezone.now(),
    )
