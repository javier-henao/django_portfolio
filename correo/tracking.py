"""Seguimiento de envíos, recibos de entrega/lectura y líneas de tiempo."""

from __future__ import annotations

from datetime import UTC, datetime

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .models import EnvioCorreo, EventoCorreo

MAPEO_EVENTOS_RESEND = {
    "email.sent": "enviado",
    "email.delivered": "entregado",
    "email.delivery_delayed": "retrasado",
    "email.bounced": "rebotado",
    "email.failed": "fallido",
    "email.suppressed": "suprimido",
    "email.opened": "abierto",
    "email.clicked": "clic",
}

ETIQUETAS = dict(EventoCorreo.TIPOS)


def parse_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, UTC)
    return dt


def registrar_evento(
    *,
    tipo,
    direccion="enviado",
    ocurrido=None,
    detalle="",
    origen="",
    externo_id="",
    envio=None,
    thread_id="",
    resend_email_id="",
    message_id="",
):
    occurred = ocurrido or timezone.now()
    if envio is not None:
        thread_id = thread_id or envio.thread_id
        resend_email_id = resend_email_id or envio.resend_email_id
        message_id = message_id or envio.message_id
    defaults = {
        "envio": envio,
        "thread_id": (thread_id or "")[:80],
        "resend_email_id": (resend_email_id or "")[:120],
        "message_id": (message_id or "")[:255],
        "direccion": direccion,
        "ocurrido": occurred,
        "detalle": (detalle or "")[:300],
        "origen": (origen or "")[:30],
    }
    if externo_id:
        clave = externo_id[:180]
        try:
            # Savepoint para que una carrera de unicidad no invalide la
            # transacción externa (webhook) en PostgreSQL.
            with transaction.atomic():
                event, _ = EventoCorreo.objects.get_or_create(
                    externo_id=clave, tipo=tipo, defaults=defaults
                )
            return event
        except IntegrityError:
            return EventoCorreo.objects.get(externo_id=clave, tipo=tipo)
    return EventoCorreo.objects.create(tipo=tipo, **defaults)


def _sincronizar(original, bloqueado, campos):
    if original is None:
        return
    for campo in campos:
        setattr(original, campo, getattr(bloqueado, campo))


def _aplicar_estado(envio, tipo, occurred):
    """Aplica cambios de estado con bloqueo de fila para evitar carreras."""
    if envio is None:
        return
    with transaction.atomic():
        bloqueado = EnvioCorreo.objects.select_for_update().get(pk=envio.pk)
        changed = []
        if tipo == "entregado":
            if bloqueado.estado not in {
                EnvioCorreo.ESTADO_REBOTADO,
                EnvioCorreo.ESTADO_FALLIDO,
                EnvioCorreo.ESTADO_SUPRIMIDO,
            }:
                if bloqueado.estado != EnvioCorreo.ESTADO_ENTREGADO:
                    bloqueado.estado = EnvioCorreo.ESTADO_ENTREGADO
                    changed.append("estado")
            if not bloqueado.entregado_en:
                bloqueado.entregado_en = occurred
                changed.append("entregado_en")
        elif tipo == "retrasado":
            if bloqueado.estado in {
                EnvioCorreo.ESTADO_ENVIADO,
                EnvioCorreo.ESTADO_RETRASADO,
            }:
                if bloqueado.estado != EnvioCorreo.ESTADO_RETRASADO:
                    bloqueado.estado = EnvioCorreo.ESTADO_RETRASADO
                    changed.append("estado")
        elif tipo == "rebotado":
            if bloqueado.estado != EnvioCorreo.ESTADO_REBOTADO:
                bloqueado.estado = EnvioCorreo.ESTADO_REBOTADO
                changed.append("estado")
            if not bloqueado.rebotado_en:
                bloqueado.rebotado_en = occurred
                changed.append("rebotado_en")
        elif tipo == "fallido":
            if bloqueado.estado != EnvioCorreo.ESTADO_FALLIDO:
                bloqueado.estado = EnvioCorreo.ESTADO_FALLIDO
                changed.append("estado")
        elif tipo == "suprimido":
            if bloqueado.estado != EnvioCorreo.ESTADO_SUPRIMIDO:
                bloqueado.estado = EnvioCorreo.ESTADO_SUPRIMIDO
                changed.append("estado")
        if changed:
            bloqueado.save(update_fields=changed + ["actualizado"])
            _sincronizar(envio, bloqueado, changed + ["actualizado"])


def _aplicar_apertura(envio, occurred):
    if envio is None:
        return
    with transaction.atomic():
        bloqueado = EnvioCorreo.objects.select_for_update().get(pk=envio.pk)
        changed = []
        if not bloqueado.abierto_en:
            bloqueado.abierto_en = occurred
            changed.append("abierto_en")
        if not bloqueado.ultima_apertura_en or occurred > bloqueado.ultima_apertura_en:
            bloqueado.ultima_apertura_en = occurred
            changed.append("ultima_apertura_en")
        bloqueado.aperturas = (bloqueado.aperturas or 0) + 1
        changed.append("aperturas")
        bloqueado.save(update_fields=changed + ["actualizado"])
        _sincronizar(envio, bloqueado, changed + ["actualizado"])


def _estado_por_ultimo_evento(last_event):
    mapping = {
        "sent": EnvioCorreo.ESTADO_ENVIADO,
        "delivered": EnvioCorreo.ESTADO_ENTREGADO,
        "delivery_delayed": EnvioCorreo.ESTADO_RETRASADO,
        "bounced": EnvioCorreo.ESTADO_REBOTADO,
        "failed": EnvioCorreo.ESTADO_FALLIDO,
        "suppressed": EnvioCorreo.ESTADO_SUPRIMIDO,
    }
    return mapping.get((last_event or "").lower())


def registrar_envio_panel(
    client,
    email_id,
    *,
    thread_id="",
    origen="",
    lectura_solicitada=False,
    destinatarios=None,
    asunto="",
):
    """Guarda el envío y sus eventos iniciales a partir del ID de Resend."""
    if not email_id:
        return None
    ahora = timezone.now()
    details = {}
    try:
        details = client.get_email(email_id) or {}
    except Exception:  # noqa: BLE001
        details = {}

    message_id = (details.get("message_id") or "")[:255]
    to_value = details.get("to")
    if isinstance(to_value, (list, tuple)):
        destinos = ", ".join(str(x) for x in to_value if x)
    else:
        destinos = ", ".join(destinatarios or []) if isinstance(destinatarios, (list, tuple)) else (destinatarios or "")
    subject = (details.get("subject") or asunto or "")[:300]
    enviado_en = parse_dt(details.get("created_at")) or ahora

    with transaction.atomic():
        envio = (
            EnvioCorreo.objects.select_for_update()
            .filter(resend_email_id=email_id)
            .first()
        )
        created = False
        if envio is None:
            try:
                with transaction.atomic():
                    envio = EnvioCorreo.objects.create(
                        resend_email_id=email_id,
                        thread_id=(thread_id or "")[:80],
                        message_id=message_id,
                        destinatarios=destinos[:2000],
                        asunto=subject,
                        origen=(origen or "")[:20],
                        lectura_solicitada=bool(lectura_solicitada),
                        enviado_en=enviado_en,
                    )
                    created = True
            except IntegrityError:
                envio = EnvioCorreo.objects.select_for_update().get(
                    resend_email_id=email_id
                )
        if not created:
            changed = []
            if thread_id and not envio.thread_id:
                envio.thread_id = thread_id[:80]
                changed.append("thread_id")
            if message_id and not envio.message_id:
                envio.message_id = message_id
                changed.append("message_id")
            if destinos and not envio.destinatarios:
                envio.destinatarios = destinos[:2000]
                changed.append("destinatarios")
            if subject and not envio.asunto:
                envio.asunto = subject
                changed.append("asunto")
            if origen and not envio.origen:
                envio.origen = origen[:20]
                changed.append("origen")
            if lectura_solicitada and not envio.lectura_solicitada:
                envio.lectura_solicitada = True
                changed.append("lectura_solicitada")
            if changed:
                envio.save(update_fields=changed + ["actualizado"])

        registrar_evento(
            tipo="enviado",
            direccion="enviado",
            ocurrido=enviado_en,
            detalle="Aceptado por Resend",
            origen="panel",
            externo_id=f"estado:{email_id}:enviado",
            envio=envio,
        )
        if lectura_solicitada:
            registrar_evento(
                tipo="lectura_solicitada",
                direccion="enviado",
                ocurrido=enviado_en,
                detalle="Se pidió confirmación de lectura al destinatario",
                origen="panel",
                externo_id=f"estado:{email_id}:lectura_solicitada",
                envio=envio,
            )
        estado_inicial = _estado_por_ultimo_evento(details.get("last_event"))
        if estado_inicial and estado_inicial != EnvioCorreo.ESTADO_ENVIADO:
            tipo = {
                EnvioCorreo.ESTADO_ENTREGADO: "entregado",
                EnvioCorreo.ESTADO_RETRASADO: "retrasado",
                EnvioCorreo.ESTADO_REBOTADO: "rebotado",
                EnvioCorreo.ESTADO_FALLIDO: "fallido",
                EnvioCorreo.ESTADO_SUPRIMIDO: "suprimido",
            }[estado_inicial]
            registrar_evento(
                tipo=tipo,
                direccion="enviado",
                ocurrido=ahora,
                detalle="Estado informado por Resend",
                origen="resend",
                externo_id=f"estado:{email_id}:{tipo}",
                envio=envio,
            )
            _aplicar_estado(envio, tipo, ahora)
    return envio


def procesar_evento_resend(payload, event_id):
    """Procesa un webhook de Resend dentro de una transacción atómica."""
    with transaction.atomic():
        return _procesar_evento_resend(payload, event_id)


def _procesar_evento_resend(payload, event_id):
    """Procesa un webhook de Resend (entrega, apertura, recibido, etc.)."""
    tipo_evento = str(payload.get("type") or "")
    data = payload.get("data") or {}

    if tipo_evento == "inbox.email.received":
        email_obj = data.get("email") or {}
        email_id = data.get("email_id") or email_obj.get("id") or ""
        thread_id = data.get("thread_id") or (data.get("thread") or {}).get("id") or ""
        message_id = data.get("message_id") or email_obj.get("message_id") or ""
        occurred = (
            parse_dt(email_obj.get("received_at"))
            or parse_dt(data.get("created_at"))
            or parse_dt(payload.get("created_at"))
            or timezone.now()
        )
        remitente = data.get("from") or email_obj.get("from") or ""
        registrar_evento(
            tipo="recibido",
            direccion="recibido",
            ocurrido=occurred,
            detalle=f"De {remitente}" if remitente else "",
            origen="resend",
            externo_id=f"resend:{event_id}:recibido",
            thread_id=thread_id,
            resend_email_id=email_id,
            message_id=message_id,
        )
        return

    if tipo_evento == "inbox.email.sent":
        email_obj = data.get("email") or {}
        email_id = data.get("email_id") or email_obj.get("id") or ""
        if not email_id:
            return
        thread_id = data.get("thread_id") or (data.get("thread") or {}).get("id") or ""
        message_id = data.get("message_id") or email_obj.get("message_id") or ""
        occurred = (
            parse_dt(email_obj.get("received_at"))
            or parse_dt(data.get("created_at"))
            or timezone.now()
        )
        with transaction.atomic():
            envio = (
                EnvioCorreo.objects.select_for_update()
                .filter(resend_email_id=email_id)
                .first()
            )
            created = False
            if envio is None:
                try:
                    with transaction.atomic():
                        envio = EnvioCorreo.objects.create(
                            resend_email_id=email_id,
                            thread_id=thread_id[:80],
                            message_id=message_id[:255],
                            asunto=(email_obj.get("subject") or "")[:300],
                            destinatarios=", ".join(email_obj.get("to") or [])[:2000],
                            origen="resend",
                            enviado_en=occurred,
                        )
                        created = True
                except IntegrityError:
                    envio = EnvioCorreo.objects.select_for_update().get(
                        resend_email_id=email_id
                    )
            if not created:
                changed = []
                if thread_id and not envio.thread_id:
                    envio.thread_id = thread_id[:80]
                    changed.append("thread_id")
                if message_id and not envio.message_id:
                    envio.message_id = message_id[:255]
                    changed.append("message_id")
                if changed:
                    envio.save(update_fields=changed + ["actualizado"])
        registrar_evento(
            tipo="enviado",
            direccion="enviado",
            ocurrido=occurred,
            detalle="Aceptado por Resend",
            origen="resend",
            externo_id=f"estado:{email_id}:enviado",
            envio=envio,
        )
        return

    tipo = MAPEO_EVENTOS_RESEND.get(tipo_evento)
    if not tipo:
        return
    email_id = data.get("email_id") or data.get("id") or ""
    if not email_id:
        return
    occurred = (
        parse_dt(payload.get("created_at"))
        or parse_dt(data.get("created_at"))
        or timezone.now()
    )
    envio = EnvioCorreo.objects.filter(resend_email_id=email_id).first()

    if tipo == "abierto":
        _aplicar_apertura(envio, occurred)
        ya_existe = EventoCorreo.objects.filter(
            Q(envio=envio) if envio else Q(resend_email_id=email_id),
            tipo="abierto",
        ).exists()
        if not ya_existe:
            registrar_evento(
                tipo="abierto",
                direccion="enviado",
                ocurrido=occurred,
                detalle="Apertura estimada (píxel de Resend)",
                origen="resend",
                externo_id=f"estado:{email_id}:abierto",
                envio=envio,
                resend_email_id=email_id,
            )
        return

    if tipo == "clic":
        ya_existe = EventoCorreo.objects.filter(
            Q(envio=envio) if envio else Q(resend_email_id=email_id),
            tipo="clic",
        ).exists()
        if not ya_existe:
            link = str(data.get("link") or "")[:250]
            registrar_evento(
                tipo="clic",
                direccion="enviado",
                ocurrido=occurred,
                detalle=link,
                origen="resend",
                externo_id=f"estado:{email_id}:clic",
                envio=envio,
                resend_email_id=email_id,
            )
        return

    detalle = ""
    if tipo == "rebotado":
        detalle = str(data.get("reason") or data.get("bounce") or "Rebote informado por Resend")[:300]
    elif tipo == "fallido":
        detalle = str(data.get("reason") or "Fallo informado por Resend")[:300]
    elif tipo == "entregado":
        detalle = "Entrega confirmada por Resend"
    elif tipo == "retrasado":
        detalle = "Entrega retrasada temporalmente"
    _aplicar_estado(envio, tipo, occurred)
    registrar_evento(
        tipo=tipo,
        direccion="enviado",
        ocurrido=occurred,
        detalle=detalle,
        origen="resend",
        externo_id=f"estado:{email_id}:{tipo}",
        envio=envio,
        resend_email_id=email_id,
    )


def disposicion_legible(disposicion: str) -> str:
    raw = (disposicion or "").lower()
    partes = []
    if "manual-action" in raw:
        partes.append("Confirmación manual")
    elif "automatic-action" in raw:
        partes.append("Confirmación automática")
    if "displayed" in raw:
        partes.append("mensaje mostrado")
    elif "deleted" in raw:
        partes.append("eliminado sin mostrar")
    elif "denied" in raw or "failed" in raw:
        partes.append("rechazado")
    return " · ".join(partes)


def registrar_copia_local(mensaje, adjuntos_count):
    """Evento de copia local y, si es un MDN, confirmación de lectura."""
    registrar_evento(
        tipo="copia_local",
        direccion="recibido",
        ocurrido=mensaje.creado,
        detalle=f"{adjuntos_count} adjunto{'s' if adjuntos_count != 1 else ''}",
        origen="worker",
        externo_id=f"copia:{mensaje.pk}",
        message_id=mensaje.message_id,
    )
    if not mensaje.es_confirmacion_lectura:
        return
    original = (mensaje.original_message_id or "").strip()
    envio = None
    if original:
        candidatos = [original]
        if not original.startswith("<"):
            candidatos.append(f"<{original}>")
        envio = EnvioCorreo.objects.filter(message_id__in=candidatos).first()
    if not envio:
        return
    detalle = disposicion_legible(mensaje.disposicion) or "Recibo de lectura recibido"
    confirmado_en = mensaje.fecha or timezone.now()
    with transaction.atomic():
        bloqueado = EnvioCorreo.objects.select_for_update().get(pk=envio.pk)
        if not bloqueado.lectura_confirmada_en:
            bloqueado.lectura_confirmada_en = confirmado_en
            bloqueado.lectura_detalle = detalle[:200]
            bloqueado.save(
                update_fields=["lectura_confirmada_en", "lectura_detalle", "actualizado"]
            )
        registrar_evento(
            tipo="lectura_confirmada",
            direccion="enviado",
            ocurrido=confirmado_en,
            detalle=detalle,
            origen="mdn",
            externo_id=f"mdn:{mensaje.pk}",
            envio=bloqueado,
        )


def _paso(tipo, ocurrido, detalle="", estado="info", etiqueta=None):
    dt = parse_dt(ocurrido) if ocurrido else None
    if dt:
        local = timezone.localtime(dt)
        hora = local.strftime("%d/%m/%Y %H:%M")
        iso = local.isoformat()
    else:
        hora = "Pendiente"
        iso = ""
    return {
        "tipo": tipo,
        "etiqueta": etiqueta or ETIQUETAS.get(tipo, tipo),
        "detalle": detalle or "",
        "ocurrido": dt,
        "hora": hora,
        "iso": iso,
        "estado": estado,
        "pendiente": dt is None,
    }


def _estado_paso(tipo):
    if tipo in {"rebotado", "fallido", "suprimido"}:
        return "error"
    if tipo in {"entregado", "abierto", "clic", "lectura_confirmada", "respondido"}:
        return "ok"
    if tipo in {"retrasado", "lectura_solicitada", "copia_local", "leido_panel"}:
        return "info"
    return "info"


def construir_linea_tiempo(email, todos_los_correos, eventos, envio):
    """Devuelve la línea de tiempo ordenada de un mensaje del hilo."""
    es_outbound = (email.get("direction") or "") == "outbound"
    pasos = []
    if es_outbound:
        tipos = [
            "enviado",
            "entregado",
            "retrasado",
            "rebotado",
            "fallido",
            "suprimido",
            "abierto",
            "clic",
            "lectura_solicitada",
            "lectura_confirmada",
        ]
        vistos = set()
        for ev in sorted(
            [e for e in eventos if e.tipo in tipos], key=lambda e: (e.ocurrido, e.pk)
        ):
            if ev.tipo in {"enviado", "entregado", "retrasado", "rebotado", "fallido", "suprimido", "abierto", "clic", "lectura_confirmada"} and ev.tipo in vistos:
                continue
            detalle = ev.detalle
            if ev.tipo == "abierto" and envio is not None:
                if envio.aperturas > 1:
                    detalle = (detalle + f" · {envio.aperturas} aperturas").strip(" ·")
            pasos.append(_paso(ev.tipo, ev.ocurrido, detalle, _estado_paso(ev.tipo)))
            vistos.add(ev.tipo)
        if "enviado" not in vistos and email.get("received_at"):
            pasos.append(_paso("enviado", parse_dt(email["received_at"]), "Aceptado por Resend", "info"))
            vistos.add("enviado")
        if envio is not None:
            if envio.entregado_en and "entregado" not in vistos:
                pasos.append(_paso("entregado", envio.entregado_en, "Entrega confirmada por Resend", "ok"))
            if envio.abierto_en and "abierto" not in vistos:
                extra = f" · {envio.aperturas} aperturas" if envio.aperturas > 1 else ""
                pasos.append(_paso("abierto", envio.abierto_en, "Apertura estimada (píxel de Resend)" + extra, "ok"))
            if envio.lectura_confirmada_en and "lectura_confirmada" not in vistos:
                pasos.append(_paso("lectura_confirmada", envio.lectura_confirmada_en, envio.lectura_detalle or "", "ok"))
        con_fecha = sorted([p for p in pasos if not p["pendiente"]], key=lambda p: p["ocurrido"])
        pendientes = []
        estado_final = envio.estado if envio else ""
        if envio is not None and estado_final not in {
            EnvioCorreo.ESTADO_ENTREGADO,
            EnvioCorreo.ESTADO_REBOTADO,
            EnvioCorreo.ESTADO_FALLIDO,
            EnvioCorreo.ESTADO_SUPRIMIDO,
        } and "entregado" not in vistos:
            pendientes.append(
                _paso("entrega_pendiente", None, "Esperando confirmación de entrega", "pendiente", etiqueta="Esperando entrega")
            )
        solicitada = bool(envio.lectura_solicitada) if envio else any(
            e.tipo == "lectura_solicitada" for e in eventos
        )
        confirmada = bool(envio.lectura_confirmada_en) if envio else "lectura_confirmada" in vistos
        if solicitada and not confirmada:
            pendientes.append(
                _paso("lectura_pendiente", None, "Solicitada · sin confirmación", "pendiente", etiqueta="Lectura confirmada")
            )
        return con_fecha + pendientes

    # Recibido
    recibido_ev = next((e for e in eventos if e.tipo == "recibido"), None)
    recibido_dt = recibido_ev.ocurrido if recibido_ev else parse_dt(email.get("received_at"))
    pasos.append(
        _paso(
            "recibido",
            recibido_dt,
            f"De {email.get('from')}" if email.get("from") else "",
            "ok",
        )
    )
    copia = next((e for e in eventos if e.tipo == "copia_local"), None)
    if copia:
        pasos.append(_paso("copia_local", copia.ocurrido, copia.detalle, "info"))
    leido = next((e for e in eventos if e.tipo == "leido_panel"), None)
    if leido:
        pasos.append(_paso("leido_panel", leido.ocurrido, leido.detalle, "info"))
    # Respondido: primer correo saliente posterior en el hilo
    recibido_ts = parse_dt(email.get("received_at"))
    respuestas = [
        e for e in todos_los_correos
        if (e.get("direction") or "") == "outbound"
        and parse_dt(e.get("received_at"))
        and (not recibido_ts or parse_dt(e.get("received_at")) > recibido_ts)
    ]
    if respuestas:
        primera = min(respuestas, key=lambda e: parse_dt(e.get("received_at")))
        pasos.append(_paso("respondido", parse_dt(primera.get("received_at")), "", "ok"))
    con_fecha = sorted([p for p in pasos if not p["pendiente"]], key=lambda p: p["ocurrido"])
    return con_fecha
