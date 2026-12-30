"""Middleware de host canónico y cabeceras de seguridad del sitio."""

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


class CanonicalHostMiddleware:
    """Redirige hosts no canónicos (Railway, www) al dominio propio.

    El healthcheck se deja pasar en cualquier host para no romper el chequeo
    interno de Railway. Los hosts locales y el cliente de tests no se tocan.
    """

    EXEMPT_HOSTS = {"localhost", "127.0.0.1", "[::1]", "testserver"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        host = request.META.get("HTTP_HOST", "").strip().lower()
        if host.startswith("["):
            host = host.split("]", 1)[0] + "]"
        else:
            host = host.split(":", 1)[0]
        canonical = settings.CANONICAL_HOST.strip().lower()

        if (
            host
            and canonical
            and host not in self.EXEMPT_HOSTS
            and host != canonical
            and request.path not in {"/healthz/", "/readyz/"}
        ):
            return HttpResponsePermanentRedirect(
                f"https://{canonical}{request.get_full_path()}"
            )
        return self.get_response(request)


class SecurityHeadersMiddleware:
    """Añade Permissions-Policy a todas las respuestas dinámicas."""

    PERMISSIONS_POLICY = (
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if "Permissions-Policy" not in response:
            response["Permissions-Policy"] = self.PERMISSIONS_POLICY
        return response
