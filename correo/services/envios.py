"""Casos de uso de redacción, envío y reenvío de correo."""

from __future__ import annotations

import base64
import html as html_lib
import mimetypes
import os
import re
from pathlib import Path

from django.conf import settings

from portfolio.context_processors import DEFAULT_CV_EN, DEFAULT_CV_ES
from portfolio.models import Profile

from .. import analysis, contadores, mime, quota, sanitize, tracking
from ..models import EventoCuota, FirmaCorreo
from ..resend_client import ResendError
from . import auditoria
from .borradores import (
    LIMITE_ADJUNTOS,
    adjuntos_borrador,
    eliminar_borrador,
    incluir_firma,
    lectura_solicitada,
)
from .validacion import parse_addresses, valores_lista


def adjunto_cv(lang: str) -> dict:
    """Lee el CV del perfil (o el PDF por defecto) y lo prepara en base64."""
    site = Profile.load()
    field = site.cv_en if lang == "en" else site.cv
    if field and field.name:
        try:
            if field.storage.exists(field.name):
                with field.storage.open(field.name, "rb") as fh:
                    data = fh.read()
                filename = mime.safe_filename(os.path.basename(field.name))
                return {
                    "filename": filename,
                    "content": base64.b64encode(data).decode("ascii"),
                    "content_type": "application/pdf",
                    "raw_size": len(data),
                }
        except Exception:  # noqa: BLE001
            pass
    default = DEFAULT_CV_EN if lang == "en" else DEFAULT_CV_ES
    path = Path(settings.BASE_DIR) / "portfolio" / "static" / default
    data = path.read_bytes()
    return {
        "filename": os.path.basename(default),
        "content": base64.b64encode(data).decode("ascii"),
        "content_type": "application/pdf",
        "raw_size": len(data),
    }


def adjuntos_de_request(post_data, archivos) -> tuple[list | None, str]:
    """Construye los adjuntos salientes (CV ES/EN + archivos subidos)."""
    attachments = []
    total = 0
    limite = LIMITE_ADJUNTOS
    from .validacion import verdadero

    cv_es = verdadero(post_data.get("cv_es"))
    cv_en = verdadero(post_data.get("cv_en"))
    for lang, activo in (("es", cv_es), ("en", cv_en)):
        if not activo:
            continue
        try:
            item = adjunto_cv(lang)
        except Exception:  # noqa: BLE001
            return None, "No se pudo leer el CV desde el servidor."
        total += item.pop("raw_size", 0)
        attachments.append(item)
    for uploaded in archivos or []:
        if uploaded.size == 0:
            continue
        if uploaded.size > limite:
            return None, f"El archivo {uploaded.name} supera el límite de 25 MB."
        nombre = mime.safe_filename(uploaded.name)
        ext = os.path.splitext(nombre)[1].lower().lstrip(".")
        if ext in analysis.EXTENSIONES_PELIGROSAS:
            return None, f"Por seguridad no se permite adjuntar «.{ext}» ({nombre})."
        total += uploaded.size
        if total > limite:
            return None, "Los adjuntos superan el límite total de 25 MB."
        data = uploaded.read()
        content_type = (
            getattr(uploaded, "content_type", "")
            or mimetypes.guess_type(nombre)[0]
            or "application/octet-stream"
        )
        attachments.append(
            {
                "filename": nombre,
                "content": base64.b64encode(data).decode("ascii"),
                "content_type": content_type,
            }
        )
    return attachments, ""


def cabeceras_lectura(solicitada: bool):
    if not solicitada:
        return None
    return {"Disposition-Notification-To": settings.RESEND_INBOX_ADDRESS}


def reply_subject(subject: str) -> str:
    base = (subject or "").strip()
    return base if re.match(r"^(re|rv):", base, re.I) else f"Re: {base}".strip()


def forward_subject(subject: str) -> str:
    base = (subject or "").strip()
    return base if re.match(r"^(fwd?|rv):", base, re.I) else f"Fw: {base}".strip()


def recopilar_correo(post_data, archivos, modo, borrador=None):
    """Valida destinatarios, sanea el cuerpo, adjunta firma y archivos."""
    try:
        to = parse_addresses(post_data.get("to", ""))
        cc = parse_addresses(post_data.get("cc", ""))
        bcc = parse_addresses(post_data.get("bcc", ""))
    except ValueError as exc:
        return None, str(exc)
    subject = post_data.get("subject", "").strip()[:300]
    html_raw = post_data.get("html", "")
    text_raw = post_data.get("text", "")
    sanitized = sanitize.sanitize_outgoing_html(html_raw)
    if not sanitized and text_raw.strip():
        escaped = html_lib.escape(text_raw.strip()).replace("\n", "<br>")
        sanitized = sanitize.sanitize_outgoing_html(f"<p>{escaped}</p>")
    text = sanitize.outgoing_text(text_raw, sanitized)
    if sanitized and not text:
        text = sanitize.html_to_text(sanitized)
    attachments, att_error = adjuntos_de_request(post_data, archivos)
    if att_error:
        return None, att_error
    if borrador is not None:
        existentes, total_existentes = adjuntos_borrador(
            borrador, valores_lista(post_data, "quitar_adjuntos")
        )
        total_actual = sum(len(base64.b64decode(a["content"])) for a in attachments)
        if total_actual + total_existentes > LIMITE_ADJUNTOS:
            return None, "Los adjuntos superan el límite total de 25 MB."
        attachments = existentes + attachments
    if incluir_firma(post_data):
        firma = FirmaCorreo.load()
        firma_html = firma.render_html()
        firma_text = firma.render_text()
        if sanitized and firma_html:
            sanitized = sanitized + "\n" + firma_html
        if text and firma_text:
            text = text.rstrip() + "\n\n-- \n" + firma_text
    error = ""
    if modo == "nuevo" and not to:
        error = "Escribe al menos un destinatario."
    if not sanitized and not text:
        error = error or "Escribe el mensaje antes de enviar."
    return {
        "to": to,
        "cc": cc,
        "bcc": bcc,
        "subject": subject,
        "html": sanitized,
        "text": text,
        "attachments": attachments,
        "error": error,
    }, ""


def crear_borrador_resend(client, data, modo, thread_id, email_id):
    """Crea el borrador en Resend y lo devuelve listo para enviar."""
    if modo == "responder":
        created = client.create_draft(
            thread_id=thread_id,
            reply_to_email_id=email_id,
            html=data["html"] or None,
            text=data["text"] or None,
        )
        new_id = (created or {}).get("id")
        if not new_id:
            return None, "Resend no devolvió el ID del borrador."
        client.update_draft(
            new_id,
            html=data["html"] or None,
            text=data["text"] or None,
            cc=data["cc"],
            bcc=data["bcc"],
            attachments=data["attachments"],
        )
        return {"draft_id": new_id, "data": data}, ""

    fields = {
        "to": data["to"],
        "cc": data["cc"],
        "bcc": data["bcc"],
        "subject": data["subject"] or "(Sin asunto)",
        "html": data["html"] or None,
        "text": data["text"] or None,
        "attachments": data["attachments"],
    }
    created = client.create_draft(
        **{k: v for k, v in fields.items() if v not in (None, "", [])}
    )
    new_id = (created or {}).get("id")
    if not new_id:
        return None, "Resend no devolvió el ID del borrador."
    return {"draft_id": new_id, "data": data}, ""


def _auditar_envio(actor, *, accion, envio, resend_email_id, data, lectura, origen):
    auditoria.registrar(
        actor,
        accion=accion,
        objeto_tipo="EnvioCorreo",
        objeto_id=(envio.pk if envio is not None else resend_email_id or ""),
        resumen=data.get("subject") or "(Sin asunto)",
        metadatos={
            "origen": origen,
            "resend_email_id": resend_email_id or "",
            "destinatarios": len(data["to"]) + len(data["cc"]) + len(data["bcc"]),
            "lectura_solicitada": bool(lectura),
        },
    )


def enviar_nuevo_o_respuesta(
    client,
    *,
    modo,
    thread_id="",
    email_id="",
    post_data,
    archivos,
    borrador=None,
    original=None,
    actor=None,
):
    """Envía un correo nuevo o una respuesta. Devuelve (ok, error, resultado)."""
    data, error = recopilar_correo(post_data, archivos, modo, borrador=borrador)
    if error:
        return False, error, None
    if (modo == "nuevo" and data["error"]) or (not data["html"] and not data["text"]):
        return False, data["error"] or "Escribe el mensaje antes de enviar.", None

    try:
        result, error = crear_borrador_resend(client, data, modo, thread_id, email_id)
    except ResendError as exc:
        return False, exc.message, None
    if error or not result:
        return False, error or "No se pudo preparar el envío.", None

    draft_id = result["draft_id"]
    data = result["data"]
    lectura = lectura_solicitada(post_data)
    try:
        respuesta = client.send_draft(draft_id, headers=cabeceras_lectura(lectura))
    except ResendError as exc:
        return False, exc.message, None

    resend_email_id = (respuesta or {}).get("id") or ""
    envio = None
    try:
        envio = tracking.registrar_envio_panel(
            client,
            resend_email_id,
            thread_id=thread_id if modo == "responder" else "",
            origen=modo,
            lectura_solicitada=lectura,
            destinatarios=data["to"] + data["cc"] + data["bcc"],
            asunto=data["subject"] or ((original or {}).get("subject") or ""),
        )
    except Exception:  # noqa: BLE001
        pass

    if modo == "responder":
        cantidad = 1 + len(data["cc"]) + len(data["bcc"])
    else:
        cantidad = max(1, len(data["to"]) + len(data["cc"]) + len(data["bcc"]))
    try:
        quota.registrar_evento(
            EventoCuota.TIPO_ENVIADO,
            origen="panel",
            cantidad=cantidad,
            externo_id=f"panel:{draft_id}",
        )
    except Exception:  # noqa: BLE001
        pass

    eliminar_borrador(borrador)
    contadores.invalidar()
    _auditar_envio(
        actor,
        accion="correo.responder" if modo == "responder" else "correo.enviar",
        envio=envio,
        resend_email_id=resend_email_id,
        data=data,
        lectura=lectura,
        origen=modo,
    )
    return (
        True,
        "",
        {
            "draft_id": draft_id,
            "data": data,
            "envio": envio,
            "respuesta": respuesta,
        },
    )


def reenviar_correo(
    client,
    *,
    thread_id,
    email_id,
    post_data,
    archivos,
    borrador=None,
    original=None,
    actor=None,
):
    """Reenvía un correo existente. Devuelve (ok, error, resultado)."""
    data, error = recopilar_correo(post_data, archivos, "reenviar", borrador=borrador)
    if not error and data["error"]:
        error = data["error"]
    if not error and not data["to"]:
        error = "Escribe al menos un destinatario."
    if error:
        return False, error, None

    lectura = lectura_solicitada(post_data)
    try:
        respuesta = client.forward(
            thread_id,
            email_id,
            to=data["to"],
            cc=data["cc"] or None,
            bcc=data["bcc"] or None,
            html=data["html"] or None,
            text=data["text"] or None,
            subject=data["subject"] or None,
            attachments=data["attachments"] or None,
            headers=cabeceras_lectura(lectura),
        )
    except ResendError as exc:
        return False, exc.message, None

    resend_email_id = (respuesta or {}).get("id") or ""
    envio = None
    try:
        envio = tracking.registrar_envio_panel(
            client,
            resend_email_id,
            thread_id=thread_id,
            origen="reenviar",
            lectura_solicitada=lectura,
            destinatarios=data["to"] + data["cc"] + data["bcc"],
            asunto=data["subject"] or ((original or {}).get("subject") or ""),
        )
    except Exception:  # noqa: BLE001
        pass
    try:
        quota.registrar_evento(
            EventoCuota.TIPO_ENVIADO,
            origen="panel",
            cantidad=max(1, len(data["to"]) + len(data["cc"]) + len(data["bcc"])),
            externo_id=f"panel:reenviar:{resend_email_id}" if resend_email_id else "",
        )
    except Exception:  # noqa: BLE001
        pass

    eliminar_borrador(borrador)
    contadores.invalidar()
    _auditar_envio(
        actor,
        accion="correo.reenviar",
        envio=envio,
        resend_email_id=resend_email_id,
        data=data,
        lectura=lectura,
        origen="reenviar",
    )
    return True, "", {"data": data, "respuesta": respuesta, "envio": envio}
