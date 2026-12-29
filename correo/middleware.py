"""Cabeceras privadas para el panel de correo."""

from django.http import HttpResponse


class PrivatePanelMiddleware:
    """Evita indexación y caché compartida de cualquier ruta /panel/."""

    PREFIX = "/panel/"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.path.startswith(self.PREFIX):
            response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
            if "Cache-Control" not in response:
                response["Cache-Control"] = "private, no-store"
        return response
