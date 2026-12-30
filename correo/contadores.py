"""Contadores de carpetas y correos sin leer (Resend + borradores locales)."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from . import resend_client
from .models import BorradorCorreo, ContadorCache, CorreoOculto

CACHE_SECONDS = 45
CARPETAS_REMOTAS = ("inbox", "sent", "archive", "spam", "trash")


def _cache_key() -> str:
    return f"correo:contadores:{settings.RESEND_INBOX_ID}"


def _leer_cache(key: str):
    try:
        row = ContadorCache.objects.filter(clave=key).first()
    except Exception:  # noqa: BLE001
        return None
    if not row:
        return None
    if timezone.now() - row.actualizado >= timedelta(seconds=CACHE_SECONDS):
        return None
    return row.datos


def _guardar_cache(key: str, data: dict) -> None:
    try:
        ContadorCache.objects.update_or_create(clave=key, defaults={"datos": data})
    except Exception:  # noqa: BLE001
        pass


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
        cached = _leer_cache(key)
        if cached is not None:
            return cached
    data = _base_vacia()
    try:
        ocultos_papelera = set(
            CorreoOculto.objects.filter(oculto=True).values_list(
                "thread_id", flat=True
            )
        )
        client = resend_client.client()
        for folder in CARPETAS_REMOTAS:
            try:
                payload = client.list_threads(folder=folder, limit=100)
            except Exception:  # noqa: BLE001
                continue
            threads = payload.get("data", []) or []
            if folder == "trash" and ocultos_papelera:
                threads = [
                    thread
                    for thread in threads
                    if thread.get("id") not in ocultos_papelera
                ]
            data["carpetas"][folder] = sum(
                int(thread.get("email_count") or 1) for thread in threads
            )
            if folder == "inbox":
                data["no_leidos"] = _contar_no_leidos_inbox(client, threads)
    except Exception:  # noqa: BLE001
        return _base_vacia()
    _guardar_cache(key, data)
    return data


def contar_carpetas() -> dict[str, int]:
    data = cargar()
    counts = dict(data["carpetas"])
    counts["borradores"] = BorradorCorreo.objects.filter(oculto=False).count()
    return counts


def contar_no_leidos() -> int:
    return int(cargar().get("no_leidos") or 0)


def invalidar() -> None:
    try:
        ContadorCache.objects.filter(clave=_cache_key()).delete()
    except Exception:  # noqa: BLE001
        pass
