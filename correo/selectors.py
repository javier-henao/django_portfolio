"""Consultas de lectura reutilizables del panel (sin efectos secundarios)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from email.utils import parseaddr

from django.db.models import F, Q
from django.utils import timezone

from . import analysis, mime, sanitize, tracking
from .models import (
    AdjuntoEntrante,
    BorradorCorreo,
    Contacto,
    EnvioCorreo,
    EventoCalendario,
    EventoCorreo,
    MensajeEntrante,
    Tarea,
)
from .services.validacion import fmt_dt, formatear_fecha_hora, normalizar_email


def contexto_hoy() -> dict:
    """Tareas pendientes y próximos eventos para la portada del panel."""
    tareas_pendientes = list(
        Tarea.objects.filter(completada=False)
        .select_related("contacto")
        .order_by(F("vence").asc(nulls_last=True), "-creado")[:8]
    )
    eventos = list(
        EventoCalendario.objects.filter(
            inicio__gte=timezone.now() - timedelta(hours=12)
        )
        .select_related("contacto")
        .order_by("inicio")[:5]
    )
    for evento in eventos:
        evento.inicio_local = formatear_fecha_hora(evento.inicio)
    return {"tareas_pendientes": tareas_pendientes, "eventos": eventos}


def borradores_para_lista(q: str = "") -> list[BorradorCorreo]:
    qs = BorradorCorreo.objects.filter(oculto=False).prefetch_related("adjuntos")
    if q:
        qs = qs.filter(
            Q(asunto__icontains=q) | Q(to_texto__icontains=q) | Q(html__icontains=q)
        )
    borradores = list(qs)
    for borrador in borradores:
        borrador.actualizado_texto = fmt_dt(borrador.actualizado)
    return borradores


def contar_borradores_ocultos() -> int:
    return BorradorCorreo.objects.filter(oculto=True).count()


def preparar_correos(thread_id, raw_emails) -> list[dict]:
    """Cruza los correos de Resend con copias locales, envíos y eventos.

    Usa consultas con ``prefetch_related`` para evitar N+1 al pintar el hilo.
    """
    message_ids = [e.get("message_id") for e in raw_emails if e.get("message_id")]
    email_ids = [e.get("id") for e in raw_emails if e.get("id")]
    locales = {}
    if message_ids:
        for msg in (
            MensajeEntrante.objects.filter(message_id__in=message_ids)
            .prefetch_related("adjuntos")
            .order_by("creado")
        ):
            locales[msg.message_id] = msg

    envios_por_id = {}
    envios_por_msg = {}
    for envio in EnvioCorreo.objects.filter(resend_email_id__in=email_ids):
        envios_por_id[envio.resend_email_id] = envio
        if envio.message_id:
            envios_por_msg[envio.message_id] = envio
    if message_ids:
        for envio in EnvioCorreo.objects.filter(message_id__in=message_ids):
            envios_por_msg[envio.message_id] = envio

    condiciones = Q(thread_id=thread_id)
    if email_ids:
        condiciones |= Q(resend_email_id__in=email_ids)
    if message_ids:
        condiciones |= Q(message_id__in=message_ids)
    eventos_hilo = list(EventoCorreo.objects.filter(condiciones))

    prepared = []
    for email in raw_emails:
        html_body = sanitize.incoming_body_to_html(
            email.get("html") or "", email.get("text") or ""
        )
        bloqueadas = html_body.count("data-remote-src=")
        if email.get("html") and not html_body.strip():
            html_body = sanitize.incoming_body_to_html("", email.get("text") or "")
        local = locales.get(email.get("message_id") or "")
        locales_map = {}
        if local:
            for adj in local.adjuntos.all():
                locales_map.setdefault(adj.nombre, adj)
        adjuntos = []
        for att in email.get("attachments") or []:
            nombre = att.get("filename") or "adjunto"
            adj_local = locales_map.get(nombre) or locales_map.get(
                mime.safe_filename(nombre)
            )
            adjuntos.append(
                {
                    "id": att.get("id"),
                    "filename": nombre,
                    "size": analysis.tamano_legible(att.get("size") or 0),
                    "local": adj_local,
                }
            )
        from_raw = email.get("from") or ""
        from_name, from_email = parseaddr(from_raw)
        es_outbound = (email.get("direction") or "") == "outbound"
        envio = envios_por_id.get(email.get("id") or "") or envios_por_msg.get(
            email.get("message_id") or ""
        )
        eventos_email = []
        vistos_pk = set()
        for ev in eventos_hilo:
            coincide = False
            if envio and ev.envio_id == envio.pk:
                coincide = True
            elif ev.resend_email_id and ev.resend_email_id == email.get("id"):
                coincide = True
            elif (
                ev.message_id
                and ev.message_id == email.get("message_id")
                and ev.direccion == ("enviado" if es_outbound else "recibido")
            ):
                coincide = True
            if coincide and ev.pk not in vistos_pk:
                vistos_pk.add(ev.pk)
                eventos_email.append(ev)
        linea_tiempo = tracking.construir_linea_tiempo(
            email, raw_emails, eventos_email, envio
        )
        prepared.append(
            {
                "id": email.get("id"),
                "direction": email.get("direction") or "",
                "is_outbound": es_outbound,
                "envio": envio,
                "timeline": linea_tiempo,
                "estado_envio": envio.estado if envio else "",
                "from_raw": from_raw,
                "from_name": from_name or from_email or from_raw,
                "from_email": from_email,
                "to": email.get("to") or [],
                "cc": email.get("cc") or [],
                "reply_to": email.get("reply_to") or [],
                "subject": email.get("subject") or "",
                "html": html_body,
                "text": email.get("text") or "",
                "attachments": adjuntos,
                "imagenes_bloqueadas": bloqueadas,
                "received_at": fmt_dt(email.get("received_at")),
                "read": email.get("read", True),
                "local": local,
            }
        )
    return prepared


def contacto_por_email(email: str):
    correo = normalizar_email(email)
    if not correo:
        return None
    return Contacto.objects.filter(email=correo).first()


def contactos_busqueda(q: str = "") -> list[Contacto]:
    qs = Contacto.objects.all()
    if q:
        qs = qs.filter(
            Q(nombre__icontains=q)
            | Q(email__icontains=q)
            | Q(organizacion__icontains=q)
            | Q(etiquetas__icontains=q)
        )
    return list(qs)


def tareas_de_contacto(contacto):
    return list(contacto.tareas.all()) if contacto else []


def eventos_de_contacto(contacto):
    return list(contacto.eventos.all()) if contacto else []


def adjuntos_recientes(limit: int = 12) -> list[AdjuntoEntrante]:
    return list(
        AdjuntoEntrante.objects.select_related("mensaje").order_by("-creado")[:limit]
    )


def contexto_tareas(filtro: str = "pendientes", hoy_local=None) -> dict:
    """Listado filtrado de tareas y contadores para la barra de filtros."""
    hoy_local = hoy_local or timezone.localdate()
    base = Tarea.objects.select_related("contacto")
    filtros = {
        "pendientes": base.filter(completada=False),
        "hoy": base.filter(completada=False, vence=hoy_local),
        "proximas": base.filter(completada=False, vence__gt=hoy_local),
        "vencidas": base.filter(completada=False, vence__lt=hoy_local),
        "completadas": base.filter(completada=True),
        "todas": base.all(),
    }
    if filtro not in filtros:
        filtro = "pendientes"
    tareas = list(filtros[filtro].order_by(F("vence").asc(nulls_last=True), "-creado"))
    counts = {
        "pendientes": base.filter(completada=False).count(),
        "hoy": base.filter(completada=False, vence=hoy_local).count(),
        "proximas": base.filter(completada=False, vence__gt=hoy_local).count(),
        "vencidas": base.filter(completada=False, vence__lt=hoy_local).count(),
        "completadas": base.filter(completada=True).count(),
        "todas": base.count(),
    }
    return {
        "tareas": tareas,
        "filtro": filtro,
        "counts": counts,
        "hoy_local": hoy_local,
        "filtros": [
            {"clave": "pendientes", "nombre": "Pendientes", "count": counts["pendientes"]},
            {"clave": "hoy", "nombre": "Hoy", "count": counts["hoy"]},
            {"clave": "proximas", "nombre": "Próximas", "count": counts["proximas"]},
            {"clave": "vencidas", "nombre": "Vencidas", "count": counts["vencidas"]},
            {"clave": "completadas", "nombre": "Completadas", "count": counts["completadas"]},
            {"clave": "todas", "nombre": "Todas", "count": counts["todas"]},
        ],
    }


def _siguiente_mes(anio, mes):
    if mes == 12:
        return anio + 1, 1
    return anio, mes + 1


def _mes_anterior(anio, mes):
    if mes == 1:
        return anio - 1, 12
    return anio, mes - 1


def contexto_calendario(anio: int, mes: int, hoy_local=None) -> dict:
    """Rejilla mensual de eventos y próximos eventos para la vista de calendario."""
    hoy_local = hoy_local or timezone.localdate()
    primer_dia = date(anio, mes, 1)
    inicio_grid = primer_dia - timedelta(days=primer_dia.weekday())
    fin_grid = inicio_grid + timedelta(days=42)

    tz = timezone.get_current_timezone()
    desde = timezone.make_aware(datetime.combine(inicio_grid, time.min), tz)
    hasta = timezone.make_aware(datetime.combine(fin_grid, time.min), tz)
    eventos_mes = list(
        EventoCalendario.objects.filter(inicio__gte=desde, inicio__lt=hasta)
        .select_related("contacto")
        .order_by("inicio")
    )
    por_dia = {}
    for ev in eventos_mes:
        ev.inicio_local = formatear_fecha_hora(ev.inicio)
        ev.fin_local = formatear_fecha_hora(ev.fin) if ev.fin else ""
        key = timezone.localtime(ev.inicio).date()
        por_dia.setdefault(key, []).append(ev)

    semanas = []
    for w in range(6):
        fila = []
        for d in range(7):
            dia = inicio_grid + timedelta(days=w * 7 + d)
            fila.append(
                {
                    "fecha": dia,
                    "en_mes": dia.month == mes,
                    "es_hoy": dia == hoy_local,
                    "eventos": por_dia.get(dia, []),
                }
            )
        semanas.append(fila)

    dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    nombres_mes = [
        "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ]
    prev_anio, prev_mes = _mes_anterior(anio, mes)
    next_anio, next_mes = _siguiente_mes(anio, mes)
    proximos = list(
        EventoCalendario.objects.filter(
            inicio__gte=timezone.now() - timedelta(hours=2)
        )
        .select_related("contacto")
        .order_by("inicio")[:10]
    )
    for ev in proximos:
        ev.inicio_local = formatear_fecha_hora(ev.inicio)
    return {
        "anio": anio,
        "mes": mes,
        "nombre_mes": nombres_mes[mes],
        "semanas": semanas,
        "dias_semana": dias_semana,
        "prev_anio": prev_anio,
        "prev_mes": prev_mes,
        "next_anio": next_anio,
        "next_mes": next_mes,
        "proximos": proximos,
        "hoy_local": hoy_local,
    }
