import os
import time

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from .emails import send_contact_email
from .forms import ContactForm
from .models import ContactMessage, Profile, Project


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

        now = time.time()
        last = request.session.get("contact_last")
        if last and now - last < 60:
            form.add_error(
                None,
                _("Espera un momento antes de enviar otro mensaje."),
            )
        else:
            name = " ".join(form.cleaned_data["name"].split())
            email = form.cleaned_data["email"]
            message = form.cleaned_data["message"]
            recipient = site.contact_email or settings.CONTACT_EMAIL

            record = ContactMessage.objects.create(
                name=name, email=email, message=message
            )
            ok, error = send_contact_email(
                name=name, email=email, message=message, recipient=recipient
            )
            record.email_sent = ok
            record.error = "" if ok else error
            record.save(update_fields=["email_sent", "error"])

            if ok:
                request.session["contact_last"] = now
                return redirect(f"{reverse('home')}?enviado=1#contacto")

            form.add_error(
                None,
                _(
                    "No se pudo enviar el mensaje. Inténtalo de nuevo o "
                    "escríbeme por WhatsApp."
                ),
            )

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
