import json

from django.conf import settings
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import get_language

from .models import Profile, TrainingVideo

DEFAULT_CV = "portfolio/Javier_Henao_Software_Cybersecurity_CV.pdf"
DEFAULT_PHOTO = "portfolio/foto.jpg"
OG_IMAGE = "portfolio/og-image.jpg"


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

    if is_en and site.cv_en:
        cv_url = site.cv_en.url
    elif site.cv:
        cv_url = site.cv.url
    else:
        cv_url = static(DEFAULT_CV)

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
        skills = [s.strip() for s in (site.skills or "").split(",") if s.strip()]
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
        "asset_version": settings.ASSET_VERSION,
        "canonical_url": canonical_url,
        "og_image_url": og_image_url,
        "person_jsonld": person_jsonld,
        "training_available": training_available,
        "training_url": reverse("training"),
    }
