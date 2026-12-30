"""Ocultar hilos de la papelera sin borrarlos (reactivables desde el admin)."""

from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import contadores
from ..models import CorreoOculto
from . import auditoria


def ids_hilos_ocultos() -> set[str]:
    """IDs de hilos de la papelera marcados como ocultos en el panel."""
    return set(
        CorreoOculto.objects.filter(oculto=True).values_list("thread_id", flat=True)
    )


def contar_hilos_ocultos() -> int:
    return CorreoOculto.objects.filter(oculto=True).count()


def es_hilo_oculto(thread_id: str) -> bool:
    return CorreoOculto.objects.filter(thread_id=thread_id, oculto=True).exists()


def ocultar_hilo(
    thread_id: str,
    *,
    asunto: str = "",
    remitente: str = "",
    actor=None,
    origen: str = "panel",
) -> CorreoOculto:
    """Oculta un hilo de la papelera en el panel; no lo borra de Resend."""
    asunto = (asunto or "").strip()[:300]
    remitente = (remitente or "").strip()[:320]
    with transaction.atomic():
        registro = (
            CorreoOculto.objects.select_for_update()
            .filter(thread_id=thread_id)
            .first()
        )
        creado = False
        if registro is None:
            try:
                with transaction.atomic():
                    registro = CorreoOculto.objects.create(
                        thread_id=thread_id,
                        asunto=asunto,
                        remitente=remitente,
                        oculto=True,
                        oculto_en=timezone.now(),
                    )
                    creado = True
            except IntegrityError:
                registro = CorreoOculto.objects.select_for_update().get(
                    thread_id=thread_id
                )
        cambio = creado or not registro.oculto
        if asunto and registro.asunto != asunto:
            registro.asunto = asunto
        if remitente and registro.remitente != remitente:
            registro.remitente = remitente
        if cambio:
            registro.oculto = True
            registro.oculto_en = timezone.now()
            registro.reactivado_en = None
        registro.save()
    contadores.invalidar()
    if cambio:
        auditoria.registrar(
            actor,
            accion="correo.papelera.ocultar",
            objeto_tipo="HiloCorreo",
            objeto_id=thread_id,
            resumen=(asunto or thread_id)[:255],
            metadatos={"origen": origen},
        )
    return registro


def reactivar_correo_oculto(registro: CorreoOculto, actor=None, origen="admin"):
    """Vuelve a mostrar en la papelera un hilo oculto (lo usa el admin)."""
    with transaction.atomic():
        bloqueado = (
            CorreoOculto.objects.select_for_update().filter(pk=registro.pk).first()
        )
        if bloqueado is None:
            return None
        cambio = bloqueado.oculto
        if cambio:
            bloqueado.oculto = False
            bloqueado.oculto_en = None
            bloqueado.reactivado_en = timezone.now()
            bloqueado.save()
    if not bloqueado:
        return None
    if cambio:
        contadores.invalidar()
        auditoria.registrar(
            actor,
            accion="correo.papelera.reactivar",
            objeto_tipo="HiloCorreo",
            objeto_id=bloqueado.thread_id,
            resumen=(bloqueado.asunto or bloqueado.thread_id)[:255],
            metadatos={"origen": origen},
        )
    return bloqueado
