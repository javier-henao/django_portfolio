"""Vistas del panel privado de correo, agenda, contactos y tareas."""

from __future__ import annotations

import base64
import calendar as pycalendar
import hashlib
import hmac
import html as html_lib
import ipaddress
import json
import mimetypes
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from email.utils import parseaddr
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import F, Q
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseBadRequest,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from portfolio.context_processors import DEFAULT_CV_EN, DEFAULT_CV_ES
from portfolio.models import Profile

from . import analysis, contadores, mime, quota, resend_client, sanitize, tracking
from .forms import ContactoForm, EventoForm, TareaForm
from .models import (
    AdjuntoBorrador,
    AdjuntoEntrante,
    BorradorCorreo,
    Contacto,
    EnvioCorreo,
    EventoCalendario,
    EventoCorreo,
    EventoCuota,
    EventoWebhook,
    FirmaCorreo,
    MensajeEntrante,
    Tarea,
)
from .resend_client import ResendError

CARPETAS = [
    ("inbox", "Recibidos"),
    ("borradores", "Borradores"),
    ("sent", "Enviados"),
    ("archive", "Archivo"),
    ("spam", "Spam"),
    ("trash", "Papelera"),
]
CARPETAS_CLAVE = {clave for clave, _ in CARPETAS}


def _menu_carpetas():
    counts = contadores.contar_carpetas()
    return [
        {"clave": clave, "nombre": nombre, "count": counts.get(clave, 0)}
        for clave, nombre in CARPETAS
    ]


# ---------------------------------------------------------------------------
# Acceso privado
# ---------------------------------------------------------------------------


def superuser_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = reverse("correo:login")
            next_url = urllib.parse.quote(request.get_full_path(), safe="/")
            return redirect(f"{login_url}?next={next_url}")
        if not request.user.is_superuser:
            return HttpResponseForbidden(
                "Este panel está reservado para el superusuario."
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def axes_lockout(request, response, credentials=None, *args, **kwargs):
    cooldown = settings.AXES_COOLOFF_TIME
    minutes = int(cooldown.total_seconds() // 60) if cooldown else None
    if request.path.startswith("/admin/"):
        mensaje = "Demasiados intentos fallidos."
        if minutes:
            mensaje += f" Vuelve a intentarlo en {minutes} minutos."
        rendered = HttpResponse(
            f"<!DOCTYPE html><html lang='es'><meta charset='utf-8'><title>Acceso bloqueado</title>"
            f"<body><h1>Acceso bloqueado</h1><p>{mensaje}</p></body></html>",
            status=settings.AXES_HTTP_RESPONSE_CODE,
            content_type="text/html; charset=utf-8",
        )
    else:
        rendered = render(
            request,
            "correo/login.html",
            {
                "form": AuthenticationForm(),
                "bloqueado": True,
                "minutos_bloqueo": minutes,
            },
            status=settings.AXES_HTTP_RESPONSE_CODE,
        )
    if cooldown:
        rendered["Retry-After"] = str(int(cooldown.total_seconds()))
    return rendered


class PanelLoginView(LoginView):
    template_name = "correo/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        target = self.get_redirect_url()
        if (
            target
            and target.startswith("/panel/")
            and url_has_allowed_host_and_scheme(
                target, {self.request.get_host()}, require_https=self.request.is_secure()
            )
        ):
            return target
        return reverse("correo:hoy")

    def form_valid(self, form):
        user = form.get_user()
        if not user.is_superuser:
            form.add_error(None, "Esta cuenta no tiene acceso al panel privado.")
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["panel_login"] = True
        return ctx


@require_POST
def logout_view(request):
    motivo = request.POST.get("motivo", "")
    auth_logout(request)
    if motivo == "inactividad":
        return redirect(f"{reverse('correo:login')}?expirado=1")
    return redirect("correo:login")


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _panel(request, template, active, **extra):
    ctx = {
        "panel_active": active,
        "panel_address": settings.RESEND_INBOX_ADDRESS,
    }
    ctx.update(extra)
    return render(request, template, ctx)


def _faltan_config() -> list[str]:
    missing = []
    if not settings.RESEND_INBOX_API_KEY:
        missing.append("RESEND_INBOX_API_KEY")
    if not settings.RESEND_INBOX_ID:
        missing.append("RESEND_INBOX_ID")
    return missing


def _config_pendiente(request, active="correo", faltan=None):
    return _panel(
        request,
        "correo/config_pendiente.html",
        active,
        faltan=faltan if faltan is not None else _faltan_config(),
    )


def _next_url(request, default):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and target.startswith("/") and url_has_allowed_host_and_scheme(
        target, {request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return default


def _parse_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, dt_timezone.utc)
    return dt


def _fmt_dt(value) -> str:
    dt = _parse_dt(value)
    if not dt:
        return value or ""
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M")


EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$"
)


def _parse_addresses(raw: str) -> list[str]:
    items = []
    for chunk in re.split(r"[;,]\s*", raw or ""):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "<" in chunk or ">" in chunk:
            match = re.match(r"^([^<>]*)<([^<>]+)>$", chunk)
            if not match:
                raise ValueError(f"Correo inválido: {chunk}")
            name = match.group(1).strip()
            addr = match.group(2).strip()
            if any(ch in chunk for ch in "\r\n"):
                raise ValueError(f"Correo inválido: {chunk}")
        else:
            if any(ch.isspace() for ch in chunk):
                raise ValueError(f"Correo inválido: {chunk}")
            name = ""
            addr = chunk
        if (
            not addr
            or any(ch.isspace() for ch in addr)
            or ".." in addr
            or addr.startswith(".")
            or addr.split("@", 1)[0].endswith(".")
            or not EMAIL_RE.fullmatch(addr)
        ):
            raise ValueError(f"Correo inválido: {chunk}")
        try:
            validate_email(addr)
        except ValidationError as exc:
            raise ValueError(f"Correo inválido: {chunk}") from exc
        items.append(f"{name} <{addr}>" if name else addr)
    return items


def _formatear_fecha_hora(value) -> str:
    if not value:
        return ""
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M")


def _color_seguro(value: str) -> str:
    value = (value or "").strip()
    return value if re.match(r"^#[0-9a-fA-F]{6}$", value) else "#E39A4C"


def _labels_seguras(labels):
    safe = []
    for label in labels or []:
        item = dict(label)
        item["color"] = _color_seguro(item.get("color", ""))
        safe.append(item)
    return safe


# ---------------------------------------------------------------------------
# Inicio "Hoy"
# ---------------------------------------------------------------------------


@superuser_required
def hoy(request):
    hoy_local = timezone.localdate()
    tareas_pendientes = list(
        Tarea.objects.filter(completada=False)
        .select_related("contacto")
        .order_by(F("vence").asc(nulls_last=True), "-creado")[:8]
    )
    eventos = list(
        EventoCalendario.objects.filter(
            inicio__gte=timezone.now() - timedelta(hours=12)
        )
        .select_related("contacto")
        .order_by("inicio")[:5]
    )
    for evento in eventos:
        evento.inicio_local = _formatear_fecha_hora(evento.inicio)
    threads = []
    mail_error = ""
    client = resend_client.client()
    if client.configured:
        try:
            threads = client.list_threads(folder="inbox", limit=6).get("data", [])
        except ResendError as exc:
            mail_error = exc.message
    for thread in threads:
        thread["recibido_texto"] = _fmt_dt(thread.get("received_at"))
    return _panel(
        request,
        "correo/hoy.html",
        "hoy",
        hoy_local=hoy_local,
        tareas_pendientes=tareas_pendientes,
        eventos=eventos,
        threads=threads,
        mail_configurado=client.configured,
        mail_error=mail_error,
        hay_correo_no_leido=any(not t.get("read") for t in threads),
    )


# ---------------------------------------------------------------------------
# Bandeja e hilo
# ---------------------------------------------------------------------------


@superuser_required
def bandeja(request):
    carpeta = request.GET.get("carpeta", "inbox")
    if carpeta not in CARPETAS_CLAVE:
        carpeta = "inbox"
    etiqueta = request.GET.get("etiqueta", "").strip()
    q = request.GET.get("q", "").strip()
    sin_leer = request.GET.get("sin_leer") == "1"
    if carpeta == "borradores":
        qs = BorradorCorreo.objects.prefetch_related("adjuntos").all()
        if q:
            qs = qs.filter(
                Q(asunto__icontains=q) | Q(to_texto__icontains=q) | Q(html__icontains=q)
            )
        borradores = list(qs)
        for borrador in borradores:
            borrador.actualizado_texto = _fmt_dt(borrador.actualizado)
        return _panel(
            request,
            "correo/correo_lista.html",
            "correo",
            threads=[],
            borradores=borradores,
            es_borradores=True,
            labels=[],
            carpeta=carpeta,
            etiqueta="",
            q=q,
            sin_leer=False,
            error="",
            carpetas=CARPETAS,
            carpetas_menu=_menu_carpetas(),
        )
    client = resend_client.client()
    if not client.configured:
        return _config_pendiente(request)
    error = ""
    threads = []
    labels = []
    carpetas_menu = _menu_carpetas()
    try:
        labels = _labels_seguras(client.list_labels().get("data", []))
        if q:
            payload = client.search_threads(
                query=q,
                folder=carpeta,
                label=etiqueta,
                read=False if sin_leer else None,
                limit=50,
            )
        else:
            payload = client.list_threads(
                folder=carpeta,
                label=etiqueta,
                read=False if sin_leer else None,
                limit=50,
            )
        threads = payload.get("data", [])
    except ResendError as exc:
        error = exc.message
    for thread in threads:
        thread["recibido_texto"] = _fmt_dt(thread.get("received_at"))
        thread["labels"] = _labels_seguras(thread.get("labels"))
    return _panel(
        request,
        "correo/correo_lista.html",
        "correo",
        threads=threads,
        labels=labels,
        carpeta=carpeta,
        etiqueta=etiqueta,
        q=q,
        sin_leer=sin_leer,
        error=error,
        carpetas=CARPETAS,
        carpetas_menu=carpetas_menu,
        borradores=[],
        es_borradores=False,
    )


def _preparar_correos(thread_id, raw_emails):
    message_ids = [e.get("message_id") for e in raw_emails if e.get("message_id")]
    email_ids = [e.get("id") for e in raw_emails if e.get("id")]
    locales = {}
    if message_ids:
        for msg in (
            MensajeEntrante.objects.filter(message_id__in=message_ids)
            .prefetch_related("adjuntos")
            .order_by("creado")
        ):
            locales[msg.message_id] = msg

    envios_por_id = {}
    envios_por_msg = {}
    for envio in EnvioCorreo.objects.filter(resend_email_id__in=email_ids):
        envios_por_id[envio.resend_email_id] = envio
        if envio.message_id:
            envios_por_msg[envio.message_id] = envio
    if message_ids:
        for envio in EnvioCorreo.objects.filter(message_id__in=message_ids):
            envios_por_msg[envio.message_id] = envio

    condiciones = Q(thread_id=thread_id)
    if email_ids:
        condiciones |= Q(resend_email_id__in=email_ids)
    if message_ids:
        condiciones |= Q(message_id__in=message_ids)
    eventos_hilo = list(EventoCorreo.objects.filter(condiciones))

    prepared = []
    for email in raw_emails:
        html_body = sanitize.incoming_body_to_html(
            email.get("html") or "", email.get("text") or ""
        )
        bloqueadas = html_body.count("data-remote-src=")
        if email.get("html") and not html_body.strip():
            html_body = sanitize.incoming_body_to_html("", email.get("text") or "")
        local = locales.get(email.get("message_id") or "")
        locales_map = {}
        if local:
            for adj in local.adjuntos.all():
                locales_map.setdefault(adj.nombre, adj)
        adjuntos = []
        for att in email.get("attachments") or []:
            nombre = att.get("filename") or "adjunto"
            adj_local = locales_map.get(nombre) or locales_map.get(
                mime.safe_filename(nombre)
            )
            adjuntos.append(
                {
                    "id": att.get("id"),
                    "filename": nombre,
                    "size": analysis.tamano_legible(att.get("size") or 0),
                    "local": adj_local,
                }
            )
        from_raw = email.get("from") or ""
        from_name, from_email = parseaddr(from_raw)
        es_outbound = (email.get("direction") or "") == "outbound"
        envio = envios_por_id.get(email.get("id") or "") or envios_por_msg.get(
            email.get("message_id") or ""
        )
        eventos_email = []
        vistos_pk = set()
        for ev in eventos_hilo:
            coincide = False
            if envio and ev.envio_id == envio.pk:
                coincide = True
            elif ev.resend_email_id and ev.resend_email_id == email.get("id"):
                coincide = True
            elif (
                ev.message_id
                and ev.message_id == email.get("message_id")
                and ev.direccion == ("enviado" if es_outbound else "recibido")
            ):
                coincide = True
            if coincide and ev.pk not in vistos_pk:
                vistos_pk.add(ev.pk)
                eventos_email.append(ev)
        linea_tiempo = tracking.construir_linea_tiempo(
            email, raw_emails, eventos_email, envio
        )
        prepared.append(
            {
                "id": email.get("id"),
                "direction": email.get("direction") or "",
                "is_outbound": es_outbound,
                "envio": envio,
                "timeline": linea_tiempo,
                "estado_envio": envio.estado if envio else "",
                "from_raw": from_raw,
                "from_name": from_name or from_email or from_raw,
                "from_email": from_email,
                "to": email.get("to") or [],
                "cc": email.get("cc") or [],
                "reply_to": email.get("reply_to") or [],
                "subject": email.get("subject") or "",
                "html": html_body,
                "text": email.get("text") or "",
                "attachments": adjuntos,
                "imagenes_bloqueadas": bloqueadas,
                "received_at": _fmt_dt(email.get("received_at")),
                "read": email.get("read", True),
                "local": local,
            }
        )
    return prepared


@superuser_required
def hilo(request, thread_id):
    client = resend_client.client()
    if not client.configured:
        return _config_pendiente(request)

    if request.method == "POST":
        accion = request.POST.get("accion", "")
        try:
            if accion == "no_leido":
                client.update_thread(thread_id, read=False)
                messages.success(request, "Marcado como no leído.")
            elif accion == "leido":
                client.update_thread(thread_id, read=True)
            elif accion == "etiquetas":
                client.set_thread_labels(thread_id, request.POST.getlist("etiquetas"))
                messages.success(request, "Etiquetas actualizadas.")
            elif accion in {"archivar", "spam", "papelera", "recibidos"}:
                folder = {
                    "archivar": "archive",
                    "spam": "spam",
                    "papelera": "trash",
                    "recibidos": "inbox",
                }[accion]
                client.update_thread(thread_id, folder=folder)
                contadores.invalidar()
                messages.success(request, "Conversación movida.")
                return redirect(_next_url(request, reverse("correo:bandeja")))
            if accion in {"no_leido", "leido"}:
                contadores.invalidar()
        except ResendError as exc:
            messages.error(request, exc.message)
        return redirect("correo:hilo", thread_id=thread_id)

    error = ""
    thread = {}
    labels = []
    emails = []
    try:
        thread = client.get_thread(thread_id) or {}
        labels = _labels_seguras(client.list_labels().get("data", []))
        raw_emails = client.list_thread_emails(thread_id).get("data", [])
        if not thread.get("read"):
            try:
                client.update_thread(thread_id, read=True)
                thread["read"] = True
                contadores.invalidar()
                ahora_lectura = timezone.now()
                for item in raw_emails:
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
        emails = _preparar_correos(thread_id, raw_emails)
    except ResendError as exc:
        error = exc.message

    asunto = thread.get("subject") or (emails[0]["subject"] if emails else "") or "(Sin asunto)"
    etiquetas_actuales = {l.get("id") for l in (thread.get("labels") or [])}
    ultimo = next(
        (e for e in reversed(emails) if not e["is_outbound"]),
        emails[-1] if emails else None,
    )
    remitente_contacto = None
    if ultimo and not ultimo["is_outbound"] and ultimo["from_email"]:
        remitente_contacto = Contacto.objects.filter(
            email__iexact=ultimo["from_email"]
        ).first()
    return _panel(
        request,
        "correo/correo_hilo.html",
        "correo",
        thread=thread,
        thread_id=thread_id,
        asunto=asunto,
        emails=emails,
        labels=labels,
        etiquetas_actuales=etiquetas_actuales,
        error=error,
        remitente_contacto=remitente_contacto,
        ultimo=ultimo,
    )


# ---------------------------------------------------------------------------
# Redacción, borradores y envío
# ---------------------------------------------------------------------------


def _adjunto_cv(lang: str) -> dict:
    site = Profile.load()
    field = site.cv_en if lang == "en" else site.cv
    if field and field.name:
        try:
            if field.storage.exists(field.name):
                with field.storage.open(field.name, "rb") as fh:
                    data = fh.read()
                filename = mime.safe_filename(os.path.basename(field.name))
                return {
                    "filename": filename,
                    "content": base64.b64encode(data).decode("ascii"),
                    "content_type": "application/pdf",
                    "raw_size": len(data),
                }
        except Exception:  # noqa: BLE001
            pass
    default = DEFAULT_CV_EN if lang == "en" else DEFAULT_CV_ES
    path = Path(settings.BASE_DIR) / "portfolio" / "static" / default
    data = path.read_bytes()
    return {
        "filename": os.path.basename(default),
        "content": base64.b64encode(data).decode("ascii"),
        "content_type": "application/pdf",
        "raw_size": len(data),
    }


def _adjuntos_de_request(request):
    attachments = []
    total = 0
    limite = 25 * 1024 * 1024
    cv_es = request.POST.get("cv_es") in {"1", "on", "true", "si", "sí"}
    cv_en = request.POST.get("cv_en") in {"1", "on", "true", "si", "sí"}
    for lang, activo in (("es", cv_es), ("en", cv_en)):
        if not activo:
            continue
        try:
            item = _adjunto_cv(lang)
        except Exception:  # noqa: BLE001
            return None, "No se pudo leer el CV desde el servidor."
        total += item.pop("raw_size", 0)
        attachments.append(item)
    for uploaded in request.FILES.getlist("archivos"):
        if uploaded.size == 0:
            continue
        if uploaded.size > limite:
            return None, f"El archivo {uploaded.name} supera el límite de 25 MB."
        nombre = mime.safe_filename(uploaded.name)
        ext = os.path.splitext(nombre)[1].lower().lstrip(".")
        if ext in analysis.EXTENSIONES_PELIGROSAS:
            return None, f"Por seguridad no se permite adjuntar «.{ext}» ({nombre})."
        total += uploaded.size
        if total > limite:
            return None, "Los adjuntos superan el límite total de 25 MB."
        data = uploaded.read()
        content_type = (
            getattr(uploaded, "content_type", "")
            or mimetypes.guess_type(nombre)[0]
            or "application/octet-stream"
        )
        attachments.append(
            {
                "filename": nombre,
                "content": base64.b64encode(data).decode("ascii"),
                "content_type": content_type,
            }
        )
    return attachments, ""


LIMITE_ADJUNTOS = 25 * 1024 * 1024


def _verdadero(value) -> bool:
    return str(value or "").strip().lower() in {"1", "on", "true", "si", "sí"}


def _incluir_firma(request) -> bool:
    return _verdadero(request.POST.get("incluir_firma"))


def _firma_contexto():
    firma = FirmaCorreo.load()
    enlaces = firma.enlaces_validos()
    enlaces = (enlaces + [{"texto": "", "url": ""}] * 4)[:4]
    return {
        "firma": firma,
        "firma_links": enlaces,
        "firma_preview_html": firma.render_html(absolute=False),
    }


def _eliminar_archivo_privado(rel):
    if not rel:
        return
    try:
        path = mime.safe_join(rel)
        if path.is_file():
            path.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass


def _eliminar_borrador(borrador):
    if borrador is None:
        return
    for adj in borrador.adjuntos.all():
        _eliminar_archivo_privado(adj.ruta)
    borrador.delete()


def _adjuntos_borrador(borrador, quitar_ids=None):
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


def _guardar_draft_local(request, modo, thread_id, email_id):
    """Guarda un borrador local aunque esté incompleto. Devuelve (borrador, error, skipped)."""
    draft_raw = (request.POST.get("draft_id") or "").strip()
    borrador = None
    if draft_raw.isdigit():
        borrador = BorradorCorreo.objects.filter(pk=int(draft_raw)).first()
    if borrador is None:
        borrador = BorradorCorreo(
            modo=modo if modo in {"nuevo", "responder", "reenviar"} else "nuevo",
            thread_id=(thread_id or "")[:80],
            email_id=(email_id or "")[:80],
        )

    to_texto = request.POST.get("to", "").strip()[:2000]
    cc_texto = request.POST.get("cc", "").strip()[:2000]
    bcc_texto = request.POST.get("bcc", "").strip()[:2000]
    asunto = request.POST.get("subject", "").strip()[:300]
    html_raw = request.POST.get("html", "")
    text_raw = request.POST.get("text", "")
    cv_es = _verdadero(request.POST.get("cv_es"))
    cv_en = _verdadero(request.POST.get("cv_en"))
    incluir_firma = _incluir_firma(request)
    solicitar_lectura = _lectura_solicitada(request)
    archivos = [f for f in request.FILES.getlist("archivos") if f.size > 0]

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
            solicitar_lectura,
        ]
    ):
        return None, "", True

    quitar_ids = [
        int(x) for x in request.POST.getlist("quitar_adjuntos") if str(x).isdigit()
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
            return None, f"Por seguridad no se permite adjuntar «.{ext}» ({nombre}).", False
        data = uploaded.read()
        content_type = (
            getattr(uploaded, "content_type", "")
            or mimetypes.guess_type(nombre)[0]
            or "application/octet-stream"
        )
        nuevos.append((nombre, content_type, data))

    borrador.to_texto = to_texto
    borrador.cc_texto = cc_texto
    borrador.bcc_texto = bcc_texto
    borrador.asunto = asunto
    borrador.html = html_raw
    borrador.text = text_raw
    borrador.cv_es = cv_es
    borrador.cv_en = cv_en
    borrador.incluir_firma = incluir_firma
    borrador.solicitar_lectura = solicitar_lectura
    borrador.save()

    if borrador.adjuntos.filter(pk__in=quitar_ids).exists():
        for adj in borrador.adjuntos.filter(pk__in=quitar_ids):
            _eliminar_archivo_privado(adj.ruta)
            adj.delete()

    if nuevos:
        folder = f"drafts/{uuid.uuid4().hex}"
        for index, (nombre, content_type, data) in enumerate(nuevos, start=1):
            rel = f"{folder}/{index:02d}_{nombre}"
            try:
                target = mime.safe_join(rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            except Exception:  # noqa: BLE001
                continue
            AdjuntoBorrador.objects.create(
                borrador=borrador,
                nombre=nombre,
                content_type=content_type[:160],
                tamano=len(data),
                ruta=rel,
            )
    return borrador, "", False


def _recopilar_correo(request, modo, borrador=None):
    try:
        to = _parse_addresses(request.POST.get("to", ""))
        cc = _parse_addresses(request.POST.get("cc", ""))
        bcc = _parse_addresses(request.POST.get("bcc", ""))
    except ValueError as exc:
        return None, str(exc)
    subject = request.POST.get("subject", "").strip()[:300]
    html_raw = request.POST.get("html", "")
    text_raw = request.POST.get("text", "")
    sanitized = sanitize.sanitize_outgoing_html(html_raw)
    if not sanitized and text_raw.strip():
        escaped = html_lib.escape(text_raw.strip()).replace("\n", "<br>")
        sanitized = sanitize.sanitize_outgoing_html(f"<p>{escaped}</p>")
    text = sanitize.outgoing_text(text_raw, sanitized)
    if sanitized and not text:
        text = sanitize.html_to_text(sanitized)
    attachments, att_error = _adjuntos_de_request(request)
    if att_error:
        return None, att_error
    if borrador is not None:
        existentes, total_existentes = _adjuntos_borrador(
            borrador, request.POST.getlist("quitar_adjuntos")
        )
        total_actual = sum(
            len(base64.b64decode(a["content"])) for a in attachments
        )
        if total_actual + total_existentes > LIMITE_ADJUNTOS:
            return None, "Los adjuntos superan el límite total de 25 MB."
        attachments = existentes + attachments
    if _incluir_firma(request):
        firma = FirmaCorreo.load()
        firma_html = firma.render_html()
        firma_text = firma.render_text()
        if sanitized and firma_html:
            sanitized = sanitized + "\n" + firma_html
        if text and firma_text:
            text = text.rstrip() + "\n\n-- \n" + firma_text
    error = ""
    if modo == "nuevo" and not to:
        error = "Escribe al menos un destinatario."
    if not sanitized and not text:
        error = error or "Escribe el mensaje antes de enviar."
    return {
        "to": to,
        "cc": cc,
        "bcc": bcc,
        "subject": subject,
        "html": sanitized,
        "text": text,
        "attachments": attachments,
        "error": error,
    }, ""


def _guardar_borrador(client, request, modo, thread_id, email_id, borrador=None):
    data, error = _recopilar_correo(request, modo, borrador=borrador)
    if error:
        return None, error
    if (modo == "nuevo" and data["error"]) or (not data["html"] and not data["text"]):
        return None, data["error"] or "Escribe el mensaje antes de enviar."

    if modo == "responder":
        created = client.create_draft(
            thread_id=thread_id,
            reply_to_email_id=email_id,
            html=data["html"] or None,
            text=data["text"] or None,
        )
        new_id = created.get("id")
        if not new_id:
            return None, "Resend no devolvió el ID del borrador."
        client.update_draft(
            new_id,
            html=data["html"] or None,
            text=data["text"] or None,
            cc=data["cc"],
            bcc=data["bcc"],
            attachments=data["attachments"],
        )
        return {"draft_id": new_id, "data": data}, ""

    fields = {
        "to": data["to"],
        "cc": data["cc"],
        "bcc": data["bcc"],
        "subject": data["subject"] or "(Sin asunto)",
        "html": data["html"] or None,
        "text": data["text"] or None,
        "attachments": data["attachments"],
    }
    created = client.create_draft(
        **{k: v for k, v in fields.items() if v not in (None, "", [])}
    )
    new_id = created.get("id")
    if not new_id:
        return None, "Resend no devolvió el ID del borrador."
    return {"draft_id": new_id, "data": data}, ""


def _lectura_solicitada(request) -> bool:
    return _verdadero(request.POST.get("solicitar_lectura"))


def _cabeceras_lectura(solicitada: bool):
    if not solicitada:
        return None
    return {"Disposition-Notification-To": settings.RESEND_INBOX_ADDRESS}


def _reply_subject(subject: str) -> str:
    base = (subject or "").strip()
    return base if re.match(r"^(re|rv):", base, re.I) else f"Re: {base}".strip()


def _forward_subject(subject: str) -> str:
    base = (subject or "").strip()
    return base if re.match(r"^(fwd?|rv):", base, re.I) else f"Fw: {base}".strip()


@superuser_required
def firma_correo(request):
    if request.method != "POST":
        return redirect(_next_url(request, reverse("correo:redactar")))
    firma = FirmaCorreo.load()
    is_fetch = request.headers.get("x-requested-with") == "fetch"
    errores = []
    linea1 = request.POST.get("linea1", "").strip()[:200]
    linea2 = request.POST.get("linea2", "").strip()[:200]
    enlaces = []
    for i in range(1, 5):
        texto = request.POST.get(f"enlace{i}_texto", "").strip()[:80]
        url = request.POST.get(f"enlace{i}_url", "").strip()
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
        mensaje = " ".join(errores)
        if is_fetch:
            return JsonResponse({"ok": False, "error": mensaje}, status=400)
        messages.error(request, mensaje)
        return redirect(_next_url(request, reverse("correo:redactar")))
    firma.linea1 = linea1
    firma.linea2 = linea2
    firma.enlaces = enlaces
    firma.icono_linkedin = _verdadero(request.POST.get("icono_linkedin"))
    firma.icono_github = _verdadero(request.POST.get("icono_github"))
    firma.icono_web = _verdadero(request.POST.get("icono_web"))
    firma.icono_email = _verdadero(request.POST.get("icono_email"))
    accion = request.POST.get("accion", "guardar")
    if accion != "preview":
        firma.save()
    html_firma = firma.render_html(absolute=False)
    texto_firma = firma.render_text()
    if is_fetch:
        return JsonResponse(
            {
                "ok": True,
                "html": html_firma,
                "texto": texto_firma,
                "guardado": accion != "preview",
            }
        )
    messages.success(request, "Firma guardada.")
    return redirect(_next_url(request, reverse("correo:redactar")))


def _plantilla_redactar(request, modo, thread_id=None, email_id=None, original=None, **extra):
    ctx = {
        "modo": modo,
        "thread_id": thread_id or "",
        "email_id": email_id or "",
        "draft_id": "",
        "to_value": "",
        "cc_value": "",
        "bcc_value": "",
        "subject_value": "",
        "html_value": "",
        "text_value": "",
        "error": "",
        "to_readonly": False,
        "reply_to_display": "",
        "cv_es_checked": False,
        "cv_en_checked": False,
        "incluir_firma": True,
        "solicitar_lectura": False,
        "forward_attachments": [],
        "borrador_adjuntos": [],
        "autosave": True,
        "titulo_pagina": {
            "nuevo": "Nuevo correo",
            "responder": "Responder",
            "reenviar": "Reenviar",
        }.get(modo, "Redactar"),
    }
    ctx.update(_firma_contexto())
    if request.method == "POST":
        if "to" in request.POST:
            ctx["to_value"] = request.POST.get("to", "")
        if "cc" in request.POST:
            ctx["cc_value"] = request.POST.get("cc", "")
        if "bcc" in request.POST:
            ctx["bcc_value"] = request.POST.get("bcc", "")
        if "subject" in request.POST:
            ctx["subject_value"] = request.POST.get("subject", "")
        if "html" in request.POST:
            ctx["html_value"] = request.POST.get("html", "")
        if "text" in request.POST:
            ctx["text_value"] = request.POST.get("text", "")
        ctx["incluir_firma"] = _incluir_firma(request)
        ctx["solicitar_lectura"] = _lectura_solicitada(request)
        ctx["cv_es_checked"] = _verdadero(request.POST.get("cv_es"))
        ctx["cv_en_checked"] = _verdadero(request.POST.get("cv_en"))
    if original and modo == "responder":
        destinatarios = original.get("reply_to") or [original.get("from") or ""]
        ctx["reply_to_display"] = ", ".join(d for d in destinatarios if d)
        ctx["to_readonly"] = True
        if not ctx["subject_value"] and not extra.get("subject_value"):
            ctx["subject_value"] = _reply_subject(original.get("subject") or "")
    elif original and modo == "reenviar":
        ctx["forward_attachments"] = original.get("attachments") or []
        if not ctx["subject_value"] and not extra.get("subject_value"):
            ctx["subject_value"] = _forward_subject(original.get("subject") or "")
    draft_raw = str(extra.get("draft_id") or ctx.get("draft_id") or "").strip()
    if draft_raw.isdigit():
        borrador = BorradorCorreo.objects.filter(pk=int(draft_raw)).first()
        if borrador:
            ctx["draft_id"] = str(borrador.pk)
            if not extra.get("borrador_adjuntos"):
                ctx["borrador_adjuntos"] = list(borrador.adjuntos.all())
    ctx.update(extra)
    return _panel(request, "correo/correo_redactar.html", "correo", **ctx)


@superuser_required
def componer(request, modo="nuevo", thread_id=None, email_id=None):
    client = resend_client.client()

    borrador = None
    if request.method == "GET":
        borrador_raw = (request.GET.get("borrador") or "").strip()
        if borrador_raw.isdigit():
            borrador = BorradorCorreo.objects.filter(pk=int(borrador_raw)).first()
            if borrador:
                if borrador.modo == "responder" and (
                    modo != "responder"
                    or thread_id != borrador.thread_id
                    or email_id != borrador.email_id
                ):
                    return redirect(
                        f"{reverse('correo:responder', args=[borrador.thread_id, borrador.email_id])}?borrador={borrador.pk}"
                    )
                if borrador.modo == "reenviar" and (
                    modo != "reenviar"
                    or thread_id != borrador.thread_id
                    or email_id != borrador.email_id
                ):
                    return redirect(
                        f"{reverse('correo:reenviar', args=[borrador.thread_id, borrador.email_id])}?borrador={borrador.pk}"
                    )
                if borrador.modo == "nuevo" and modo != "nuevo":
                    return redirect(f"{reverse('correo:redactar')}?borrador={borrador.pk}")
    else:
        raw_id = (request.POST.get("draft_id") or "").strip()
        if raw_id.isdigit():
            borrador = BorradorCorreo.objects.filter(pk=int(raw_id)).first()

    if not client.configured:
        return _config_pendiente(request)

    original = None
    if modo in {"responder", "reenviar"}:
        try:
            original = client.get_thread_email(thread_id, email_id)
        except ResendError as exc:
            messages.error(request, exc.message)
            return redirect("correo:hilo", thread_id=thread_id)

    if request.method == "POST":
        accion = request.POST.get("accion", "enviar")
        is_fetch = request.headers.get("x-requested-with") == "fetch"

        if accion == "borrador":
            saved, error, skipped = _guardar_draft_local(
                request, modo, thread_id, email_id
            )
            if is_fetch:
                if error:
                    return JsonResponse({"ok": False, "error": error}, status=400)
                if skipped:
                    return JsonResponse({"ok": True, "skipped": True})
                return JsonResponse(
                    {
                        "ok": True,
                        "draft_id": str(saved.pk),
                        "adjuntos": [
                            {
                                "id": adj.pk,
                                "nombre": adj.nombre,
                                "tamano": analysis.tamano_legible(adj.tamano),
                            }
                            for adj in saved.adjuntos.all()
                        ],
                    }
                )
            if error:
                messages.error(request, error)
                return redirect(request.get_full_path())
            if skipped:
                messages.info(request, "Aún no hay contenido para guardar.")
                return redirect(request.get_full_path())
            messages.success(request, "Borrador guardado.")
            return redirect(f"{request.path}?borrador={saved.pk}")

        if modo == "reenviar":
            data, error = _recopilar_correo(request, modo, borrador=borrador)
            if not error and data["error"]:
                error = data["error"]
            if not error and not data["to"]:
                error = "Escribe al menos un destinatario."
            if not error:
                try:
                    lectura = _lectura_solicitada(request)
                    respuesta = client.forward(
                        thread_id,
                        email_id,
                        to=data["to"],
                        cc=data["cc"] or None,
                        bcc=data["bcc"] or None,
                        html=data["html"] or None,
                        text=data["text"] or None,
                        subject=data["subject"] or None,
                        attachments=data["attachments"] or None,
                        headers=_cabeceras_lectura(lectura),
                    )
                    try:
                        tracking.registrar_envio_panel(
                            client,
                            (respuesta or {}).get("id"),
                            thread_id=thread_id,
                            origen="reenviar",
                            lectura_solicitada=lectura,
                            destinatarios=data["to"] + data["cc"] + data["bcc"],
                            asunto=data["subject"] or ((original or {}).get("subject") or ""),
                        )
                    except Exception:  # noqa: BLE001
                        pass
                    quota.registrar_evento(
                        EventoCuota.TIPO_ENVIADO,
                        origen="panel",
                        cantidad=max(
                            1, len(data["to"]) + len(data["cc"]) + len(data["bcc"])
                        ),
                    )
                    _eliminar_borrador(borrador)
                    contadores.invalidar()
                    messages.success(request, "Correo reenviado.")
                    return redirect("correo:hilo", thread_id=thread_id)
                except ResendError as exc:
                    error = exc.message
            extra_error = {
                "error": error,
                "forward_attachments": original.get("attachments") or [] if original else [],
            }
            if borrador is not None:
                extra_error["draft_id"] = str(borrador.pk)
                extra_error["borrador_adjuntos"] = list(borrador.adjuntos.all())
            return _plantilla_redactar(
                request, modo, thread_id, email_id, original=original, **extra_error
            )

        # Nuevo o responder: guardar borrador de Resend y enviar
        try:
            result, error = _guardar_borrador(
                client, request, modo, thread_id, email_id, borrador=borrador
            )
            if error or not result:
                extra_error = {"error": error or "No se pudo preparar el envío."}
                if borrador is not None:
                    extra_error["draft_id"] = str(borrador.pk)
                    extra_error["borrador_adjuntos"] = list(borrador.adjuntos.all())
                return _plantilla_redactar(
                    request, modo, thread_id, email_id, original=original, **extra_error
                )
            draft_id = result["draft_id"]
            data = result["data"]
            lectura = _lectura_solicitada(request)
            respuesta = client.send_draft(draft_id, headers=_cabeceras_lectura(lectura))
            try:
                tracking.registrar_envio_panel(
                    client,
                    (respuesta or {}).get("id"),
                    thread_id=thread_id if modo == "responder" else "",
                    origen=modo,
                    lectura_solicitada=lectura,
                    destinatarios=data["to"] + data["cc"] + data["bcc"],
                    asunto=data["subject"],
                )
            except Exception:  # noqa: BLE001
                pass
            if modo == "responder":
                cantidad = 1 + len(data["cc"]) + len(data["bcc"])
            else:
                cantidad = max(1, len(data["to"]) + len(data["cc"]) + len(data["bcc"]))
            try:
                quota.registrar_evento(
                    EventoCuota.TIPO_ENVIADO,
                    origen="panel",
                    cantidad=cantidad,
                    externo_id=f"panel:{draft_id}",
                )
            except Exception:  # noqa: BLE001
                pass
            _eliminar_borrador(borrador)
            contadores.invalidar()
            messages.success(request, "Correo enviado.")
            if modo == "responder":
                return redirect("correo:hilo", thread_id=thread_id)
            return redirect("correo:bandeja")
        except ResendError as exc:
            extra_error = {"error": exc.message}
            if borrador is not None:
                extra_error["draft_id"] = str(borrador.pk)
                extra_error["borrador_adjuntos"] = list(borrador.adjuntos.all())
            return _plantilla_redactar(
                request, modo, thread_id, email_id, original=original, **extra_error
            )

    # GET
    extra = {
        "to_value": request.GET.get("para", ""),
        "subject_value": request.GET.get("asunto", ""),
    }
    if borrador:
        extra.update(
            {
                "draft_id": str(borrador.pk),
                "to_value": borrador.to_texto,
                "cc_value": borrador.cc_texto,
                "bcc_value": borrador.bcc_texto,
                "subject_value": borrador.asunto,
                "html_value": borrador.html,
                "text_value": borrador.text,
                "incluir_firma": borrador.incluir_firma,
                "solicitar_lectura": borrador.solicitar_lectura,
                "cv_es_checked": borrador.cv_es,
                "cv_en_checked": borrador.cv_en,
                "borrador_adjuntos": list(borrador.adjuntos.all()),
            }
        )
    if modo == "responder" and original:
        destinatarios = original.get("reply_to") or [original.get("from") or ""]
        extra.update(
            {
                "reply_to_display": ", ".join(d for d in destinatarios if d),
                "to_readonly": True,
            }
        )
        if not borrador or not borrador.asunto:
            extra["subject_value"] = _reply_subject(original.get("subject") or "")
    elif modo == "reenviar" and original:
        extra.update(
            {
                "forward_attachments": original.get("attachments") or [],
            }
        )
        if not borrador or not borrador.asunto:
            extra["subject_value"] = _forward_subject(original.get("subject") or "")
    return _plantilla_redactar(
        request, modo, thread_id, email_id, original=original, **extra
    )


@superuser_required
@require_POST
def descartar_borrador(request, draft_id):
    if str(draft_id).isdigit():
        borrador = BorradorCorreo.objects.filter(pk=int(draft_id)).first()
        if borrador:
            _eliminar_borrador(borrador)
            messages.success(request, "Borrador descartado.")
            return redirect(
                _next_url(request, reverse("correo:bandeja") + "?carpeta=borradores")
            )
    return redirect(_next_url(request, reverse("correo:bandeja")))


# ---------------------------------------------------------------------------
# Etiquetas y cuota
# ---------------------------------------------------------------------------


@superuser_required
def etiquetas(request):
    client = resend_client.client()
    if not client.configured:
        return _config_pendiente(request)
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        try:
            if accion == "crear":
                nombre = request.POST.get("nombre", "").strip()[:60]
                color = request.POST.get("color", "#E39A4C").strip()
                if not re.match(r"^#[0-9a-fA-F]{6}$", color):
                    color = "#E39A4C"
                if not nombre:
                    messages.error(request, "Escribe un nombre para la etiqueta.")
                else:
                    client.create_label(nombre, color)
                    messages.success(request, "Etiqueta creada.")
            elif accion == "eliminar":
                label_id = request.POST.get("label_id", "")
                if label_id:
                    client.delete_label(label_id)
                    messages.success(request, "Etiqueta eliminada.")
        except ResendError as exc:
            messages.error(request, exc.message)
        return redirect("correo:etiquetas")
    labels = []
    error = ""
    try:
        labels = _labels_seguras(client.list_labels().get("data", []))
    except ResendError as exc:
        error = exc.message
    return _panel(request, "correo/etiquetas.html", "correo", labels=labels, error=error)


@superuser_required
def cuota_json(request):
    refresh = request.GET.get("refresh") == "1"
    return JsonResponse(quota.resumen(use_cache=not refresh))


# ---------------------------------------------------------------------------
# Adjuntos: descarga, vista y análisis
# ---------------------------------------------------------------------------


def _adjunto_o_404(adjunto_id):
    adjunto = get_object_or_404(AdjuntoEntrante, pk=adjunto_id)
    return adjunto


@superuser_required
def adjunto_descargar(request, adjunto_id):
    adjunto = _adjunto_o_404(adjunto_id)
    if not adjunto.ruta:
        raise Http404("Adjunto sin copia local")
    try:
        path = mime.safe_join(adjunto.ruta)
    except ValueError as exc:
        raise Http404 from exc
    if not path.is_file():
        raise Http404("Archivo no encontrado")
    response = FileResponse(
        open(path, "rb"), as_attachment=True, filename=adjunto.nombre
    )
    response["Content-Type"] = "application/octet-stream"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@superuser_required
def adjunto_ver(request, adjunto_id):
    adjunto = _adjunto_o_404(adjunto_id)
    if not adjunto.ruta:
        raise Http404("Adjunto sin copia local")
    analysis_data = adjunto.analisis_json or {}
    mime_type = analysis_data.get("tipo_detectado") or ""
    if mime_type not in {"image/png", "image/jpeg", "image/gif", "image/webp", "image/bmp"}:
        raise Http404("Vista previa no disponible")
    try:
        path = mime.safe_join(adjunto.ruta)
    except ValueError as exc:
        raise Http404 from exc
    if not path.is_file():
        raise Http404("Archivo no encontrado")
    response = FileResponse(open(path, "rb"), content_type=mime_type)
    response["Cache-Control"] = "private, max-age=300"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@superuser_required
def archivos(request):
    resultado = None
    adjunto = None
    error = ""
    if request.method == "POST":
        uploaded = request.FILES.get("archivo")
        if not uploaded:
            error = "Selecciona un archivo para analizar."
        elif uploaded.size > settings.PRIVATE_MAIL_MAX_BYTES:
            error = (
                f"El archivo supera el límite de "
                f"{analysis.tamano_legible(settings.PRIVATE_MAIL_MAX_BYTES)}."
            )
        else:
            data = uploaded.read()
            resultado = analysis.analyze_bytes(
                data, mime.safe_filename(uploaded.name), getattr(uploaded, "content_type", "")
            )
    elif request.GET.get("adjunto"):
        adjunto = get_object_or_404(AdjuntoEntrante, pk=request.GET["adjunto"])
        resultado = analysis.analizar_adjunto(adjunto)
    recientes = list(
        AdjuntoEntrante.objects.select_related("mensaje").order_by("-creado")[:12]
    )
    return _panel(
        request,
        "correo/archivos.html",
        "archivos",
        resultado=resultado,
        adjunto=adjunto,
        error=error,
        recientes=recientes,
        max_legible=analysis.tamano_legible(settings.PRIVATE_MAIL_MAX_BYTES),
    )


@superuser_required
@require_POST
def adjunto_importar_ics(request, adjunto_id):
    adjunto = _adjunto_o_404(adjunto_id)
    data = analysis.analizar_adjunto(adjunto)
    eventos = data.get("eventos_ics") or []
    if not eventos:
        messages.error(request, "El archivo no contiene eventos de calendario válidos.")
        return redirect(f"{reverse('correo:archivos')}?adjunto={adjunto.pk}")
    creados = 0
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
    messages.success(
        request,
        f"{creados} evento{'s' if creados != 1 else ''} importado{'s' if creados != 1 else ''} al calendario.",
    )
    return redirect("correo:calendario")


# ---------------------------------------------------------------------------
# Proxy de imágenes remotas (privacidad + CSP propio)
# ---------------------------------------------------------------------------


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, validator):
        self.validator = validator

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.validator(newurl):
            raise urllib.error.URLError("Redirección no permitida")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _url_publica(url: str) -> bool:
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return False
        if parsed.port not in (None, 80, 443):
            return False
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        if not infos:
            return False
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not ip.is_global:
                return False
        return True
    except Exception:  # noqa: BLE001
        return False


@superuser_required
def imagen_remota(request):
    url = request.GET.get("url", "")
    if not url or not _url_publica(url):
        return HttpResponse(status=400)
    opener = urllib.request.build_opener(_SafeRedirectHandler(_url_publica))
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; javierhenao-portfolio-mail/1.0)",
            "Accept": "image/avif,image/webp,image/png,image/jpeg,image/gif,image/*;q=0.8",
        },
    )
    try:
        with opener.open(req, timeout=6) as response:
            content_type = (response.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if not content_type.startswith("image/") or content_type == "image/svg+xml":
                return HttpResponse(status=415)
            data = response.read(5 * 1024 * 1024 + 1)
            if len(data) > 5 * 1024 * 1024:
                return HttpResponse(status=413)
    except Exception:  # noqa: BLE001
        return HttpResponse(status=502)
    resp = HttpResponse(data, content_type=content_type)
    resp["Cache-Control"] = "private, max-age=600"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------


def _verificar_svix(request, raw_body: bytes) -> tuple[bool, str]:
    secret = settings.RESEND_WEBHOOK_SECRET
    if not secret:
        return False, "Webhook sin secreto configurado."
    svix_id = request.headers.get("svix-id") or request.headers.get("Svix-Id") or ""
    timestamp = request.headers.get("svix-timestamp") or ""
    signature = request.headers.get("svix-signature") or ""
    if not svix_id or not timestamp or not signature:
        return False, "Faltan cabeceras de firma."
    try:
        ts = int(timestamp)
    except ValueError:
        return False, "Timestamp inválido."
    if abs(int(timezone.now().timestamp()) - ts) > 300:
        return False, "Timestamp fuera de rango."
    key = secret[6:] if secret.startswith("whsec_") else secret
    try:
        key_bytes = base64.b64decode(key)
    except Exception:  # noqa: BLE001
        key_bytes = key.encode("utf-8")
    signed = f"{svix_id}.{timestamp}.".encode("utf-8") + raw_body
    expected = base64.b64encode(
        hmac.new(key_bytes, signed, hashlib.sha256).digest()
    ).decode("ascii")
    for item in signature.split():
        version, _, sig = item.partition(",")
        if version == "v1" and hmac.compare_digest(sig, expected):
            return True, ""
    return False, "Firma inválida."


@csrf_exempt
@require_POST
def webhook_resend(request):
    raw = request.body
    valid, reason = _verificar_svix(request, raw)
    if not valid:
        status = 503 if not settings.RESEND_WEBHOOK_SECRET else 401
        return JsonResponse({"error": reason}, status=status)
    try:
        payload = json.loads(raw.decode("utf-8") or "{}")
    except Exception:  # noqa: BLE001
        return JsonResponse({"error": "JSON inválido"}, status=400)
    event_id = request.headers.get("svix-id") or payload.get("id") or ""
    if not event_id:
        return JsonResponse({"error": "Evento sin ID"}, status=400)
    event, created = EventoWebhook.objects.get_or_create(
        event_id=event_id,
        defaults={
            "tipo": str(payload.get("type") or "")[:80],
            "payload": payload if len(raw) <= 100000 else {"truncated": True},
        },
    )
    if created:
        if event.tipo == "inbox.email.received":
            try:
                quota.registrar_evento(
                    EventoCuota.TIPO_RECIBIDO,
                    origen="resend",
                    cantidad=1,
                    externo_id=f"resend:{event_id}",
                )
            except Exception:  # noqa: BLE001
                pass
        try:
            tracking.procesar_evento_resend(payload, event_id)
        except Exception:  # noqa: BLE001
            pass
        if event.tipo.startswith("inbox."):
            contadores.invalidar()
    return JsonResponse({"ok": True})


@csrf_exempt
@require_POST
def webhook_inbound(request):
    secret = settings.MAIL_INBOUND_SECRET
    if not secret:
        return JsonResponse({"error": "Webhook sin secreto configurado."}, status=503)
    raw = request.read(settings.PRIVATE_MAIL_MAX_BYTES + 1)
    if len(raw) > settings.PRIVATE_MAIL_MAX_BYTES:
        return JsonResponse({"error": "Mensaje demasiado grande."}, status=413)
    signature = request.headers.get("X-Mail-Signature", "")
    expected = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        return JsonResponse({"error": "Firma inválida."}, status=401)
    try:
        mensaje, created = mime.guardar_entrante(
            raw,
            request.headers.get("X-Mail-Envelope-From", ""),
            request.headers.get("X-Mail-Envelope-To", ""),
        )
    except Exception as exc:  # noqa: BLE001
        return JsonResponse({"error": f"No se pudo guardar: {type(exc).__name__}"}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "id": mensaje.pk,
            "created": created,
            "adjuntos": mensaje.adjuntos.count(),
        }
    )


# ---------------------------------------------------------------------------
# Contactos
# ---------------------------------------------------------------------------


@superuser_required
def contactos(request):
    q = request.GET.get("q", "").strip()
    qs = Contacto.objects.all()
    if q:
        from django.db.models import Q

        qs = qs.filter(
            Q(nombre__icontains=q)
            | Q(email__icontains=q)
            | Q(organizacion__icontains=q)
            | Q(etiquetas__icontains=q)
        )
    return _panel(request, "correo/contactos.html", "contactos", contactos=qs, q=q)


@superuser_required
def contacto_editar(request, pk=None):
    contacto = get_object_or_404(Contacto, pk=pk) if pk else None
    if request.method == "POST":
        form = ContactoForm(request.POST, instance=contacto)
        if form.is_valid():
            saved = form.save()
            messages.success(request, "Contacto guardado.")
            return redirect("correo:contacto_detalle", pk=saved.pk)
    else:
        initial = {}
        if request.GET.get("email"):
            initial["email"] = request.GET["email"]
        if request.GET.get("nombre"):
            initial["nombre"] = request.GET["nombre"]
        form = ContactoForm(instance=contacto, initial=initial)
    tareas_rel = contacto.tareas.all() if contacto else []
    eventos_rel = contacto.eventos.all() if contacto else []
    return _panel(
        request,
        "correo/contacto_form.html",
        "contactos",
        form=form,
        contacto=contacto,
        tareas_rel=tareas_rel,
        eventos_rel=eventos_rel,
        busqueda_hilos=url_quote(contacto.email) if contacto else "",
    )


def url_quote(value: str) -> str:
    return urllib.parse.quote(value or "", safe="")


@superuser_required
@require_POST
def contacto_eliminar(request, pk):
    contacto = get_object_or_404(Contacto, pk=pk)
    contacto.delete()
    messages.success(request, "Contacto eliminado.")
    return redirect("correo:contactos")


@superuser_required
@require_POST
def contacto_guardar_remitente(request):
    nombre, email_addr = parseaddr(request.POST.get("remitente") or "")
    if not email_addr:
        email_addr = (request.POST.get("email") or "").strip()
    try:
        validate_email(email_addr)
    except ValidationError:
        messages.error(request, "El remitente no tiene un correo válido.")
        return redirect(_next_url(request, reverse("correo:contactos")))
    contacto, created = Contacto.objects.get_or_create(
        email__iexact=email_addr,
        defaults={"nombre": (nombre or email_addr)[:120], "email": email_addr.lower()},
    )
    if created:
        messages.success(request, f"Contacto guardado: {contacto.nombre}.")
    else:
        messages.info(request, "Ese remitente ya está en contactos.")
    return redirect(_next_url(request, reverse("correo:contacto_detalle", args=[contacto.pk])))


# ---------------------------------------------------------------------------
# Tareas
# ---------------------------------------------------------------------------


def _tareas_contexto(request):
    hoy_local = timezone.localdate()
    filtro = request.GET.get("filtro", "pendientes")
    base = Tarea.objects.select_related("contacto")
    filtros = {
        "pendientes": base.filter(completada=False),
        "hoy": base.filter(completada=False, vence=hoy_local),
        "proximas": base.filter(completada=False, vence__gt=hoy_local),
        "vencidas": base.filter(completada=False, vence__lt=hoy_local),
        "completadas": base.filter(completada=True),
        "todas": base.all(),
    }
    if filtro not in filtros:
        filtro = "pendientes"
    tareas = list(filtros[filtro].order_by(F("vence").asc(nulls_last=True), "-creado"))
    counts = {
        "pendientes": base.filter(completada=False).count(),
        "hoy": base.filter(completada=False, vence=hoy_local).count(),
        "proximas": base.filter(completada=False, vence__gt=hoy_local).count(),
        "vencidas": base.filter(completada=False, vence__lt=hoy_local).count(),
        "completadas": base.filter(completada=True).count(),
        "todas": base.count(),
    }
    return {
        "tareas": tareas,
        "filtro": filtro,
        "counts": counts,
        "hoy_local": hoy_local,
        "filtros": [
            {"clave": "pendientes", "nombre": "Pendientes", "count": counts["pendientes"]},
            {"clave": "hoy", "nombre": "Hoy", "count": counts["hoy"]},
            {"clave": "proximas", "nombre": "Próximas", "count": counts["proximas"]},
            {"clave": "vencidas", "nombre": "Vencidas", "count": counts["vencidas"]},
            {"clave": "completadas", "nombre": "Completadas", "count": counts["completadas"]},
            {"clave": "todas", "nombre": "Todas", "count": counts["todas"]},
        ],
    }


@superuser_required
def tareas(request):
    return _panel(request, "correo/tareas.html", "tareas", **_tareas_contexto(request))


@superuser_required
def tarea_editar(request, pk=None):
    tarea = get_object_or_404(Tarea, pk=pk) if pk else None
    if request.method == "POST":
        form = TareaForm(request.POST, instance=tarea)
        if form.is_valid():
            form.save()
            messages.success(request, "Tarea guardada.")
            return redirect(_next_url(request, reverse("correo:tareas")))
    else:
        initial = {}
        if not tarea:
            for key in ("titulo", "hilo_id", "hilo_asunto"):
                if request.GET.get(key):
                    initial[key] = request.GET[key]
            if request.GET.get("vence"):
                initial["vence"] = request.GET["vence"]
            if request.GET.get("contacto"):
                contacto = Contacto.objects.filter(
                    email__iexact=request.GET["contacto"].strip()
                ).first()
                if contacto:
                    initial["contacto"] = contacto
            if request.GET.get("descripcion"):
                initial["notas"] = request.GET["descripcion"]
        form = TareaForm(instance=tarea, initial=initial)
    return _panel(
        request,
        "correo/tarea_form.html",
        "tareas",
        form=form,
        tarea=tarea,
        next_url=_next_url(request, ""),
    )


@superuser_required
@require_POST
def tarea_alternar(request, pk):
    tarea = get_object_or_404(Tarea, pk=pk)
    tarea.completada = not tarea.completada
    tarea.save()
    return redirect(_next_url(request, reverse("correo:tareas")))


@superuser_required
@require_POST
def tarea_eliminar(request, pk):
    tarea = get_object_or_404(Tarea, pk=pk)
    tarea.delete()
    messages.success(request, "Tarea eliminada.")
    return redirect(_next_url(request, reverse("correo:tareas")))


# ---------------------------------------------------------------------------
# Calendario
# ---------------------------------------------------------------------------


def _siguiente_mes(anio, mes):
    if mes == 12:
        return anio + 1, 1
    return anio, mes + 1


def _mes_anterior(anio, mes):
    if mes == 1:
        return anio - 1, 12
    return anio, mes - 1


@superuser_required
def calendario(request):
    hoy_local = timezone.localdate()
    try:
        anio = int(request.GET.get("anio", hoy_local.year))
        mes = int(request.GET.get("mes", hoy_local.month))
    except (TypeError, ValueError):
        anio, mes = hoy_local.year, hoy_local.month
    if not (2000 <= anio <= 2100) or not (1 <= mes <= 12):
        anio, mes = hoy_local.year, hoy_local.month
    primer_dia = date(anio, mes, 1)
    inicio_grid = primer_dia - timedelta(days=primer_dia.weekday())
    fin_grid = inicio_grid + timedelta(days=42)

    tz = timezone.get_current_timezone()
    desde = timezone.make_aware(datetime.combine(inicio_grid, time.min), tz)
    hasta = timezone.make_aware(datetime.combine(fin_grid, time.min), tz)
    eventos_mes = list(
        EventoCalendario.objects.filter(inicio__gte=desde, inicio__lt=hasta)
        .select_related("contacto")
        .order_by("inicio")
    )
    por_dia = {}
    for ev in eventos_mes:
        ev.inicio_local = _formatear_fecha_hora(ev.inicio)
        ev.fin_local = _formatear_fecha_hora(ev.fin) if ev.fin else ""
        key = timezone.localtime(ev.inicio).date()
        por_dia.setdefault(key, []).append(ev)

    semanas = []
    for w in range(6):
        fila = []
        for d in range(7):
            dia = inicio_grid + timedelta(days=w * 7 + d)
            fila.append(
                {
                    "fecha": dia,
                    "en_mes": dia.month == mes,
                    "es_hoy": dia == hoy_local,
                    "eventos": por_dia.get(dia, []),
                }
            )
        semanas.append(fila)

    dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    nombres_mes = [
        "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ]
    prev_anio, prev_mes = _mes_anterior(anio, mes)
    next_anio, next_mes = _siguiente_mes(anio, mes)
    proximos = list(
        EventoCalendario.objects.filter(inicio__gte=timezone.now() - timedelta(hours=2))
        .select_related("contacto")
        .order_by("inicio")[:10]
    )
    for ev in proximos:
        ev.inicio_local = _formatear_fecha_hora(ev.inicio)
    return _panel(
        request,
        "correo/calendario.html",
        "calendario",
        anio=anio,
        mes=mes,
        nombre_mes=nombres_mes[mes],
        semanas=semanas,
        dias_semana=dias_semana,
        prev_anio=prev_anio,
        prev_mes=prev_mes,
        next_anio=next_anio,
        next_mes=next_mes,
        proximos=proximos,
        hoy_local=hoy_local,
    )


@superuser_required
def evento_editar(request, pk=None):
    evento = get_object_or_404(EventoCalendario, pk=pk) if pk else None
    if request.method == "POST":
        form = EventoForm(request.POST, instance=evento)
        if form.is_valid():
            saved = form.save()
            messages.success(request, "Evento guardado.")
            local = timezone.localtime(saved.inicio)
            return redirect(f"{reverse('correo:calendario')}?anio={local.year}&mes={local.month}")
    else:
        initial = {}
        if not evento:
            for key in ("titulo", "descripcion", "ubicacion", "hilo_id", "hilo_asunto"):
                if request.GET.get(key):
                    initial[key] = request.GET[key]
            for key in ("inicio", "fin"):
                raw = request.GET.get(key, "")
                if raw:
                    try:
                        parsed = datetime.fromisoformat(raw)
                        if timezone.is_naive(parsed):
                            parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
                        initial[key] = timezone.localtime(parsed).strftime("%Y-%m-%dT%H:%M")
                    except ValueError:
                        pass
            if request.GET.get("contacto"):
                contacto = Contacto.objects.filter(
                    email__iexact=request.GET["contacto"].strip()
                ).first()
                if contacto:
                    initial["contacto"] = contacto
        form = EventoForm(instance=evento, initial=initial)
    return _panel(
        request,
        "correo/evento_form.html",
        "calendario",
        form=form,
        evento=evento,
        next_url=_next_url(request, ""),
    )


@superuser_required
@require_POST
def evento_eliminar(request, pk):
    evento = get_object_or_404(EventoCalendario, pk=pk)
    local = timezone.localtime(evento.inicio)
    evento.delete()
    messages.success(request, "Evento eliminado.")
    return redirect(f"{reverse('correo:calendario')}?anio={local.year}&mes={local.month}")


@superuser_required
def evento_ics(request, pk):
    from icalendar import Calendar as ICalendar, Event as IEvent

    evento = get_object_or_404(EventoCalendario, pk=pk)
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
    response = HttpResponse(cal.to_ical(), content_type="text/calendar; charset=utf-8")
    filename = mime.safe_filename(f"evento-{evento.pk}.ics", "evento.ics")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
