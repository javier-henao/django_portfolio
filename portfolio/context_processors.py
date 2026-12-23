from django.conf import settings
from django.templatetags.static import static
from django.utils.translation import get_language

from .models import Profile

DEFAULT_CV = "portfolio/Javier_Henao_Software_Cybersecurity_CV.pdf"
DEFAULT_PHOTO = "portfolio/foto.jpg"


def site_content(request):
    """Contenido editable, CV según idioma y versión de assets."""
    site = Profile.objects.first() or Profile()
    lang = (get_language() or "es").lower()

    if lang.startswith("en") and site.cv_en:
        cv_url = site.cv_en.url
    elif site.cv:
        cv_url = site.cv.url
    else:
        cv_url = static(DEFAULT_CV)

    return {
        "site": site,
        "cv_url": cv_url,
        "photo_url": site.photo.url if site.photo else static(DEFAULT_PHOTO),
        "asset_version": settings.ASSET_VERSION,
    }
