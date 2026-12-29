"""Modelos del panel privado de correo, agenda, contactos y tareas."""

from django.db import models
from django.utils import timezone


class Contacto(models.Model):
    nombre = models.CharField("nombre", max_length=120)
    email = models.EmailField("correo", max_length=160, unique=True)
    telefono = models.CharField("teléfono", max_length=40, blank=True, default="")
    organizacion = models.CharField(
        "organización", max_length=120, blank=True, default=""
    )
    etiquetas = models.CharField(
        "etiquetas",
        max_length=200,
        blank=True,
        default="",
        help_text="Separadas por comas.",
    )
    notas = models.TextField("notas", blank=True, default="")
    favorito = models.BooleanField("favorito", default=False)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-favorito", "nombre"]
        verbose_name = "contacto"
        verbose_name_plural = "contactos"

    def __str__(self):
        return f"{self.nombre} <{self.email}>"


class Tarea(models.Model):
    PRIORIDAD_BAJA = "baja"
    PRIORIDAD_MEDIA = "media"
    PRIORIDAD_ALTA = "alta"
    PRIORIDADES = [
        (PRIORIDAD_BAJA, "Baja"),
        (PRIORIDAD_MEDIA, "Media"),
        (PRIORIDAD_ALTA, "Alta"),
    ]

    titulo = models.CharField("título", max_length=180)
    notas = models.TextField("notas", blank=True, default="")
    vence = models.DateField("vence", null=True, blank=True)
    prioridad = models.CharField(
        "prioridad", max_length=8, choices=PRIORIDADES, default=PRIORIDAD_MEDIA
    )
    completada = models.BooleanField("completada", default=False)
    completada_en = models.DateTimeField(null=True, blank=True)
    hilo_id = models.CharField(max_length=80, blank=True, default="")
    hilo_asunto = models.CharField(max_length=255, blank=True, default="")
    contacto = models.ForeignKey(
        Contacto,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="tareas",
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["completada", "vence", "-creado"]
        verbose_name = "tarea"
        verbose_name_plural = "tareas"

    def __str__(self):
        return self.titulo

    def save(self, *args, **kwargs):
        if self.completada and not self.completada_en:
            self.completada_en = timezone.now()
        elif not self.completada:
            self.completada_en = None
        super().save(*args, **kwargs)

    @property
    def vencida(self):
        return bool(
            not self.completada and self.vence and self.vence < timezone.localdate()
        )


class EventoCalendario(models.Model):
    titulo = models.CharField("título", max_length=180)
    descripcion = models.TextField("descripción", blank=True, default="")
    ubicacion = models.CharField("ubicación", max_length=200, blank=True, default="")
    inicio = models.DateTimeField("inicio")
    fin = models.DateTimeField("fin", null=True, blank=True)
    todo_el_dia = models.BooleanField("todo el día", default=False)
    contacto = models.ForeignKey(
        Contacto,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="eventos",
    )
    hilo_id = models.CharField(max_length=80, blank=True, default="")
    hilo_asunto = models.CharField(max_length=255, blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["inicio"]
        verbose_name = "evento de calendario"
        verbose_name_plural = "eventos de calendario"

    def __str__(self):
        return self.titulo

    @property
    def fin_efectivo(self):
        return self.fin or self.inicio


class MensajeEntrante(models.Model):
    """Copia local de un correo recibido (webhook del Worker de Cloudflare)."""

    message_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    remitente = models.CharField(max_length=320, blank=True, default="")
    destinatarios = models.TextField(blank=True, default="")
    asunto = models.CharField(max_length=500, blank=True, default="")
    fecha = models.DateTimeField(null=True, blank=True)
    tamano = models.PositiveIntegerField(default=0)
    cuerpo_texto = models.TextField(blank=True, default="")
    cuerpo_html = models.TextField(blank=True, default="")
    envelope_from = models.CharField(max_length=320, blank=True, default="")
    envelope_to = models.CharField(max_length=320, blank=True, default="")
    archivo_crudo = models.CharField(max_length=500, blank=True, default="")
    huella = models.CharField(max_length=64, blank=True, default="", db_index=True)
    es_confirmacion_lectura = models.BooleanField(default=False)
    original_message_id = models.CharField(max_length=255, blank=True, default="")
    disposicion = models.CharField(max_length=200, blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "-creado"]
        verbose_name = "mensaje entrante (copia local)"
        verbose_name_plural = "mensajes entrantes (copia local)"

    def __str__(self):
        return self.asunto or self.message_id or str(self.pk)


class AdjuntoEntrante(models.Model):
    mensaje = models.ForeignKey(
        MensajeEntrante, on_delete=models.CASCADE, related_name="adjuntos"
    )
    nombre = models.CharField(max_length=255)
    content_type = models.CharField(max_length=160, blank=True, default="")
    tamano = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True, default="")
    ruta = models.CharField(max_length=500, blank=True, default="")
    analisis_json = models.JSONField(default=dict, blank=True)
    analizado_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre", "id"]
        verbose_name = "adjunto entrante"
        verbose_name_plural = "adjuntos entrantes"

    def __str__(self):
        return self.nombre


class EnvioCorreo(models.Model):
    """Seguimiento de un correo enviado desde el panel o el Inbox."""

    ESTADO_ENVIADO = "enviado"
    ESTADO_ENTREGADO = "entregado"
    ESTADO_RETRASADO = "retrasado"
    ESTADO_REBOTADO = "rebotado"
    ESTADO_FALLIDO = "fallido"
    ESTADO_SUPRIMIDO = "suprimido"
    ESTADOS = [
        (ESTADO_ENVIADO, "Enviado"),
        (ESTADO_ENTREGADO, "Entregado"),
        (ESTADO_RETRASADO, "Retrasado"),
        (ESTADO_REBOTADO, "Rebotado"),
        (ESTADO_FALLIDO, "Fallido"),
        (ESTADO_SUPRIMIDO, "Suprimido"),
    ]

    resend_email_id = models.CharField(max_length=120, unique=True)
    thread_id = models.CharField(max_length=80, blank=True, default="", db_index=True)
    message_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    destinatarios = models.TextField(blank=True, default="")
    asunto = models.CharField(max_length=300, blank=True, default="")
    origen = models.CharField(max_length=20, blank=True, default="")
    estado = models.CharField(max_length=16, choices=ESTADOS, default=ESTADO_ENVIADO)
    lectura_solicitada = models.BooleanField(default=False)
    lectura_confirmada_en = models.DateTimeField(null=True, blank=True)
    lectura_detalle = models.CharField(max_length=200, blank=True, default="")
    abierto_en = models.DateTimeField(null=True, blank=True)
    ultima_apertura_en = models.DateTimeField(null=True, blank=True)
    aperturas = models.PositiveIntegerField(default=0)
    enviado_en = models.DateTimeField(default=timezone.now)
    entregado_en = models.DateTimeField(null=True, blank=True)
    rebotado_en = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-enviado_en", "-id"]
        verbose_name = "envío de correo"
        verbose_name_plural = "envíos de correo"

    def __str__(self):
        return f"{self.asunto or self.resend_email_id} ({self.estado})"


class EventoCorreo(models.Model):
    """Evento individual de la línea de tiempo de un correo."""

    DIRECCIONES = [("enviado", "Enviado"), ("recibido", "Recibido")]
    TIPOS = [
        ("enviado", "Enviado"),
        ("entregado", "Entregado"),
        ("retrasado", "Retrasado"),
        ("rebotado", "Rebotado"),
        ("fallido", "Fallido"),
        ("suprimido", "Suprimido"),
        ("abierto", "Abierto (estimado)"),
        ("clic", "Clic en enlace"),
        ("lectura_solicitada", "Confirmación de lectura solicitada"),
        ("lectura_confirmada", "Lectura confirmada por el destinatario"),
        ("recibido", "Recibido"),
        ("copia_local", "Copia local guardada"),
        ("leido_panel", "Leído en el panel"),
        ("respondido", "Respondido"),
    ]

    envio = models.ForeignKey(
        EnvioCorreo,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="eventos",
    )
    thread_id = models.CharField(max_length=80, blank=True, default="", db_index=True)
    resend_email_id = models.CharField(max_length=120, blank=True, default="", db_index=True)
    message_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    direccion = models.CharField(max_length=10, choices=DIRECCIONES, default="enviado")
    tipo = models.CharField(max_length=24, choices=TIPOS)
    ocurrido = models.DateTimeField(default=timezone.now, db_index=True)
    detalle = models.CharField(max_length=300, blank=True, default="")
    origen = models.CharField(max_length=30, blank=True, default="")
    externo_id = models.CharField(max_length=180, blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ocurrido", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["externo_id", "tipo"],
                condition=~models.Q(externo_id=""),
                name="correo_evento_correo_externo_unico",
            )
        ]
        verbose_name = "evento de correo"
        verbose_name_plural = "eventos de correo"

    def __str__(self):
        return f"{self.get_tipo_display()} {self.ocurrido:%Y-%m-%d %H:%M}"


class EventoCuota(models.Model):
    TIPO_ENVIADO = "enviado"
    TIPO_RECIBIDO = "recibido"
    TIPOS = [(TIPO_ENVIADO, "Enviado"), (TIPO_RECIBIDO, "Recibido")]

    tipo = models.CharField(max_length=10, choices=TIPOS)
    origen = models.CharField(max_length=40, blank=True, default="")
    externo_id = models.CharField(max_length=160, blank=True, default="")
    cantidad = models.PositiveSmallIntegerField(default=1)
    ocurrido = models.DateTimeField(default=timezone.now, db_index=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-ocurrido"]
        constraints = [
            models.UniqueConstraint(
                fields=["externo_id", "tipo"],
                condition=~models.Q(externo_id=""),
                name="correo_evento_cuota_externo_unico",
            )
        ]
        verbose_name = "evento de cuota"
        verbose_name_plural = "eventos de cuota"

    def __str__(self):
        return f"{self.get_tipo_display()} x{self.cantidad} ({self.origen})"


class EventoWebhook(models.Model):
    event_id = models.CharField(max_length=160, unique=True)
    tipo = models.CharField(max_length=80, blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "evento de webhook"
        verbose_name_plural = "eventos de webhook"

    def __str__(self):
        return f"{self.tipo} {self.event_id}"
