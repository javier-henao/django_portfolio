"""Servicios de adjuntos entrantes (auditoría de descargas)."""

from __future__ import annotations

from . import auditoria


def registrar_descarga(adjunto, actor=None) -> None:
    auditoria.registrar(
        actor,
        accion="correo.adjunto.descargar",
        objeto_tipo="AdjuntoEntrante",
        objeto_id=adjunto.pk,
        resumen=adjunto.nombre,
        metadatos={
            "mensaje_id": adjunto.mensaje_id,
            "content_type": adjunto.content_type,
            "tamano": adjunto.tamano,
        },
    )
