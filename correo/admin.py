from django.contrib import admin

from .models import (
    AdjuntoBorrador,
    AdjuntoEntrante,
    Auditoria,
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
    list_display = ("asunto", "modo", "to_texto", "actualizado")
    list_filter = ("modo",)
    inlines = [AdjuntoBorradorInline]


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
