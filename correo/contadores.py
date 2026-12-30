"""Contadores de carpetas y correos sin leer (Resend + borradores locales)."""

from __future__ import annotations

from django.conf import settings
from django.core.cache import cache

from . import resend_client
from .models import BorradorCorreo

CACHE_SECONDS = 45
CARPETAS_REMOTAS = ("inbox", "sent", "archive", "spam", "trash")


def _cache_key() -> str:
    return f"correo:contadores:{settings.RESEND_INBOX_ID}"


def _base_vacia() -> dict:
    return {
        "carpetas": {clave: 0 for clave in CARPETAS_REMOTAS},
        "no_leidos": 0,
    }


def _contar_no_leidos_inbox(client, threads: list) -> int:
    total = 0
    for thread in threads:
        if thread.get("read"):
            continue
        thread_id = thread.get("id")
        if not thread_id:
            continue
        try:
            emails = client.list_thread_emails(thread_id).get("data", [])
        except Exception:  # noqa: BLE001
            continue
        total += sum(
            1
            for email in emails
            if (email.get("direction") or "inbound") == "inbound"
            and not email.get("read")
        )
    return total


def cargar(forzar: bool = False) -> dict:
    """Devuelve {'carpetas': {...}, 'no_leidos': n} con caché corta."""
    if not resend_client.is_configured():
        return _base_vacia()
    key = _cache_key()
    if not forzar:
        cached = cache.get(key)
        if cached is not None:
            return cached
    data = _base_vacia()
    try:
        client = resend_client.client()
        for folder in CARPETAS_REMOTAS:
            try:
                payload = client.list_threads(folder=folder, limit=100)
            except Exception:  # noqa: BLE001
                continue
            threads = payload.get("data", []) or []
            data["carpetas"][folder] = sum(
                int(thread.get("email_count") or 1) for thread in threads
            )
            if folder == "inbox":
                data["no_leidos"] = _contar_no_leidos_inbox(client, threads)
    except Exception:  # noqa: BLE001
        return _base_vacia()
    cache.set(key, data, CACHE_SECONDS)
    return data


def contar_carpetas() -> dict[str, int]:
    data = cargar()
    counts = dict(data["carpetas"])
    counts["borradores"] = BorradorCorreo.objects.count()
    return counts


def contar_no_leidos() -> int:
    return int(cargar().get("no_leidos") or 0)


def invalidar() -> None:
    cache.delete(_cache_key())
