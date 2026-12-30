"""Middleware de registro de visitas públicas para el panel privado."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import urllib.parse

from django.conf import settings
from django.utils import timezone

from .models import VisitaPublica
from .paises import pais_nombre_para

logger = logging.getLogger(__name__)

PREFIJOS_EXCLUIDOS = (
    "/panel/",
    "/admin/",
    "/static/",
    "/media/",
    "/healthz/",
    "/readyz/",
)
RUTAS_EXCLUIDAS = {"/robots.txt", "/sitemap.xml", "/favicon.ico"}
BOTS_RE = re.compile(
    r"bot|crawler|spider|slurp|bingpreview|facebookexternalhit|embedly|"
    r"quora link preview|pinterest|vkshare|w3c_validator|lighthouse|"
    r"pagespeed|gtmetrix|pingdom|uptimerobot",
    re.IGNORECASE,
)
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")


def _limpiar_texto(value, max_length: int) -> str:
    texto = urllib.parse.unquote(str(value or ""))
    texto = _CONTROL_RE.sub(" ", texto)
    texto = " ".join(texto.split())
    if texto.lower() in {"unknown", "desconocido", "n/a", "none"}:
        return ""
    return texto[:max_length]


def geolocalizacion_desde_cabeceras(headers) -> dict[str, str]:
    """Lee país/ciudad/región de las cabeceras de Cloudflare si existen."""
    codigo = _limpiar_texto(headers.get("CF-IPCountry", ""), 2).upper()
    if codigo in {"XX", "T1"}:
        codigo = ""
    ciudad = _limpiar_texto(headers.get("CF-IPCity", ""), 120)
    region = _limpiar_texto(
        headers.get("CF-IPRegion", "") or headers.get("CF-Region", ""), 120
    )
    return {
        "pais_codigo": codigo,
        "pais_nombre": pais_nombre_para(codigo)[:120],
        "ciudad": ciudad,
        "region": region,
    }


def generar_hash_visitante(ip: str, user_agent: str, fecha_local=None) -> str:
    """Hash diario no reversible de IP + User-Agent (sin guardar ambos)."""
    fecha = fecha_local or timezone.localdate()
    mensaje = f"{fecha.isoformat()}|{(ip or '').strip()}|{user_agent or ''}"
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        mensaje.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _ip_cliente(request) -> str:
    forwarded = request.META.get("HTTP_CF_CONNECTING_IP", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip()
    return request.META.get("REMOTE_ADDR", "") or ""


def _es_bot(user_agent: str) -> bool:
    return bool(BOTS_RE.search(user_agent or ""))


def _es_prefetch(request) -> bool:
    proposito = (
        request.headers.get("Sec-Purpose", "")
        + " "
        + request.headers.get("Purpose", "")
        + " "
        + request.headers.get("X-Moz", "")
    ).lower()
    return any(word in proposito for word in ("prefetch", "prerender", "preload"))


def _ruta_excluida(path: str) -> bool:
    if path in RUTAS_EXCLUIDAS:
        return True
    return any(path.startswith(prefijo) for prefijo in PREFIJOS_EXCLUIDOS)


class RegistroVisitasMiddleware:
    """Registra visitas a páginas públicas exitosas; nunca rompe la respuesta.

    Debe colocarse después de ``AuthenticationMiddleware`` para no contar las
    visitas del propio superusuario autenticado.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            self._registrar(request, response)
        except Exception as exc:  # noqa: BLE001 - nunca tumbar la página pública
            logger.warning("Visita pública no registrada (%s)", type(exc).__name__)
        return response

    def _registrar(self, request, response) -> None:
        if request.method != "GET" or response.status_code != 200:
            return
        if not response.get("Content-Type", "").lower().startswith("text/html"):
            return
        if _ruta_excluida(request.path):
            return
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.is_superuser:
            return
        if _es_prefetch(request):
            return
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:512]
        if _es_bot(user_agent):
            return

        ahora = timezone.now()
        geo = geolocalizacion_desde_cabeceras(request.headers)
        VisitaPublica.objects.create(
            visitado_en=ahora,
            ruta=(request.path or "/")[:255],
            pais_codigo=geo["pais_codigo"],
            pais_nombre=geo["pais_nombre"],
            ciudad=geo["ciudad"],
            region=geo["region"],
            visitante_hash=generar_hash_visitante(
                _ip_cliente(request), user_agent, timezone.localdate(ahora)
            ),
        )
