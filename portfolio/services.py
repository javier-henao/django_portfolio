"""Casos de uso del portafolio (formulario de contacto)."""

from __future__ import annotations

from django.db import transaction

from .emails import send_contact_email
from .models import ContactMessage


def registrar_y_enviar_contacto(
    *, name: str, email: str, message: str, recipient: str, enviar_correo=None
) -> tuple[ContactMessage, bool, str]:
    """Guarda el mensaje como bitácora y luego intenta enviarlo.

    La llamada externa (Resend/SMTP) se ejecuta fuera de la transacción para
    no retener bloqueos ni revertir el registro si el proveedor falla. El
    resultado se anota en ``email_sent``/``error``.
    """
    enviar_correo = enviar_correo or send_contact_email
    with transaction.atomic():
        record = ContactMessage.objects.create(
            name=name, email=email, message=message
        )
    ok, error = enviar_correo(
        name=name, email=email, message=message, recipient=recipient
    )
    error = "" if ok else (error or "")[:2000]
    ContactMessage.objects.filter(pk=record.pk).update(
        email_sent=ok, error=error
    )
    record.email_sent = ok
    record.error = error
    return record, ok, error
