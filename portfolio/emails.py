import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils.translation import gettext as _

logger = logging.getLogger(__name__)

RESEND_ENDPOINT = "https://api.resend.com/emails"


def _send_with_resend(*, subject, body, recipient, reply_to):
    payload = {
        "from": settings.DEFAULT_FROM_EMAIL,
        "to": [recipient],
        "reply_to": [reply_to],
        "subject": subject,
        "text": body,
    }
    request = urllib.request.Request(
        RESEND_ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            # Cloudflare (delante de api.resend.com) bloquea Python-urllib con
            # un 403 "error code: 1010"; un User-Agent propio pasa sin problema.
            "User-Agent": "javierhenao-portfolio/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8") or "{}")
            logger.info("Correo de contacto enviado con Resend: %s", data.get("id"))
            return True, ""
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        logger.error("Resend respondió HTTP %s: %s", exc.code, detail)
        return False, f"Resend HTTP {exc.code}: {detail}"
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falló la petición a Resend")
        return False, f"{type(exc).__name__}: {exc}"[:500]


def _registrar_envio_contacto():
    """Suma el envío al contador local de cuota (fuente de respaldo)."""
    try:
        from correo import quota
        from correo.models import EventoCuota

        quota.registrar_evento(
            EventoCuota.TIPO_ENVIADO, origen="formulario", cantidad=1
        )
    except Exception:  # noqa: BLE001
        pass


def send_contact_email(*, name, email, message, recipient):
    """Envía el mensaje de contacto. Devuelve (ok, error)."""
    subject = f"{_('Contacto desde el portafolio')}: {name}"
    body = (
        f"{_('Nombre')}: {name}\n"
        f"{_('Correo')}: {email}\n\n"
        f"{message}"
    )

    if settings.RESEND_API_KEY:
        ok, error = _send_with_resend(
            subject=subject,
            body=body,
            recipient=recipient,
            reply_to=email,
        )
        if ok:
            _registrar_envio_contacto()
        return ok, error

    if settings.EMAIL_HOST:
        try:
            EmailMessage(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[recipient],
                reply_to=[email],
            ).send(fail_silently=False)
            _registrar_envio_contacto()
            return True, ""
        except Exception as exc:  # noqa: BLE001
            logger.exception("No se pudo enviar el mensaje de contacto por SMTP")
            return False, f"{type(exc).__name__}: {exc}"[:500]

    if settings.DEBUG:
        logger.info("Correo de contacto (desarrollo):\n%s", body)
        return True, ""

    logger.error("Formulario de contacto sin proveedor de correo configurado")
    return False, "RESEND_API_KEY no configurada"
