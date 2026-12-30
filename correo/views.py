"""Vistas del panel privado de correo, agenda, contactos y tareas.

Las vistas son delgadas: validan permisos, leen la petición, delegan en
``correo.services`` / ``correo.selectors`` y eligen la respuesta HTTP.
"""

from __future__ import annotations

import urllib.parse
from datetime import datetime
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.http import (
    FileResponse,
    Http404,
    HttpResponse,
    HttpResponseForbidden,
    JsonResponse,
)
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import analysis, contadores, mime, quota, resend_client, selectors
from . import visitas as visitas_panel
from .forms import ContactoForm, EventoForm, TareaForm
from .models import AdjuntoEntrante, BorradorCorreo, Contacto, EventoCalendario, Tarea
from .resend_client import ResendError
from .services import adjuntos as adjuntos_service
from .services import (
    agenda,
    borradores,
    envios,
    firmas,
    hilos,
    imagenes,
    ocultos,
    webhooks,
)
from .services.validacion import (
    fmt_dt,
    labels_seguras,
    verdadero,
)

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
                target,
                {self.request.get_host()},
                require_https=self.request.is_secure(),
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


@superuser_required
@require_POST
def extender_sesion(request):
    """Renueva la sesión deslizante sin recargar la página (aviso de inactividad)."""
    request.session.set_expiry(settings.SESSION_COOKIE_AGE)
    request.session.modified = True
    return JsonResponse(
        {"ok": True, "idle_seconds": int(settings.SESSION_COOKIE_AGE)}
    )


# ---------------------------------------------------------------------------
# Utilidades de presentación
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


def url_quote(value: str) -> str:
    return urllib.parse.quote(value or "", safe="")


# ---------------------------------------------------------------------------
# Inicio "Hoy"
# ---------------------------------------------------------------------------


@superuser_required
def hoy(request):
    hoy_local = timezone.localdate()
    contexto = selectors.contexto_hoy()
    threads = []
    mail_error = ""
    client = resend_client.client()
    if client.configured:
        try:
            threads = client.list_threads(folder="inbox", limit=6).get("data", [])
        except ResendError as exc:
            mail_error = exc.message
    for thread in threads:
        thread["recibido_texto"] = fmt_dt(thread.get("received_at"))
    return _panel(
        request,
        "correo/hoy.html",
        "hoy",
        hoy_local=hoy_local,
        tareas_pendientes=contexto["tareas_pendientes"],
        eventos=contexto["eventos"],
        threads=threads,
        mail_configurado=client.configured,
        mail_error=mail_error,
        hay_correo_no_leido=any(not t.get("read") for t in threads),
        resumen_visitas=visitas_panel.resumen_hoy(),
    )


@superuser_required
def visitas(request):
    """Panel privado de visitas públicas (contador, ubicación y fecha/hora)."""
    periodo = request.GET.get("periodo", "7")
    if periodo not in visitas_panel.PERIODOS:
        periodo = "7"
    try:
        pagina = max(1, int(request.GET.get("pagina", "1")))
    except (TypeError, ValueError):
        pagina = 1
    contexto = visitas_panel.contexto_panel(periodo=periodo, pagina=pagina)
    return _panel(request, "correo/visitas.html", "visitas", **contexto)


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
        return _panel(
            request,
            "correo/correo_lista.html",
            "correo",
            threads=[],
            borradores=selectors.borradores_para_lista(q),
            borradores_ocultos=selectors.contar_borradores_ocultos(),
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
    ocultos_ids = ocultos.ids_hilos_ocultos() if carpeta == "trash" else set()
    ocultos_papelera = ocultos.contar_hilos_ocultos() if carpeta == "trash" else 0
    try:
        labels = labels_seguras(client.list_labels().get("data", []))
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
    if carpeta == "trash" and ocultos_ids:
        threads = [t for t in threads if t.get("id") not in ocultos_ids]
    for thread in threads:
        thread["recibido_texto"] = fmt_dt(thread.get("received_at"))
        thread["labels"] = labels_seguras(thread.get("labels"))
    return _panel(
        request,
        "correo/correo_lista.html",
        "correo",
        threads=threads,
        labels=labels,
        ocultos_papelera=ocultos_papelera,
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


@superuser_required
def hilo(request, thread_id):
    client = resend_client.client()
    if not client.configured:
        return _config_pendiente(request)
    if ocultos.es_hilo_oculto(thread_id):
        messages.info(
            request,
            "Este correo está oculto en la papelera. Reactívalo desde el admin para verlo de nuevo.",
        )
        return redirect(f"{reverse('correo:bandeja')}?carpeta=trash")

    if request.method == "POST":
        accion = request.POST.get("accion", "")
        try:
            if accion == "no_leido":
                hilos.cambiar_leido(client, thread_id, False)
                messages.success(request, "Marcado como no leído.")
            elif accion == "leido":
                hilos.cambiar_leido(client, thread_id, True)
            elif accion == "etiquetas":
                hilos.actualizar_etiquetas(
                    client,
                    thread_id,
                    request.POST.getlist("etiquetas"),
                    actor=request.user,
                )
                messages.success(request, "Etiquetas actualizadas.")
            elif accion in {"archivar", "spam", "papelera", "recibidos"}:
                hilos.mover_hilo(client, thread_id, accion, actor=request.user)
                messages.success(request, "Conversación movida.")
                return redirect(_next_url(request, reverse("correo:bandeja")))
        except ResendError as exc:
            messages.error(request, exc.message)
        return redirect("correo:hilo", thread_id=thread_id)

    error = ""
    thread = {}
    labels = []
    emails = []
    try:
        thread = client.get_thread(thread_id) or {}
        labels = labels_seguras(client.list_labels().get("data", []))
        raw_emails = client.list_thread_emails(thread_id).get("data", [])
        thread = hilos.marcar_leido_al_abrir(
            client, thread_id, thread, raw_emails, actor=request.user
        )
        emails = selectors.preparar_correos(thread_id, raw_emails)
    except ResendError as exc:
        error = exc.message

    asunto = thread.get("subject") or (emails[0]["subject"] if emails else "") or "(Sin asunto)"
    etiquetas_actuales = {label.get("id") for label in (thread.get("labels") or [])}
    ultimo = next(
        (e for e in reversed(emails) if not e["is_outbound"]),
        emails[-1] if emails else None,
    )
    remitente_contacto = None
    if ultimo and not ultimo["is_outbound"] and ultimo["from_email"]:
        remitente_contacto = selectors.contacto_por_email(ultimo["from_email"])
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
        en_papelera=(thread.get("folder") == "trash"),
    )


# ---------------------------------------------------------------------------
# Redacción, borradores y firma
# ---------------------------------------------------------------------------


@superuser_required
def firma_correo(request):
    if request.method != "POST":
        return redirect(_next_url(request, reverse("correo:redactar")))
    firma, errores, guardado = firmas.actualizar_firma(request.POST, actor=request.user)
    is_fetch = request.headers.get("x-requested-with") == "fetch"
    if errores:
        mensaje = " ".join(errores)
        if is_fetch:
            return JsonResponse({"ok": False, "error": mensaje}, status=400)
        messages.error(request, mensaje)
        return redirect(_next_url(request, reverse("correo:redactar")))
    html_firma = firma.render_html(absolute=False)
    texto_firma = firma.render_text()
    if is_fetch:
        return JsonResponse(
            {
                "ok": True,
                "html": html_firma,
                "texto": texto_firma,
                "guardado": guardado,
            }
        )
    messages.success(request, "Firma guardada.")
    return redirect(_next_url(request, reverse("correo:redactar")))


def _plantilla_redactar(
    request, modo, thread_id=None, email_id=None, original=None, **extra
):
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
    ctx.update(firmas.contexto_firma())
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
        ctx["incluir_firma"] = borradores.incluir_firma(request.POST)
        ctx["solicitar_lectura"] = borradores.lectura_solicitada(request.POST)
        ctx["cv_es_checked"] = verdadero(request.POST.get("cv_es"))
        ctx["cv_en_checked"] = verdadero(request.POST.get("cv_en"))
    if original and modo == "responder":
        destinatarios = original.get("reply_to") or [original.get("from") or ""]
        ctx["reply_to_display"] = ", ".join(d for d in destinatarios if d)
        ctx["to_readonly"] = True
        if not ctx["subject_value"] and not extra.get("subject_value"):
            ctx["subject_value"] = envios.reply_subject(original.get("subject") or "")
    elif original and modo == "reenviar":
        ctx["forward_attachments"] = original.get("attachments") or []
        if not ctx["subject_value"] and not extra.get("subject_value"):
            ctx["subject_value"] = envios.forward_subject(original.get("subject") or "")
    draft_raw = str(extra.get("draft_id") or ctx.get("draft_id") or "").strip()
    if draft_raw.isdigit():
        borrador = BorradorCorreo.objects.filter(
            pk=int(draft_raw), oculto=False
        ).first()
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
            pk_borrador = int(borrador_raw)
            borrador = BorradorCorreo.objects.filter(
                pk=pk_borrador, oculto=False
            ).first()
            if borrador is None and BorradorCorreo.objects.filter(
                pk=pk_borrador, oculto=True
            ).exists():
                messages.info(
                    request,
                    "Este borrador está oculto. Reactívalo desde el admin para editarlo.",
                )
                return redirect(
                    f"{reverse('correo:bandeja')}?carpeta=borradores"
                )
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
            pk_borrador = int(raw_id)
            borrador = BorradorCorreo.objects.filter(
                pk=pk_borrador, oculto=False
            ).first()
            if borrador is None and BorradorCorreo.objects.filter(
                pk=pk_borrador, oculto=True
            ).exists():
                error_oculto = (
                    "Este borrador está oculto. Reactívalo desde el admin para editarlo."
                )
                if request.headers.get("x-requested-with") == "fetch":
                    return JsonResponse(
                        {"ok": False, "error": error_oculto}, status=400
                    )
                messages.error(request, error_oculto)
                return redirect(
                    f"{reverse('correo:bandeja')}?carpeta=borradores"
                )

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
        archivos = request.FILES.getlist("archivos")

        if accion == "borrador":
            saved, error, skipped = borradores.guardar_borrador_local(
                post_data=request.POST,
                archivos=archivos,
                modo=modo,
                thread_id=thread_id or "",
                email_id=email_id or "",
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
            ok, error, _result = envios.reenviar_correo(
                client,
                thread_id=thread_id,
                email_id=email_id,
                post_data=request.POST,
                archivos=archivos,
                borrador=borrador,
                original=original,
                actor=request.user,
            )
            if ok:
                messages.success(request, "Correo reenviado.")
                return redirect("correo:hilo", thread_id=thread_id)
            extra_error = {
                "error": error,
                "forward_attachments": (original.get("attachments") or [])
                if original
                else [],
            }
            if borrador is not None:
                extra_error["draft_id"] = str(borrador.pk)
                extra_error["borrador_adjuntos"] = list(borrador.adjuntos.all())
            return _plantilla_redactar(
                request, modo, thread_id, email_id, original=original, **extra_error
            )

        ok, error, _result = envios.enviar_nuevo_o_respuesta(
            client,
            modo=modo,
            thread_id=thread_id or "",
            email_id=email_id or "",
            post_data=request.POST,
            archivos=archivos,
            borrador=borrador,
            original=original,
            actor=request.user,
        )
        if ok:
            messages.success(request, "Correo enviado.")
            if modo == "responder":
                return redirect("correo:hilo", thread_id=thread_id)
            return redirect("correo:bandeja")
        extra_error = {"error": error or "No se pudo preparar el envío."}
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
            extra["subject_value"] = envios.reply_subject(original.get("subject") or "")
    elif modo == "reenviar" and original:
        extra.update(
            {
                "forward_attachments": original.get("attachments") or [],
            }
        )
        if not borrador or not borrador.asunto:
            extra["subject_value"] = envios.forward_subject(original.get("subject") or "")
    return _plantilla_redactar(
        request, modo, thread_id, email_id, original=original, **extra
    )


@superuser_required
@require_POST
def descartar_borrador(request, draft_id):
    if str(draft_id).isdigit():
        borrador = BorradorCorreo.objects.filter(
            pk=int(draft_id), oculto=False
        ).first()
        if borrador:
            borradores.descartar_borrador(borrador, actor=request.user)
            messages.success(request, "Borrador descartado.")
            return redirect(
                _next_url(request, reverse("correo:bandeja") + "?carpeta=borradores")
            )
    return redirect(_next_url(request, reverse("correo:bandeja")))


@superuser_required
@require_POST
def ocultar_borrador(request, draft_id):
    """Oculta un borrador de la carpeta Borradores sin borrar sus datos."""
    borrador = get_object_or_404(BorradorCorreo, pk=draft_id, oculto=False)
    borradores.ocultar_borrador(borrador, actor=request.user)
    messages.success(
        request,
        "Borrador oculto. No se eliminó; puedes reactivarlo desde el admin.",
    )
    return redirect(
        _next_url(request, reverse("correo:bandeja") + "?carpeta=borradores")
    )


@superuser_required
@require_POST
def ocultar_hilo_papelera(request, thread_id):
    """Oculta un hilo de la carpeta Papelera sin borrarlo de Resend."""
    ocultos.ocultar_hilo(
        thread_id,
        asunto=request.POST.get("asunto", ""),
        remitente=request.POST.get("remitente", ""),
        actor=request.user,
        origen="panel",
    )
    messages.success(
        request,
        "Correo oculto de la papelera. No se eliminó; puedes reactivarlo desde el admin.",
    )
    return redirect(
        _next_url(request, reverse("correo:bandeja") + "?carpeta=trash")
    )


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
                error = hilos.crear_etiqueta(
                    client,
                    request.POST.get("nombre", ""),
                    request.POST.get("color", "#E39A4C").strip(),
                    actor=request.user,
                )
                if error:
                    messages.error(request, error)
                else:
                    messages.success(request, "Etiqueta creada.")
            elif accion == "eliminar":
                label_id = request.POST.get("label_id", "")
                if label_id:
                    hilos.eliminar_etiqueta(client, label_id, actor=request.user)
                    messages.success(request, "Etiqueta eliminada.")
        except ResendError as exc:
            messages.error(request, exc.message)
        return redirect("correo:etiquetas")
    labels = []
    error = ""
    try:
        labels = labels_seguras(client.list_labels().get("data", []))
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
    return get_object_or_404(AdjuntoEntrante, pk=adjunto_id)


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
    adjuntos_service.registrar_descarga(adjunto, actor=request.user)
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
    if mime_type not in {
        "image/png",
        "image/jpeg",
        "image/gif",
        "image/webp",
        "image/bmp",
    }:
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
                data,
                mime.safe_filename(uploaded.name),
                getattr(uploaded, "content_type", ""),
            )
    elif request.GET.get("adjunto"):
        adjunto = get_object_or_404(AdjuntoEntrante, pk=request.GET["adjunto"])
        resultado = analysis.analizar_adjunto(adjunto)
    return _panel(
        request,
        "correo/archivos.html",
        "archivos",
        resultado=resultado,
        adjunto=adjunto,
        error=error,
        recientes=selectors.adjuntos_recientes(),
        max_legible=analysis.tamano_legible(settings.PRIVATE_MAIL_MAX_BYTES),
    )


@superuser_required
@require_POST
def adjunto_importar_ics(request, adjunto_id):
    adjunto = _adjunto_o_404(adjunto_id)
    creados = agenda.importar_eventos_ics(adjunto, actor=request.user)
    if not creados:
        messages.error(request, "El archivo no contiene eventos de calendario válidos.")
        return redirect(f"{reverse('correo:archivos')}?adjunto={adjunto.pk}")
    messages.success(
        request,
        f"{creados} evento{'s' if creados != 1 else ''} importado{'s' if creados != 1 else ''} al calendario.",
    )
    return redirect("correo:calendario")


# ---------------------------------------------------------------------------
# Proxy de imágenes remotas y webhooks
# ---------------------------------------------------------------------------


@superuser_required
def imagen_remota(request):
    status, data, content_type = imagenes.descargar_imagen_remota(
        request.GET.get("url", "")
    )
    if status != 200:
        return HttpResponse(status=status)
    resp = HttpResponse(data, content_type=content_type)
    resp["Cache-Control"] = "private, max-age=600"
    resp["X-Content-Type-Options"] = "nosniff"
    return resp


@csrf_exempt
@require_POST
def webhook_resend(request):
    status, payload = webhooks.procesar_webhook_resend(request.headers, request.body)
    return JsonResponse(payload, status=status)


@csrf_exempt
@require_POST
def webhook_inbound(request):
    raw = request.read(settings.PRIVATE_MAIL_MAX_BYTES + 1)
    status, payload = webhooks.procesar_webhook_inbound(request.headers, raw)
    return JsonResponse(payload, status=status)


# ---------------------------------------------------------------------------
# Contactos
# ---------------------------------------------------------------------------


@superuser_required
def contactos(request):
    q = request.GET.get("q", "").strip()
    return _panel(
        request,
        "correo/contactos.html",
        "contactos",
        contactos=selectors.contactos_busqueda(q),
        q=q,
    )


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
    return _panel(
        request,
        "correo/contacto_form.html",
        "contactos",
        form=form,
        contacto=contacto,
        tareas_rel=selectors.tareas_de_contacto(contacto),
        eventos_rel=selectors.eventos_de_contacto(contacto),
        busqueda_hilos=url_quote(contacto.email) if contacto else "",
    )


@superuser_required
@require_POST
def contacto_eliminar(request, pk):
    contacto = get_object_or_404(Contacto, pk=pk)
    agenda.eliminar_contacto(contacto, actor=request.user)
    messages.success(request, "Contacto eliminado.")
    return redirect("correo:contactos")


@superuser_required
@require_POST
def contacto_guardar_remitente(request):
    contacto, created, error = agenda.guardar_remitente(request.POST)
    if error:
        messages.error(request, error)
        return redirect(_next_url(request, reverse("correo:contactos")))
    if created:
        messages.success(request, f"Contacto guardado: {contacto.nombre}.")
    else:
        messages.info(request, "Ese remitente ya está en contactos.")
    return redirect(
        _next_url(request, reverse("correo:contacto_detalle", args=[contacto.pk]))
    )


# ---------------------------------------------------------------------------
# Tareas
# ---------------------------------------------------------------------------


@superuser_required
def tareas(request):
    return _panel(
        request,
        "correo/tareas.html",
        "tareas",
        **selectors.contexto_tareas(request.GET.get("filtro", "pendientes")),
    )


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
                contacto = selectors.contacto_por_email(request.GET["contacto"])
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
    agenda.alternar_tarea(tarea, actor=request.user)
    return redirect(_next_url(request, reverse("correo:tareas")))


@superuser_required
@require_POST
def tarea_eliminar(request, pk):
    tarea = get_object_or_404(Tarea, pk=pk)
    agenda.eliminar_tarea(tarea, actor=request.user)
    messages.success(request, "Tarea eliminada.")
    return redirect(_next_url(request, reverse("correo:tareas")))


# ---------------------------------------------------------------------------
# Calendario
# ---------------------------------------------------------------------------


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
    contexto = selectors.contexto_calendario(anio, mes, hoy_local=hoy_local)
    return _panel(request, "correo/calendario.html", "calendario", **contexto)


@superuser_required
def evento_editar(request, pk=None):
    evento = get_object_or_404(EventoCalendario, pk=pk) if pk else None
    if request.method == "POST":
        form = EventoForm(request.POST, instance=evento)
        if form.is_valid():
            saved = form.save()
            messages.success(request, "Evento guardado.")
            local = timezone.localtime(saved.inicio)
            return redirect(
                f"{reverse('correo:calendario')}?anio={local.year}&mes={local.month}"
            )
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
                            parsed = timezone.make_aware(
                                parsed, timezone.get_current_timezone()
                            )
                        initial[key] = timezone.localtime(parsed).strftime("%Y-%m-%dT%H:%M")
                    except ValueError:
                        pass
            if request.GET.get("contacto"):
                contacto = selectors.contacto_por_email(request.GET["contacto"])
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
    agenda.eliminar_evento(evento, actor=request.user)
    messages.success(request, "Evento eliminado.")
    return redirect(
        f"{reverse('correo:calendario')}?anio={local.year}&mes={local.month}"
    )


@superuser_required
def evento_ics(request, pk):
    evento = get_object_or_404(EventoCalendario, pk=pk)
    contenido, filename = agenda.generar_ics(evento)
    response = HttpResponse(contenido, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
