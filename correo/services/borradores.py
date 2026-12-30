"""Borradores locales del compositor: guardado atómico, adjuntos y descarte."""

from __future__ import annotations

import base64
import mimetypes
import os
import uuid

from django.db import transaction
from django.utils import timezone

from .. import analysis, mime
from ..models import AdjuntoBorrador, BorradorCorreo
from . import auditoria
from .validacion import valores_lista, verdadero

LIMITE_ADJUNTOS = 25 * 1024 * 1024


def lectura_solicitada(post_data) -> bool:
    return verdadero(post_data.get("solicitar_lectura"))


def incluir_firma(post_data) -> bool:
    return verdadero(post_data.get("incluir_firma"))


def eliminar_archivo_privado(rel: str) -> None:
    if not rel:
        return
    try:
        path = mime.safe_join(rel)
        if path.is_file():
            path.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass


def adjuntos_borrador(borrador, quitar_ids=None):
    """Lee los adjuntos de un borrador para reenviarlos como base64."""
    quitar = {int(x) for x in (quitar_ids or []) if str(x).isdigit()}
    resultado = []
    total = 0
    if borrador is None:
        return resultado, total
    for adj in borrador.adjuntos.exclude(pk__in=quitar):
        if not adj.ruta:
            continue
        try:
            data = mime.safe_join(adj.ruta).read_bytes()
        except Exception:  # noqa: BLE001
            continue
        total += len(data)
        resultado.append(
            {
                "filename": adj.nombre,
                "content": base64.b64encode(data).decode("ascii"),
                "content_type": adj.content_type or "application/octet-stream",
            }
        )
    return resultado, total


def eliminar_borrador(borrador) -> None:
    """Borra un borrador y sus archivos de forma atómica.

    Primero elimina las filas dentro de una transacción y solo después los
    archivos: si la base falla, los adjuntos siguen disponibles.
    """
    if borrador is None:
        return
    with transaction.atomic():
        bloqueado = (
            BorradorCorreo.objects.select_for_update()
            .filter(pk=borrador.pk)
            .first()
        )
        if bloqueado is None:
            return
        rutas = [adj.ruta for adj in bloqueado.adjuntos.all() if adj.ruta]
        bloqueado.delete()
    for ruta in rutas:
        eliminar_archivo_privado(ruta)


def fijar_oculto_borrador(borrador, oculto: bool, actor=None, origen="panel"):
    """Marca un borrador como oculto o lo reactiva sin borrar sus datos.

    Un borrador oculto desaparece de la carpeta Borradores y de su contador,
    pero conserva texto, metadatos y adjuntos en disco para poder reactivarlo
    desde el admin.
    """
    with transaction.atomic():
        bloqueado = (
            BorradorCorreo.objects.select_for_update()
            .filter(pk=borrador.pk)
            .first()
        )
        if bloqueado is None:
            return None
        cambio = bool(bloqueado.oculto) != bool(oculto)
        if cambio:
            bloqueado.oculto = bool(oculto)
            bloqueado.oculto_en = timezone.now() if oculto else None
            bloqueado.save(update_fields=["oculto", "oculto_en", "actualizado"])
    if cambio:
        auditoria.registrar(
            actor,
            accion=(
                "correo.borrador.ocultar"
                if oculto
                else "correo.borrador.reactivar"
            ),
            objeto_tipo="BorradorCorreo",
            objeto_id=bloqueado.pk,
            resumen=(bloqueado.asunto or bloqueado.to_texto or f"Borrador #{bloqueado.pk}")[:255],
            metadatos={"origen": origen},
        )
    return bloqueado


def ocultar_borrador(borrador, actor=None, origen="panel"):
    return fijar_oculto_borrador(borrador, True, actor=actor, origen=origen)


def reactivar_borrador(borrador, actor=None, origen="admin"):
    return fijar_oculto_borrador(borrador, False, actor=actor, origen=origen)


def descartar_borrador(borrador, actor=None) -> None:
    """Descarte explícito del usuario, con evento de auditoría."""
    if borrador is None:
        return
    resumen = (borrador.asunto or borrador.to_texto or f"Borrador #{borrador.pk}")[:255]
    borrador_id = borrador.pk
    eliminar_borrador(borrador)
    auditoria.registrar(
        actor,
        accion="correo.borrador.descartar",
        objeto_tipo="BorradorCorreo",
        objeto_id=borrador_id,
        resumen=resumen,
    )


def _guardar_borrador_local(
    post_data, archivos, modo, thread_id, email_id
) -> tuple[BorradorCorreo | None, str, bool]:
    """Implementación transaccional de ``guardar_borrador_local``."""
    draft_raw = (post_data.get("draft_id") or "").strip()
    borrador = None
    if draft_raw.isdigit():
        borrador = BorradorCorreo.objects.filter(
            pk=int(draft_raw), oculto=False
        ).first()
        if borrador is None and BorradorCorreo.objects.filter(
            pk=int(draft_raw), oculto=True
        ).exists():
            return (
                None,
                "Este borrador está oculto. Reactívalo desde el admin para editarlo.",
                False,
            )
    if borrador is None:
        borrador = BorradorCorreo(
            modo=modo if modo in {"nuevo", "responder", "reenviar"} else "nuevo",
            thread_id=(thread_id or "")[:80],
            email_id=(email_id or "")[:80],
        )

    to_texto = post_data.get("to", "").strip()[:2000]
    cc_texto = post_data.get("cc", "").strip()[:2000]
    bcc_texto = post_data.get("bcc", "").strip()[:2000]
    asunto = post_data.get("subject", "").strip()[:300]
    html_raw = post_data.get("html", "")
    text_raw = post_data.get("text", "")
    cv_es = verdadero(post_data.get("cv_es"))
    cv_en = verdadero(post_data.get("cv_en"))
    incluir = incluir_firma(post_data)
    solicitar = lectura_solicitada(post_data)
    archivos = [f for f in (archivos or []) if f.size > 0]

    if borrador.pk is None and not any(
        [
            to_texto,
            cc_texto,
            bcc_texto,
            asunto,
            html_raw.strip(),
            text_raw.strip(),
            archivos,
            cv_es,
            cv_en,
            solicitar,
        ]
    ):
        return None, "", True

    quitar_ids = [
        int(x) for x in valores_lista(post_data, "quitar_adjuntos") if str(x).isdigit()
    ]
    existentes_total = 0
    if borrador.pk is not None:
        existentes_total = sum(
            borrador.adjuntos.exclude(pk__in=quitar_ids).values_list("tamano", flat=True)
        )
    total_nuevo = sum(f.size for f in archivos)
    if existentes_total + total_nuevo > LIMITE_ADJUNTOS:
        return None, "Los adjuntos superan el límite total de 25 MB.", False

    nuevos = []
    for uploaded in archivos:
        nombre = mime.safe_filename(uploaded.name)
        ext = os.path.splitext(nombre)[1].lower().lstrip(".")
        if ext in analysis.EXTENSIONES_PELIGROSAS:
            return (
                None,
                f"Por seguridad no se permite adjuntar «.{ext}» ({nombre}).",
                False,
            )
        data = uploaded.read()
        content_type = (
            getattr(uploaded, "content_type", "")
            or mimetypes.guess_type(nombre)[0]
            or "application/octet-stream"
        )
        nuevos.append((nombre, content_type, data))

    # Escribir los archivos nuevos en una carpeta propia antes de la
    # transacción; si la base falla se limpian para no dejar huérfanos.
    folder = f"drafts/{uuid.uuid4().hex}"
    escritos = []
    for index, (nombre, content_type, data) in enumerate(nuevos, start=1):
        rel = f"{folder}/{index:02d}_{nombre}"
        try:
            target = mime.safe_join(rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except Exception:  # noqa: BLE001
            continue
        escritos.append((rel, nombre, content_type, data))

    rutas_a_borrar = []
    try:
        with transaction.atomic():
            if borrador.pk is not None:
                bloqueado = (
                    BorradorCorreo.objects.select_for_update()
                    .filter(pk=borrador.pk)
                    .first()
                )
                if bloqueado is not None:
                    borrador = bloqueado
            borrador.to_texto = to_texto
            borrador.cc_texto = cc_texto
            borrador.bcc_texto = bcc_texto
            borrador.asunto = asunto
            borrador.html = html_raw
            borrador.text = text_raw
            borrador.cv_es = cv_es
            borrador.cv_en = cv_en
            borrador.incluir_firma = incluir
            borrador.solicitar_lectura = solicitar
            borrador.save()

            if borrador.pk is not None:
                a_quitar = list(borrador.adjuntos.filter(pk__in=quitar_ids))
                for adj in a_quitar:
                    if adj.ruta:
                        rutas_a_borrar.append(adj.ruta)
                    adj.delete()

            for rel, nombre, content_type, data in escritos:
                AdjuntoBorrador.objects.create(
                    borrador=borrador,
                    nombre=nombre,
                    content_type=content_type[:160],
                    tamano=len(data),
                    ruta=rel,
                )
    except Exception:
        for rel, _nombre, _content_type, _data in escritos:
            eliminar_archivo_privado(rel)
        raise

    for ruta in rutas_a_borrar:
        eliminar_archivo_privado(ruta)
    return borrador, "", False


def guardar_borrador_local(
    *, post_data, archivos, modo, thread_id="", email_id=""
) -> tuple[BorradorCorreo | None, str, bool]:
    """Guarda un borrador local aunque esté incompleto.

    Devuelve ``(borrador, error, skipped)``. ``skipped`` es True cuando el
    compositor está completamente vacío y no hay nada que guardar.
    """
    return _guardar_borrador_local(post_data, archivos, modo, thread_id, email_id)
