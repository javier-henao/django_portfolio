"""Servicio de firma editable de correo."""

from __future__ import annotations

from ..models import FirmaCorreo
from . import auditoria
from .validacion import verdadero


def contexto_firma() -> dict:
    """Contexto para el compositor y el diálogo de edición de firma."""
    firma = FirmaCorreo.load()
    enlaces = firma.enlaces_validos()
    enlaces = (enlaces + [{"texto": "", "url": ""}] * 5)[:5]
    return {
        "firma": firma,
        "firma_links": enlaces,
        "firma_preview_html": firma.render_html(absolute=False),
    }


def actualizar_firma(post_data, actor=None):
    """Valida y (salvo vista previa) guarda la firma.

    Devuelve ``(firma, errores, guardado)``. La vista previa no persiste ni
    audita; el guardado registra un evento de auditoría.
    """
    firma = FirmaCorreo.load()
    errores = []
    linea1 = post_data.get("linea1", "").strip()[:200]
    linea2 = post_data.get("linea2", "").strip()[:200]
    enlaces = []
    for i in range(1, 6):
        texto = post_data.get(f"enlace{i}_texto", "").strip()[:80]
        url = post_data.get(f"enlace{i}_url", "").strip()
        if not texto and not url:
            continue
        if not texto or not url:
            errores.append(f"Enlace {i}: completa texto y URL.")
            continue
        if not url.startswith(("https://", "http://", "mailto:")):
            errores.append(f"Enlace {i}: usa http://, https:// o mailto:.")
            continue
        enlaces.append({"texto": texto, "url": url[:500]})
    if errores:
        return firma, errores, False

    firma.linea1 = linea1
    firma.linea2 = linea2
    firma.enlaces = enlaces
    firma.icono_linkedin = verdadero(post_data.get("icono_linkedin"))
    firma.icono_github = verdadero(post_data.get("icono_github"))
    firma.icono_web = verdadero(post_data.get("icono_web"))
    firma.icono_email = verdadero(post_data.get("icono_email"))
    firma.icono_whatsapp = verdadero(post_data.get("icono_whatsapp"))
    accion = post_data.get("accion", "guardar")
    guardado = accion != "preview"
    if guardado:
        firma.save()
        auditoria.registrar(
            actor,
            accion="correo.firma.actualizar",
            objeto_tipo="FirmaCorreo",
            objeto_id=firma.pk,
            resumen="Firma de correo actualizada",
            metadatos={"enlaces": len(enlaces)},
        )
    return firma, errores, guardado
