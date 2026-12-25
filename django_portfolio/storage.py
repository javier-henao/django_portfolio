"""Almacenamiento de estáticos con manifiesto y nombre con hash de contenido."""

from django.conf import settings
from whitenoise.storage import CompressedManifestStaticFilesStorage


class PortfolioManifestStaticFilesStorage(CompressedManifestStaticFilesStorage):
    """WhiteNoise + manifiesto, con URL sin hash si aún no hay manifiesto.

    En producción ``start.sh`` ejecuta ``collectstatic`` antes de arrancar y el
    manifiesto siempre existe. En tests (o en una página de error durante un
    despliegue incompleto) se evita un 500 por un manifiesto ausente devolviendo
    la URL estática original.
    """

    def url(self, name):
        if not self.hashed_files and not settings.DEBUG:
            return f"{settings.STATIC_URL}{name.lstrip('/')}"
        return super().url(name)
