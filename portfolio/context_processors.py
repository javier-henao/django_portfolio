import json

from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import get_language

from .models import Profile, TrainingVideo

DEFAULT_CV_ES = "portfolio/Javier_Henao_CV_Docencia.pdf"
DEFAULT_CV_EN = "portfolio/Javier_Henao_CV_Docencia_EN.pdf"
DEFAULT_PHOTO = "portfolio/foto.jpg"
OG_IMAGE = "portfolio/og-image.jpg"


def _file_url_if_exists(field):
    """URL del archivo subido solo si sigue existiendo en el almacenamiento."""
    if not field or not field.name:
        return ""
    try:
        if field.storage.exists(field.name):
            return field.url
    except Exception:  # noqa: BLE001 - almacenamiento no disponible: usar respaldo
        return ""
    return ""


def site_content(request):
    """Contenido editable, CV según idioma, SEO y versión de assets."""
    site = Profile.objects.first() or Profile()
    lang = (get_language() or "es").lower()
    is_en = lang.startswith("en")

    def localized(field):
        if is_en:
            value = getattr(site, f"{field}_en", "")
            if value:
                return value
        return getattr(site, field, "")

    if is_en:
        cv_url = _file_url_if_exists(site.cv_en) or static(DEFAULT_CV_EN)
    else:
        cv_url = _file_url_if_exists(site.cv) or static(DEFAULT_CV_ES)

    photo_url = site.photo.url if site.photo else static(DEFAULT_PHOTO)

    training_available = bool(
        site.show_training
        and TrainingVideo.objects.filter(is_published=True)
        .exclude(youtube_id="")
        .exists()
    )

    canonical_url = ""
    og_image_url = ""
    person_jsonld = "{}"
    if request is not None:
        canonical_url = request.build_absolute_uri(request.path)
        og_image_url = request.build_absolute_uri(static(OG_IMAGE))
        raw_skills = site.skills
        if is_en and site.skills_en:
            raw_skills = site.skills_en
        skills = [s.strip() for s in (raw_skills or "").split(",") if s.strip()]
        same_as = [u for u in (site.github_url, site.linkedin_url) if u]
        person = {
            "@context": "https://schema.org",
            "@type": "Person",
            "name": site.name,
            "url": request.build_absolute_uri(reverse("home")),
            "jobTitle": localized("role"),
            "description": localized("meta_description"),
            "image": request.build_absolute_uri(photo_url),
            "sameAs": same_as,
            "knowsAbout": skills,
        }
        person_jsonld = json.dumps(person, ensure_ascii=False).replace("</", "<\\/")

    return {
        "site": site,
        "cv_url": cv_url,
        "photo_url": photo_url,
        "canonical_url": canonical_url,
        "og_image_url": og_image_url,
        "person_jsonld": person_jsonld,
        "training_available": training_available,
        "training_url": reverse("training"),
    }
