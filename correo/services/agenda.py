"""Servicios de contactos, tareas y calendario con transacciones y auditoría."""

from __future__ import annotations

from datetime import datetime, timedelta
from email.utils import parseaddr

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils import timezone

from .. import analysis, mime
from ..models import Contacto, EventoCalendario, Tarea
from . import auditoria
from .validacion import normalizar_email


def guardar_remitente(post_data) -> tuple[Contacto | None, bool, str]:
    """Convierte el remitente de un correo en contacto sin duplicarlo."""
    nombre, email_addr = parseaddr(post_data.get("remitente") or "")
    if not email_addr:
        email_addr = (post_data.get("email") or "").strip()
    email_norm = normalizar_email(email_addr)
    try:
        validate_email(email_norm)
    except ValidationError:
        return None, False, "El remitente no tiene un correo válido."
    created = False
    try:
        with transaction.atomic():
            contacto, created = Contacto.objects.get_or_create(
                email=email_norm,
                defaults={
                    "nombre": (nombre or email_norm)[:120],
                    "email": email_norm,
                },
            )
    except IntegrityError:
        contacto = Contacto.objects.get(email=email_norm)
        created = False
    if created:
        auditoria.registrar(
            None,
            accion="contacto.crear",
            objeto_tipo="Contacto",
            objeto_id=contacto.pk,
            resumen=contacto.nombre,
        )
    return contacto, created, ""


def eliminar_contacto(contacto: Contacto, actor=None) -> None:
    pk = contacto.pk
    nombre = contacto.nombre
    with transaction.atomic():
        bloqueado = Contacto.objects.select_for_update().filter(pk=pk).first()
        if bloqueado is None:
            return
        bloqueado.delete()
    auditoria.registrar(
        actor,
        accion="contacto.eliminar",
        objeto_tipo="Contacto",
        objeto_id=pk,
        resumen=nombre,
    )


def alternar_tarea(tarea: Tarea, actor=None) -> Tarea | None:
    with transaction.atomic():
        bloqueada = (
            Tarea.objects.select_for_update().filter(pk=tarea.pk).first()
        )
        if bloqueada is None:
            return None
        bloqueada.completada = not bloqueada.completada
        bloqueada.save()
    auditoria.registrar(
        actor,
        accion="tarea.alternar",
        objeto_tipo="Tarea",
        objeto_id=bloqueada.pk,
        resumen=bloqueada.titulo,
        metadatos={"completada": bloqueada.completada},
    )
    return bloqueada


def eliminar_tarea(tarea: Tarea, actor=None) -> None:
    pk = tarea.pk
    titulo = tarea.titulo
    with transaction.atomic():
        bloqueada = Tarea.objects.select_for_update().filter(pk=pk).first()
        if bloqueada is None:
            return
        bloqueada.delete()
    auditoria.registrar(
        actor,
        accion="tarea.eliminar",
        objeto_tipo="Tarea",
        objeto_id=pk,
        resumen=titulo,
    )


def eliminar_evento(evento: EventoCalendario, actor=None) -> None:
    pk = evento.pk
    titulo = evento.titulo
    with transaction.atomic():
        bloqueado = (
            EventoCalendario.objects.select_for_update().filter(pk=pk).first()
        )
        if bloqueado is None:
            return
        bloqueado.delete()
    auditoria.registrar(
        actor,
        accion="evento.eliminar",
        objeto_tipo="EventoCalendario",
        objeto_id=pk,
        resumen=titulo,
    )


def importar_eventos_ics(adjunto, actor=None) -> int:
    """Analiza un adjunto .ics e importa sus eventos al calendario."""
    data = analysis.analizar_adjunto(adjunto)
    eventos = data.get("eventos_ics") or []
    if not eventos:
        return 0
    creados = 0
    with transaction.atomic():
        for item in eventos:
            try:
                inicio = datetime.fromisoformat(item["inicio"])
                fin = datetime.fromisoformat(item["fin"]) if item.get("fin") else None
            except Exception:  # noqa: BLE001
                continue
            if timezone.is_naive(inicio):
                inicio = timezone.make_aware(inicio, timezone.get_current_timezone())
            if fin and timezone.is_naive(fin):
                fin = timezone.make_aware(fin, timezone.get_current_timezone())
            EventoCalendario.objects.create(
                titulo=item.get("titulo") or "Evento importado",
                descripcion=item.get("descripcion") or "",
                ubicacion=item.get("ubicacion") or "",
                inicio=inicio,
                fin=fin,
                todo_el_dia=bool(item.get("todo_el_dia")),
                hilo_asunto=f"Importado de {adjunto.nombre}"[:255],
            )
            creados += 1
    auditoria.registrar(
        actor,
        accion="evento.importar",
        objeto_tipo="AdjuntoEntrante",
        objeto_id=adjunto.pk,
        resumen=f"{creados} evento(s) desde {adjunto.nombre}",
        metadatos={"creados": creados},
    )
    return creados


def generar_ics(evento: EventoCalendario) -> tuple[bytes, str]:
    """Genera el archivo iCalendar de un evento."""
    from icalendar import Calendar as ICalendar
    from icalendar import Event as IEvent

    cal = ICalendar()
    cal.add("prodid", "-//Javier Henao//Panel privado//ES")
    cal.add("version", "2.0")
    vevent = IEvent()
    vevent.add("uid", f"evento-{evento.pk}@javierhenao.com")
    vevent.add("summary", evento.titulo)
    vevent.add("dtstart", evento.inicio)
    vevent.add("dtend", evento.fin or evento.inicio + timedelta(hours=1))
    vevent.add("dtstamp", timezone.now())
    if evento.descripcion:
        vevent.add("description", evento.descripcion)
    if evento.ubicacion:
        vevent.add("location", evento.ubicacion)
    cal.add_component(vevent)
    filename = mime.safe_filename(f"evento-{evento.pk}.ics", "evento.ics")
    return cal.to_ical(), filename
