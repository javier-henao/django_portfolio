from django.contrib import admin
from django.utils import timezone

from .models import (
    AdjuntoBorrador,
    AdjuntoEntrante,
    Auditoria,
    BorradorCorreo,
    Contacto,
    CorreoOculto,
    EnvioCorreo,
    EventoCalendario,
    EventoCorreo,
    EventoCuota,
    EventoWebhook,
    FirmaCorreo,
    MensajeEntrante,
    Tarea,
)
from .services import auditoria as auditoria_service
from .services import borradores as borradores_service
from .services import ocultos as ocultos_service


@admin.register(Contacto)
class ContactoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "email", "organizacion", "favorito")
    search_fields = ("nombre", "email", "organizacion")


@admin.register(Tarea)
class TareaAdmin(admin.ModelAdmin):
    list_display = ("titulo", "vence", "prioridad", "completada", "contacto")
    list_filter = ("completada", "prioridad")


@admin.register(EventoCalendario)
class EventoCalendarioAdmin(admin.ModelAdmin):
    list_display = ("titulo", "inicio", "fin", "todo_el_dia", "ubicacion")
    date_hierarchy = "inicio"


class AdjuntoInline(admin.TabularInline):
    model = AdjuntoEntrante
    extra = 0
    readonly_fields = ("nombre", "content_type", "tamano", "sha256", "analizado_en")


@admin.register(MensajeEntrante)
class MensajeEntranteAdmin(admin.ModelAdmin):
    list_display = ("asunto", "remitente", "fecha", "tamano", "creado")
    search_fields = ("asunto", "remitente", "message_id")
    inlines = [AdjuntoInline]


@admin.register(EventoCuota)
class EventoCuotaAdmin(admin.ModelAdmin):
    list_display = ("tipo", "cantidad", "origen", "ocurrido", "externo_id")
    list_filter = ("tipo", "origen")


@admin.register(EventoWebhook)
class EventoWebhookAdmin(admin.ModelAdmin):
    list_display = ("event_id", "tipo", "creado")
    search_fields = ("event_id", "tipo")


class EventoCorreoInline(admin.TabularInline):
    model = EventoCorreo
    extra = 0
    readonly_fields = ("tipo", "ocurrido", "detalle", "origen")


@admin.register(EnvioCorreo)
class EnvioCorreoAdmin(admin.ModelAdmin):
    list_display = ("asunto", "destinatarios", "estado", "enviado_en", "lectura_solicitada", "lectura_confirmada_en")
    list_filter = ("estado", "origen", "lectura_solicitada")
    search_fields = ("asunto", "destinatarios", "resend_email_id", "message_id")
    inlines = [EventoCorreoInline]


@admin.register(EventoCorreo)
class EventoCorreoAdmin(admin.ModelAdmin):
    list_display = ("tipo", "direccion", "ocurrido", "detalle", "origen")
    list_filter = ("tipo", "direccion", "origen")


@admin.register(FirmaCorreo)
class FirmaCorreoAdmin(admin.ModelAdmin):
    list_display = ("linea1", "linea2", "actualizado")


class AdjuntoBorradorInline(admin.TabularInline):
    model = AdjuntoBorrador
    extra = 0
    readonly_fields = ("nombre", "content_type", "tamano", "creado")


@admin.register(BorradorCorreo)
class BorradorCorreoAdmin(admin.ModelAdmin):
    list_display = ("asunto", "modo", "to_texto", "oculto", "oculto_en", "actualizado")
    list_filter = ("modo", "oculto")
    readonly_fields = ("oculto_en",)
    inlines = [AdjuntoBorradorInline]
    actions = ["ocultar_seleccionados", "reactivar_seleccionados"]

    @admin.action(description="Ocultar borradores seleccionados (sin eliminarlos)")
    def ocultar_seleccionados(self, request, queryset):
        total = 0
        for borrador in queryset:
            if borradores_service.ocultar_borrador(borrador, actor=request.user, origen="admin"):
                total += 1
        self.message_user(request, f"{total} borrador(es) oculto(s) sin eliminar.")

    @admin.action(description="Reactivar borradores seleccionados")
    def reactivar_seleccionados(self, request, queryset):
        total = 0
        for borrador in queryset:
            if borradores_service.reactivar_borrador(borrador, actor=request.user, origen="admin"):
                total += 1
        self.message_user(request, f"{total} borrador(es) reactivado(s).")

    def save_model(self, request, obj, form, change):
        cambio_oculto = change and "oculto" in form.changed_data
        if obj.oculto:
            if not obj.oculto_en:
                obj.oculto_en = timezone.now()
        else:
            obj.oculto_en = None
        super().save_model(request, obj, form, change)
        if cambio_oculto:
            auditoria_service.registrar(
                request.user,
                accion=(
                    "correo.borrador.ocultar"
                    if obj.oculto
                    else "correo.borrador.reactivar"
                ),
                objeto_tipo="BorradorCorreo",
                objeto_id=obj.pk,
                resumen=(obj.asunto or obj.to_texto or f"Borrador #{obj.pk}")[:255],
                metadatos={"origen": "admin"},
            )


@admin.register(CorreoOculto)
class CorreoOcultoAdmin(admin.ModelAdmin):
    """Hilos de la papelera ocultos en el panel; se pueden reactivar aquí."""

    list_display = (
        "asunto",
        "remitente",
        "thread_id",
        "oculto",
        "oculto_en",
        "reactivado_en",
    )
    list_filter = ("oculto",)
    search_fields = ("thread_id", "asunto", "remitente")
    readonly_fields = ("oculto_en", "reactivado_en", "creado", "actualizado")
    actions = ["reactivar_seleccionados", "ocultar_seleccionados"]

    @admin.action(description="Reactivar en la papelera (mostrar de nuevo en el panel)")
    def reactivar_seleccionados(self, request, queryset):
        total = 0
        for registro in queryset:
            if ocultos_service.reactivar_correo_oculto(
                registro, actor=request.user, origen="admin"
            ):
                total += 1
        self.message_user(request, f"{total} correo(s) reactivado(s) en la papelera.")

    @admin.action(description="Ocultar de nuevo en la papelera (sin eliminarlos)")
    def ocultar_seleccionados(self, request, queryset):
        total = 0
        for registro in queryset:
            ocultos_service.ocultar_hilo(
                registro.thread_id,
                asunto=registro.asunto,
                remitente=registro.remitente,
                actor=request.user,
                origen="admin",
            )
            total += 1
        self.message_user(request, f"{total} correo(s) oculto(s) sin eliminar.")

    def save_model(self, request, obj, form, change):
        cambio_oculto = change and "oculto" in form.changed_data
        super().save_model(request, obj, form, change)
        if cambio_oculto:
            auditoria_service.registrar(
                request.user,
                accion=(
                    "correo.papelera.ocultar"
                    if obj.oculto
                    else "correo.papelera.reactivar"
                ),
                objeto_tipo="CorreoOculto",
                objeto_id=obj.pk,
                resumen=(obj.asunto or obj.thread_id)[:255],
                metadatos={"origen": "admin"},
            )


@admin.register(Auditoria)
class AuditoriaAdmin(admin.ModelAdmin):
    """Vista de solo lectura: la auditoría es inmutable."""

    list_display = ("creado", "actor", "accion", "objeto_tipo", "objeto_id", "resumen")
    list_filter = ("accion", "objeto_tipo")
    search_fields = ("accion", "objeto_tipo", "objeto_id", "resumen", "actor__username")
    readonly_fields = (
        "actor",
        "accion",
        "objeto_tipo",
        "objeto_id",
        "resumen",
        "metadatos",
        "creado",
    )
    date_hierarchy = "creado"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
