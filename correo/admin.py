from django.contrib import admin

from .models import (
    AdjuntoEntrante,
    Contacto,
    EventoCalendario,
    EventoCuota,
    EventoWebhook,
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
