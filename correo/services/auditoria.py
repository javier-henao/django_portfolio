"""Registro de auditoría inmutable para acciones sensibles del panel."""

from __future__ import annotations

import logging

from ..models import Auditoria

logger = logging.getLogger(__name__)


def registrar(
    actor=None,
    *,
    accion: str,
    objeto_tipo: str,
    objeto_id="",
    resumen: str = "",
    metadatos: dict | None = None,
):
    """Crea un evento de auditoría sin interrumpir la operación principal.

    Los metadatos deben ser datos mínimos y sin secretos ni cuerpos completos
    de correos. Si el registro falla se deja constancia en el log.
    """
    actor_obj = None
    if actor is not None and getattr(actor, "is_authenticated", False):
        actor_obj = actor
    try:
        return Auditoria.objects.create(
            actor=actor_obj,
            accion=accion[:80],
            objeto_tipo=objeto_tipo[:80],
            objeto_id=str(objeto_id)[:80],
            resumen=(resumen or "")[:255],
            metadatos=metadatos or {},
        )
    except Exception:  # noqa: BLE001 - la auditoría no debe tumbar la acción
        logger.exception("No se pudo guardar el evento de auditoría %s", accion)
        return None
