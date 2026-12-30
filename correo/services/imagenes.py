"""Proxy de imágenes remotas con protección SSRF para el visor de correo."""

from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, validator):
        self.validator = validator

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.validator(newurl):
            raise urllib.error.URLError("Redirección no permitida")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def url_publica(url: str) -> bool:
    """Solo permite http/https en puertos estándar que resuelvan a IP pública."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.port not in (None, 80, 443):
            return False
        infos = socket.getaddrinfo(
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
        )
        if not infos:
            return False
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not ip.is_global:
                return False
        return True
    except Exception:  # noqa: BLE001
        return False


def descargar_imagen_remota(url: str, validador=url_publica):
    """Descarga una imagen pública con límite de tamaño.

    Devuelve ``(status, contenido, content_type)``. No lanza excepciones de
    red: la vista traduce el estado a una respuesta HTTP.
    """
    if not url or not validador(url):
        return 400, b"", ""
    opener = urllib.request.build_opener(_SafeRedirectHandler(validador))
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; javierhenao-portfolio-mail/1.0)",
            "Accept": "image/avif,image/webp,image/png,image/jpeg,image/gif,image/*;q=0.8",
        },
    )
    try:
        with opener.open(req, timeout=6) as response:
            content_type = (
                (response.headers.get("Content-Type") or "")
                .split(";")[0]
                .strip()
                .lower()
            )
            if not content_type.startswith("image/") or content_type == "image/svg+xml":
                return 415, b"", ""
            data = response.read(5 * 1024 * 1024 + 1)
            if len(data) > 5 * 1024 * 1024:
                return 413, b"", ""
    except Exception:  # noqa: BLE001
        return 502, b"", ""
    return 200, data, content_type
