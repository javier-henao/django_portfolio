import os
import time

from django.conf import settings
from django.db import connection
from django.db.models import Prefetch
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseServerError,
    JsonResponse,
)
from django.middleware.csp import get_nonce
from django.shortcuts import get_object_or_404, redirect, render
from django.template import loader
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from .emails import send_contact_email
from .forms import ContactForm
from blog.models import Post

from .models import (
    Certification,
    ContactMessage,
    Education,
    Experience,
    Profile,
    Project,
    SkillGroup,
    TeachingArea,
    TrainingResource,
    TrainingTopic,
    TrainingVideo,
)


def published_training_videos():
    """Videos publicados con un ID de YouTube válido, en orden de tema y video."""
    return (
        TrainingVideo.objects.filter(is_published=True)
        .exclude(youtube_id="")
        .select_related("topic")
        .prefetch_related("steps", "resources")
        .order_by("topic__order", "order", "id")
    )


def training_topics_with_videos():
    """Temas en orden que tienen al menos un video publicado."""
    published = (
        TrainingVideo.objects.filter(is_published=True)
        .exclude(youtube_id="")
        .prefetch_related("steps", "resources")
        .order_by("order", "id")
    )
    topics = TrainingTopic.objects.order_by("order", "id").prefetch_related(
        Prefetch("videos", queryset=published, to_attr="published_videos")
    )
    return [topic for topic in topics if topic.published_videos]


def training_is_available(site=None):
    """Aprendamos se muestra si está activo; sin videos enseña «Próximamente»."""
    site = site or Profile.load()
    return bool(site.show_training)


@never_cache
def home(request):
    """Inicio: portada breve con accesos a las páginas y clases publicadas."""
    site = Profile.load()
    projects = list(Project.objects.all())
    featured = [project for project in projects if project.featured][:3] or projects[:3]
    training_videos = list(published_training_videos()) if site.show_training else []
    return render(
        request,
        "home.html",
        {
            "featured_projects": featured,
            "training_has_videos": bool(training_videos),
            "training_preview": training_videos[:3],
            "training_total": len(training_videos),
        },
    )


@never_cache
def profile(request):
    """Perfil: bio, ficha, ubicación, idiomas y competencias técnicas."""
    return render(
        request,
        "profile.html",
        {"skill_groups": SkillGroup.objects.all()},
    )


@never_cache
def teaching(request):
    """Docencia: áreas, docencia virtual, formación y experiencia docente."""
    return render(
        request,
        "teaching.html",
        {
            "teaching_areas": TeachingArea.objects.filter(
                kind=TeachingArea.KIND_AREA
            ),
            "virtual_practices": TeachingArea.objects.filter(
                kind=TeachingArea.KIND_VIRTUAL
            ),
            "teacher_training": Education.objects.filter(
                kind=Education.KIND_TEACHING
            ),
            "teaching_experience": Experience.objects.filter(
                kind=Experience.KIND_TEACHING
            ),
        },
    )


@never_cache
def career(request):
    """Trayectoria: experiencia profesional, formación académica y certificaciones."""
    return render(
        request,
        "career.html",
        {
            "experience": Experience.objects.filter(kind=Experience.KIND_WORK),
            "education": Education.objects.filter(kind=Education.KIND_ACADEMIC),
            "certifications": Certification.objects.all(),
        },
    )


@never_cache
def projects(request):
    """Proyectos: catálogo completo con contexto, descripción y placa."""
    return render(request, "projects.html", {"projects": Project.objects.all()})


@never_cache
def contact(request):
    """Contacto: formulario Resend y vías directas."""
    site = Profile.load()
    form = ContactForm(request.POST or None)
    sent = request.GET.get("enviado") == "1"

    if request.method == "POST" and form.is_valid():
        # Trampa antispam: si viene rellena, fingimos éxito sin enviar nada.
        if form.cleaned_data["website"]:
            return redirect(f"{reverse('contact')}?enviado=1#contacto")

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
                return redirect(f"{reverse('contact')}?enviado=1#contacto")

            form.add_error(
                None,
                _(
                    "No se pudo enviar el mensaje. Inténtalo de nuevo o "
                    "escríbeme por WhatsApp."
                ),
            )

    return render(request, "contact.html", {"form": form, "sent": sent})


@never_cache
def training(request):
    """Página de Aprendamos: clases gratuitas en video o estado Próximamente."""
    site = Profile.load()
    topics = training_topics_with_videos() if site.show_training else []
    videos_count = sum(len(topic.published_videos) for topic in topics)
    return render(
        request,
        "training.html",
        {
            "topics": topics,
            "videos_count": videos_count,
            "upcoming": bool(site.show_training and not topics),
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


def _sitemap_entry(request, path, alternates, lastmod=None):
    loc = escape(request.build_absolute_uri(path))
    links = "".join(
        f'<xhtml:link rel="alternate" hreflang="{lang}" '
        f'href="{escape(request.build_absolute_uri(alt_path))}"/>'
        for lang, alt_path in alternates
    )
    modified = f"<lastmod>{escape(lastmod)}</lastmod>" if lastmod else ""
    return f"<url><loc>{loc}</loc>{modified}{links}</url>"


@never_cache
def lesson(request, slug):
    """Página de una clase: video, práctica guiada, editor y archivos."""
    site = Profile.load()
    if not site.show_training:
        raise Http404("Aprendamos no está disponible.")
    video = get_object_or_404(
        TrainingVideo.objects.filter(is_published=True)
        .exclude(youtube_id="")
        .select_related("topic")
        .prefetch_related("steps", "resources"),
        slug=slug,
    )
    return render(
        request,
        "lesson.html",
        {
            "video": video,
            "steps": list(video.steps.all()),
            "resources": list(video.resources.all()),
        },
    )


@never_cache
def training_resource_download(request, slug, resource_id):
    """Descarga un archivo de una clase publicada desde la propia app."""
    site = Profile.load()
    if not site.show_training:
        raise Http404("Aprendamos no está disponible.")
    resource = get_object_or_404(
        TrainingResource.objects.select_related("video").filter(
            video__slug=slug,
            video__is_published=True,
        )
        .exclude(video__youtube_id=""),
        pk=resource_id,
    )
    if not resource.file:
        raise Http404("Archivo no encontrado.")
    try:
        file_handle = resource.file.open("rb")
    except Exception:  # noqa: BLE001 - archivo ausente o storage no disponible
        raise Http404("Archivo no encontrado.")
    response = FileResponse(
        file_handle,
        as_attachment=True,
        filename=resource.filename or "archivo",
    )
    response["Cache-Control"] = "private, max-age=0, no-store"
    return response


def server_error(request, template_name="500.html"):
    """Página 500 propia, con nonce CSP sin depender de la base de datos.

    Se renderiza con un Context plano (sin context processors) para que un
    fallo de base de datos no impida mostrar la página de error.
    """
    template = loader.get_template(template_name)
    nonce = get_nonce(request)
    context = {
        "contact_email": getattr(settings, "CONTACT_EMAIL", ""),
        "csp_nonce": nonce if nonce is not None else "",
    }
    return HttpResponseServerError(template.render(context))


@never_cache
def sitemap(request):
    site = Profile.load()
    updated = getattr(site, "updated_at", None)
    site_lastmod = (
        timezone.localtime(updated).date().isoformat()
        if updated
        else timezone.localdate().isoformat()
    )
    pairs = [
        ("/", "/en/", site_lastmod),
        ("/perfil/", "/en/perfil/", site_lastmod),
        ("/docencia/", "/en/docencia/", site_lastmod),
        ("/trayectoria/", "/en/trayectoria/", site_lastmod),
        ("/proyectos/", "/en/proyectos/", site_lastmod),
        ("/contacto/", "/en/contacto/", site_lastmod),
    ]
    if training_is_available(site):
        pairs.append(("/aprendamos/", "/en/aprendamos/", site_lastmod))
        for video in (
            TrainingVideo.objects.filter(is_published=True)
            .exclude(youtube_id="")
            .only("slug", "created_at")
        ):
            video_lastmod = (
                timezone.localtime(video.created_at).date().isoformat()
                if video.created_at
                else site_lastmod
            )
            pairs.append(
                (
                    f"/aprendamos/{video.slug}/",
                    f"/en/aprendamos/{video.slug}/",
                    video_lastmod,
                )
            )
    if site.show_blog:
        pairs.append(("/blog/", "/en/blog/", site_lastmod))
        for post in Post.objects.order_by("-date").only("pk", "date"):
            post_lastmod = post.date.isoformat() if post.date else site_lastmod
            pairs.append(
                (f"/blog/{post.pk}", f"/en/blog/{post.pk}", post_lastmod)
            )

    entries = []
    for es_path, en_path, lastmod in pairs:
        alternates = [("es", es_path), ("en", en_path), ("x-default", es_path)]
        entries.append(_sitemap_entry(request, es_path, alternates, lastmod))
        entries.append(_sitemap_entry(request, en_path, alternates, lastmod))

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
