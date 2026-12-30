from django.urls import path

from . import views

app_name = "correo"

urlpatterns = [
    path("", views.hoy, name="hoy"),
    path("visitas/", views.visitas, name="visitas"),
    path("login/", views.PanelLoginView.as_view(), name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("sesion/extender/", views.extender_sesion, name="extender_sesion"),
    path("correo/", views.bandeja, name="bandeja"),
    path("correo/hilo/<str:thread_id>/", views.hilo, name="hilo"),
    path("correo/redactar/", views.componer, {"modo": "nuevo"}, name="redactar"),
    path(
        "correo/responder/<str:thread_id>/<str:email_id>/",
        views.componer,
        {"modo": "responder"},
        name="responder",
    ),
    path(
        "correo/reenviar/<str:thread_id>/<str:email_id>/",
        views.componer,
        {"modo": "reenviar"},
        name="reenviar",
    ),
    path(
        "correo/borrador/<str:draft_id>/descartar/",
        views.descartar_borrador,
        name="descartar_borrador",
    ),
    path(
        "correo/borrador/<int:draft_id>/ocultar/",
        views.ocultar_borrador,
        name="ocultar_borrador",
    ),
    path(
        "correo/papelera/<str:thread_id>/ocultar/",
        views.ocultar_hilo_papelera,
        name="ocultar_hilo_papelera",
    ),
    path("correo/etiquetas/", views.etiquetas, name="etiquetas"),
    path("correo/firma/", views.firma_correo, name="firma"),
    path("correo/cuota/", views.cuota_json, name="cuota"),
    path("correo/imagen/", views.imagen_remota, name="imagen_remota"),
    path(
        "correo/adjunto/<int:adjunto_id>/descargar/",
        views.adjunto_descargar,
        name="adjunto_descargar",
    ),
    path(
        "correo/adjunto/<int:adjunto_id>/ver/",
        views.adjunto_ver,
        name="adjunto_ver",
    ),
    path(
        "correo/adjunto/<int:adjunto_id>/importar-ics/",
        views.adjunto_importar_ics,
        name="adjunto_importar_ics",
    ),
    path("correo/webhooks/resend/", views.webhook_resend, name="webhook_resend"),
    path("correo/webhooks/inbound/", views.webhook_inbound, name="webhook_inbound"),
    path("archivos/", views.archivos, name="archivos"),
    path("contactos/", views.contactos, name="contactos"),
    path("contactos/nuevo/", views.contacto_editar, name="contacto_nuevo"),
    path("contactos/<int:pk>/", views.contacto_editar, name="contacto_detalle"),
    path("contactos/<int:pk>/eliminar/", views.contacto_eliminar, name="contacto_eliminar"),
    path(
        "contactos/guardar-remitente/",
        views.contacto_guardar_remitente,
        name="contacto_guardar_remitente",
    ),
    path("tareas/", views.tareas, name="tareas"),
    path("tareas/nueva/", views.tarea_editar, name="tarea_nueva"),
    path("tareas/<int:pk>/editar/", views.tarea_editar, name="tarea_editar"),
    path("tareas/<int:pk>/alternar/", views.tarea_alternar, name="tarea_alternar"),
    path("tareas/<int:pk>/eliminar/", views.tarea_eliminar, name="tarea_eliminar"),
    path("calendario/", views.calendario, name="calendario"),
    path("calendario/nuevo/", views.evento_editar, name="evento_nuevo"),
    path("calendario/<int:pk>/editar/", views.evento_editar, name="evento_editar"),
    path("calendario/<int:pk>/eliminar/", views.evento_eliminar, name="evento_eliminar"),
    path("calendario/<int:pk>/ics/", views.evento_ics, name="evento_ics"),
]
