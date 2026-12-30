"""Recepción y almacenamiento privado de copias locales de correo entrante."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from datetime import UTC
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import AdjuntoEntrante, MensajeEntrante

MAX_ADJUNTOS = 30


def private_root() -> Path:
    root = Path(settings.PRIVATE_MAIL_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_join(relative: str) -> Path:
    root = private_root().resolve()
    candidate = (root / relative).resolve()
    if root != candidate and root not in candidate.parents:
        raise ValueError("Ruta privada inválida")
    return candidate


def safe_filename(name: str, fallback: str = "adjunto.bin") -> str:
    base = os.path.basename((name or "").replace("\\", "/")).strip()
    base = re.sub(r"[\x00-\x1f\x7f]+", "", base)
    base = re.sub(r'[<>:"/\\|?*]+', "_", base)
    base = base.strip(". ") or fallback
    return base[:180]


def _decode_header(value) -> str:
    if value is None:
        return ""
    try:
        return str(value)
    except Exception:  # noqa: BLE001
        return ""


def parse_raw_email(raw_bytes: bytes):
    """Extrae metadatos, cuerpos y adjuntos de un mensaje MIME crudo."""
    msg = BytesParser(policy=policy.default).parsebytes(raw_bytes)

    def header(name):
        try:
            return _decode_header(msg.get(name, ""))
        except Exception:  # noqa: BLE001
            return ""

    from_header = header("From")
    from_name, from_email = parseaddr(from_header)
    to_header = header("To")
    cc_header = header("Cc")
    subject = header("Subject")
    message_id = header("Message-ID").strip()
    date_raw = header("Date")
    fecha = None
    if date_raw:
        try:
            fecha = parsedate_to_datetime(date_raw)
            if fecha and fecha.tzinfo is None:
                fecha = fecha.replace(tzinfo=UTC)
        except Exception:  # noqa: BLE001
            fecha = None

    es_mdn = (
        msg.get_content_type() == "multipart/report"
        and str(msg.get_param("report-type") or "").lower() == "disposition-notification"
    )
    mdn_original = ""
    mdn_disposicion = ""
    if es_mdn:
        for part in msg.walk():
            if part.get_content_type() != "message/disposition-notification":
                continue
            payload = part.get_payload()
            mdn_msg = None
            if isinstance(payload, list) and payload:
                mdn_msg = payload[0]
            else:
                decoded = part.get_payload(decode=True)
                if decoded is None and isinstance(payload, str):
                    decoded = payload.encode("utf-8", errors="replace")
                if decoded:
                    try:
                        mdn_msg = BytesParser(policy=policy.default).parsebytes(decoded)
                    except Exception:  # noqa: BLE001
                        mdn_msg = None
            if mdn_msg is not None:
                try:
                    mdn_original = _decode_header(mdn_msg.get("Original-Message-ID", "")).strip()
                    mdn_disposicion = _decode_header(mdn_msg.get("Disposition", "")).strip()
                except Exception:  # noqa: BLE001
                    pass
            break

    text_parts = []
    html_parts = []
    attachments = []
    for part in msg.walk():
        if part.is_multipart():
            continue
        content_type = part.get_content_type()
        if es_mdn and content_type in {"message/disposition-notification", "message/rfc822"}:
            continue
        disposition = (part.get_content_disposition() or "").lower()
        filename = part.get_filename()
        payload = None
        try:
            payload = part.get_payload(decode=True) or b""
        except Exception:  # noqa: BLE001
            payload = b""

        is_attachment = bool(filename) or disposition == "attachment"
        if is_attachment:
            if len(attachments) < MAX_ADJUNTOS:
                attachments.append(
                    {
                        "filename": safe_filename(filename or f"adjunto-{len(attachments) + 1}"),
                        "content_type": content_type,
                        "data": payload,
                    }
                )
            continue
        if content_type == "text/plain":
            charset = part.get_content_charset() or "utf-8"
            try:
                text_parts.append(payload.decode(charset, errors="replace"))
            except LookupError:
                text_parts.append(payload.decode("utf-8", errors="replace"))
        elif content_type == "text/html":
            charset = part.get_content_charset() or "utf-8"
            try:
                html_parts.append(payload.decode(charset, errors="replace"))
            except LookupError:
                html_parts.append(payload.decode("utf-8", errors="replace"))

    recipients = ", ".join(
        part.strip()
        for part in (to_header, cc_header)
        if part and part.strip()
    )
    return {
        "from_header": from_header,
        "from_name": from_name,
        "from_email": from_email.lower() if from_email else "",
        "to_header": to_header,
        "destinatarios": recipients,
        "subject": subject.strip(),
        "message_id": message_id,
        "fecha": fecha,
        "text_body": "\n\n".join(p for p in text_parts if p.strip()),
        "html_body": "\n".join(p for p in html_parts if p.strip()),
        "attachments": attachments,
        "es_mdn": es_mdn,
        "mdn_original_message_id": mdn_original[:255],
        "mdn_disposicion": mdn_disposicion[:200],
    }


def _existente(parsed, huella: str, envelope_to: str):
    """Busca una copia local ya guardada (misma clave que los constraints)."""
    if parsed["message_id"]:
        return MensajeEntrante.objects.filter(
            message_id=parsed["message_id"][:255], envelope_to=envelope_to
        ).first()
    return MensajeEntrante.objects.filter(
        message_id="", huella=huella, envelope_to=envelope_to
    ).first()


def _limpiar_carpeta(folder: str) -> None:
    try:
        shutil.rmtree(safe_join(folder), ignore_errors=True)
    except Exception:  # noqa: BLE001
        pass


def guardar_entrante(raw_bytes: bytes, envelope_from="", envelope_to=""):
    """Guarda una copia local deduplicada y atómica. Devuelve (mensaje, creado).

    Los constraints únicos parciales de ``MensajeEntrante`` son la última
    defensa ante dos entregas simultáneas del Worker: si una carrera choca con
    la unicidad, se limpian los archivos recién escritos y se devuelve la copia
    ya existente.
    """
    huella = hashlib.sha256(raw_bytes).hexdigest()
    parsed = parse_raw_email(raw_bytes)
    envelope_to_norm = (envelope_to or "")[:320]
    envelope_from_norm = (envelope_from or "")[:320]

    existing = _existente(parsed, huella, envelope_to_norm)
    if existing:
        return existing, False

    folder = f"inbound/{uuid.uuid4().hex}"
    base_dir = safe_join(folder)
    adj_dir = base_dir / "adjuntos"
    raw_rel = f"{folder}/mensaje.eml"
    adjuntos_info = []
    try:
        adj_dir.mkdir(parents=True, exist_ok=True)
        (base_dir / "mensaje.eml").write_bytes(raw_bytes)
        for index, item in enumerate(parsed["attachments"], start=1):
            data = item["data"] or b""
            rel = f"{folder}/adjuntos/{index:02d}_{item['filename']}"
            try:
                target = safe_join(rel)
                target.write_bytes(data)
            except Exception:  # noqa: BLE001
                rel = ""
            adjuntos_info.append((item, data, rel))
    except Exception:
        _limpiar_carpeta(folder)
        raise

    sent_date = parsed["fecha"] or timezone.now()
    if timezone.is_naive(sent_date):
        sent_date = timezone.make_aware(sent_date, UTC)

    try:
        with transaction.atomic():
            mensaje = MensajeEntrante.objects.create(
                message_id=parsed["message_id"][:255],
                remitente=(parsed["from_header"] or parsed["from_email"])[:320],
                destinatarios=parsed["destinatarios"],
                asunto=parsed["subject"][:500],
                fecha=sent_date,
                tamano=len(raw_bytes),
                cuerpo_texto=parsed["text_body"],
                cuerpo_html=parsed["html_body"],
                envelope_from=envelope_from_norm,
                envelope_to=envelope_to_norm,
                archivo_crudo=raw_rel,
                huella=huella,
                es_confirmacion_lectura=parsed["es_mdn"],
                original_message_id=parsed["mdn_original_message_id"],
                disposicion=parsed["mdn_disposicion"],
            )
            for item, data, rel in adjuntos_info:
                AdjuntoEntrante.objects.create(
                    mensaje=mensaje,
                    nombre=item["filename"],
                    content_type=(item["content_type"] or "")[:160],
                    tamano=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),
                    ruta=rel,
                )
    except IntegrityError:
        _limpiar_carpeta(folder)
        existing = _existente(parsed, huella, envelope_to_norm)
        if existing:
            return existing, False
        raise
    except Exception:
        _limpiar_carpeta(folder)
        raise

    try:
        from . import tracking

        tracking.registrar_copia_local(mensaje, len(adjuntos_info))
    except Exception:  # noqa: BLE001
        pass
    return mensaje, True
