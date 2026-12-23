import logging
import os

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache

from .forms import ContactForm
from .models import Profile, Project

logger = logging.getLogger(__name__)


@never_cache
def home(request):
    projects = Project.objects.all()
    site = Profile.load()
    form = ContactForm(request.POST or None)
    sent = request.GET.get("enviado") == "1"

    if request.method == "POST" and form.is_valid():
        # Trampa antispam: si viene rellena, fingimos éxito sin enviar nada.
        if form.cleaned_data["website"]:
            return redirect(f"{reverse('home')}?enviado=1#contacto")

        name = " ".join(form.cleaned_data["name"].split())
        email = form.cleaned_data["email"]
        message = form.cleaned_data["message"]
        recipient = site.contact_email or settings.CONTACT_EMAIL

        if not settings.EMAIL_HOST and not settings.DEBUG:
            form.add_error(
                None,
                "El envío por formulario no está disponible ahora mismo. "
                "Escríbeme por WhatsApp o al correo.",
            )
        else:
            try:
                EmailMessage(
                    subject=f"Contacto desde el portafolio: {name}",
                    body=f"Nombre: {name}\nCorreo: {email}\n\n{message}",
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[recipient],
                    reply_to=[email],
                ).send(fail_silently=False)
            except Exception:  # noqa: BLE001
                logger.exception("No se pudo enviar el mensaje de contacto")
                form.add_error(
                    None,
                    "No se pudo enviar el mensaje. Inténtalo de nuevo o "
                    "escríbeme por WhatsApp.",
                )
            else:
                return redirect(f"{reverse('home')}?enviado=1#contacto")

    return render(
        request,
        "home.html",
        {"projects": projects, "form": form, "sent": sent},
    )


@never_cache
def healthz(request):
    """Comprobación de salud usada por Railway/monitorización."""
    engine = settings.DATABASES.get("default", {}).get("ENGINE", "")

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:  # noqa: BLE001
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)

    if "postgresql" in engine:
        storage = "postgresql"
    elif os.getenv("RAILWAY_VOLUME_MOUNT_PATH"):
        storage = "volume"
    else:
        storage = "ephemeral"

    return JsonResponse(
        {
            "status": "ok",
            "database": engine.rsplit(".", 1)[-1] if engine else "unknown",
            "storage": storage,
            "persistent": storage != "ephemeral",
        }
    )
