"""Acciones sobre hilos y etiquetas del Inbox de Resend."""

from __future__ import annotations

import re

from django.utils import timezone

from .. import contadores, tracking
from ..resend_client import ResendError
from . import auditoria

CARPETAS_ACCION = {
    "archivar": "archive",
    "spam": "spam",
    "papelera": "trash",
    "recibidos": "inbox",
}


def mover_hilo(client, thread_id: str, accion: str, actor=None) -> str | None:
    """Mueve un hilo a otra carpeta y registra la acción."""
    folder = CARPETAS_ACCION.get(accion)
    if not folder:
        return None
    client.update_thread(thread_id, folder=folder)
    contadores.invalidar()
    auditoria.registrar(
        actor,
        accion="correo.hilo.mover",
        objeto_tipo="HiloCorreo",
        objeto_id=thread_id,
        resumen=f"Movido a {folder}",
        metadatos={"carpeta": folder},
    )
    return folder


def cambiar_leido(client, thread_id: str, leido: bool) -> None:
    client.update_thread(thread_id, read=leido)
    contadores.invalidar()


def actualizar_etiquetas(client, thread_id: str, label_ids, actor=None) -> None:
    ids = [str(x) for x in (label_ids or []) if str(x).strip()]
    client.set_thread_labels(thread_id, ids)
    auditoria.registrar(
        actor,
        accion="correo.hilo.etiquetar",
        objeto_tipo="HiloCorreo",
        objeto_id=thread_id,
        resumen=f"{len(ids)} etiqueta(s)",
        metadatos={"etiquetas": ids},
    )


def marcar_leido_al_abrir(client, thread_id: str, thread: dict, raw_emails, actor=None) -> dict:
    """Si el hilo no estaba leído, lo marca en Resend y registra el evento."""
    if thread.get("read"):
        return thread
    try:
        client.update_thread(thread_id, read=True)
        thread["read"] = True
        contadores.invalidar()
        ahora_lectura = timezone.now()
        for item in raw_emails or []:
            if (item.get("direction") or "") == "inbound" and not item.get("read"):
                tracking.registrar_evento(
                    tipo="leido_panel",
                    direccion="recibido",
                    ocurrido=ahora_lectura,
                    detalle="Abierto en el panel",
                    origen="panel",
                    externo_id=f"leido:{item.get('id')}",
                    thread_id=thread_id,
                    resend_email_id=item.get("id") or "",
                    message_id=item.get("message_id") or "",
                )
    except ResendError:
        pass
    return thread


def crear_etiqueta(client, nombre: str, color: str, actor=None) -> str:
    """Crea una etiqueta si el nombre es válido. Devuelve un error o ''."""
    nombre = (nombre or "").strip()[:60]
    if not re.match(r"^#[0-9a-fA-F]{6}$", color or ""):
        color = "#E39A4C"
    if not nombre:
        return "Escribe un nombre para la etiqueta."
    etiqueta = client.create_label(nombre, color)
    auditoria.registrar(
        actor,
        accion="correo.etiqueta.crear",
        objeto_tipo="EtiquetaCorreo",
        objeto_id=(etiqueta or {}).get("id", ""),
        resumen=nombre,
        metadatos={"color": color},
    )
    return ""


def eliminar_etiqueta(client, label_id: str, actor=None) -> None:
    if not label_id:
        return
    client.delete_label(label_id)
    auditoria.registrar(
        actor,
        accion="correo.etiqueta.eliminar",
        objeto_tipo="EtiquetaCorreo",
        objeto_id=label_id,
        resumen="Etiqueta eliminada",
    )
