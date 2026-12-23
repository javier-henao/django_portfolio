import os
import time

from django.conf import settings
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.html import escape
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from .emails import send_contact_email
from .forms import ContactForm
from blog.models import Post

from .models import Certification, ContactMessage, Experience, Profile, Project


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
        {
            "projects": projects,
            "form": form,
            "sent": sent,
            "experience": Experience.objects.all(),
            "certifications": Certification.objects.all(),
        },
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


def _sitemap_entry(request, path, alternates):
    loc = escape(request.build_absolute_uri(path))
    links = "".join(
        f'<xhtml:link rel="alternate" hreflang="{lang}" '
        f'href="{escape(request.build_absolute_uri(alt_path))}"/>'
        for lang, alt_path in alternates
    )
    return f"<url><loc>{loc}</loc>{links}</url>"


@never_cache
def sitemap(request):
    site = Profile.load()
    pairs = [("/", "/en/")]
    if site.show_blog:
        pairs.append(("/blog/", "/en/blog/"))
        for post in Post.objects.order_by("-date").only("pk"):
            pairs.append((f"/blog/{post.pk}", f"/en/blog/{post.pk}"))

    entries = []
    for es_path, en_path in pairs:
        alternates = [("es", es_path), ("en", en_path), ("x-default", es_path)]
        entries.append(_sitemap_entry(request, es_path, alternates))
        entries.append(_sitemap_entry(request, en_path, alternates))

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">'
        + "".join(entries)
        + "</urlset>"
    )
    return HttpResponse(xml, content_type="application/xml")


@never_cache
def robots_txt(request):
    sitemap_url = request.build_absolute_uri("/sitemap.xml")
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return HttpResponse(body, content_type="text/plain")
