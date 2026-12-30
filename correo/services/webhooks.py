"""Servicios de webhooks: verificación de firma, idempotencia y registro."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import contadores, mime, quota, tracking
from ..models import EventoCuota, EventoWebhook
from . import auditoria


def _cabecera(headers, nombre: str) -> str:
    """Lee una cabecera de request.headers, de un dict normal o de META de Django."""
    if nombre in headers:
        return str(headers.get(nombre) or "")
    meta = "HTTP_" + nombre.upper().replace("-", "_")
    for clave in (meta, nombre.lower(), nombre.title()):
        if clave in headers:
            return str(headers.get(clave) or "")
    return ""


def verificar_svix(headers, raw_body: bytes, secret: str | None = None) -> tuple[bool, str]:
    """Verifica la firma Svix de Resend (HMAC-SHA256 con tolerancia de 5 min)."""
    secret = settings.RESEND_WEBHOOK_SECRET if secret is None else secret
    if not secret:
        return False, "Webhook sin secreto configurado."
    svix_id = _cabecera(headers, "svix-id")
    timestamp = _cabecera(headers, "svix-timestamp")
    signature = _cabecera(headers, "svix-signature")
    if not svix_id or not timestamp or not signature:
        return False, "Faltan cabeceras de firma."
    try:
        ts = int(timestamp)
    except ValueError:
        return False, "Timestamp inválido."
    if abs(int(timezone.now().timestamp()) - ts) > 300:
        return False, "Timestamp fuera de rango."
    key = secret[6:] if secret.startswith("whsec_") else secret
    try:
        key_bytes = base64.b64decode(key)
    except Exception:  # noqa: BLE001
        key_bytes = key.encode("utf-8")
    signed = f"{svix_id}.{timestamp}.".encode() + raw_body
    expected = base64.b64encode(
        hmac.new(key_bytes, signed, hashlib.sha256).digest()
    ).decode("ascii")
    for item in signature.split():
        version, _, sig = item.partition(",")
        if version == "v1" and hmac.compare_digest(sig, expected):
            return True, ""
    return False, "Firma inválida."


def _procesar_evento(event_id: str, tipo: str, payload: dict) -> None:
    if tipo == "inbox.email.received":
        try:
            quota.registrar_evento(
                EventoCuota.TIPO_RECIBIDO,
                origen="resend",
                cantidad=1,
                externo_id=f"resend:{event_id}",
            )
        except Exception:  # noqa: BLE001
            pass
    try:
        tracking.procesar_evento_resend(payload, event_id)
    except Exception:  # noqa: BLE001
        pass
    if tipo.startswith("inbox."):
        contadores.invalidar()


def procesar_webhook_resend(headers, raw_body: bytes) -> tuple[int, dict]:
    """Procesa un webhook de Resend y devuelve ``(status, cuerpo_json)``."""
    valid, reason = verificar_svix(headers, raw_body)
    if not valid:
        status = 503 if not settings.RESEND_WEBHOOK_SECRET else 401
        return status, {"error": reason}
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
        if not isinstance(payload, dict):
            raise ValueError
    except Exception:  # noqa: BLE001
        return 400, {"error": "JSON inválido"}
    event_id = _cabecera(headers, "svix-id") or payload.get("id") or ""
    if not event_id:
        return 400, {"error": "Evento sin ID"}
    tipo = str(payload.get("type") or "")
    payload_guardado = payload if len(raw_body) <= 100000 else {"truncated": True}
    try:
        with transaction.atomic():
            _, created = EventoWebhook.objects.get_or_create(
                event_id=event_id,
                defaults={"tipo": tipo[:80], "payload": payload_guardado},
            )
    except IntegrityError:
        created = False
    if created:
        try:
            _procesar_evento(event_id, tipo, payload)
        except Exception:  # noqa: BLE001
            pass
    return 200, {"ok": True}


def verificar_hmac_inbound(raw_body: bytes, signature: str, secret: str | None = None) -> bool:
    secret = settings.MAIL_INBOUND_SECRET if secret is None else secret
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(signature, expected)


def procesar_webhook_inbound(
    headers, raw_body: bytes
) -> tuple[int, dict]:
    """Verifica la firma del Worker y guarda la copia local del correo."""
    if not settings.MAIL_INBOUND_SECRET:
        return 503, {"error": "Webhook sin secreto configurado."}
    if len(raw_body) > settings.PRIVATE_MAIL_MAX_BYTES:
        return 413, {"error": "Mensaje demasiado grande."}
    signature = _cabecera(headers, "X-Mail-Signature")
    if not verificar_hmac_inbound(raw_body, signature):
        return 401, {"error": "Firma inválida."}
    try:
        mensaje, created = mime.guardar_entrante(
            raw_body,
            _cabecera(headers, "X-Mail-Envelope-From"),
            _cabecera(headers, "X-Mail-Envelope-To"),
        )
    except Exception as exc:  # noqa: BLE001
        return 400, {"error": f"No se pudo guardar: {type(exc).__name__}"}
    if created:
        auditoria.registrar(
            None,
            accion="correo.entrante.guardar",
            objeto_tipo="MensajeEntrante",
            objeto_id=mensaje.pk,
            resumen=(mensaje.asunto or mensaje.message_id or "Copia local")[:255],
            metadatos={"adjuntos": mensaje.adjuntos.count()},
        )
    return 200, {
        "ok": True,
        "id": mensaje.pk,
        "created": created,
        "adjuntos": mensaje.adjuntos.count(),
    }
