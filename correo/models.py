"""Modelos del panel privado de correo, agenda, contactos y tareas."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone


class Contacto(models.Model):
    nombre = models.CharField("nombre", max_length=120)
    email = models.EmailField("correo", max_length=160)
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
        constraints = [
            # El correo es único sin distinguir mayúsculas ni espacios.
            models.UniqueConstraint(
                Lower("email"),
                name="correo_contacto_email_ci_uniq",
            ),
        ]

    def __str__(self):
        return f"{self.nombre} <{self.email}>"

    def clean(self):
        super().clean()
        self.email = (self.email or "").strip().lower()
        if self.email:
            duplicados = Contacto.objects.filter(email=self.email)
            if self.pk:
                duplicados = duplicados.exclude(pk=self.pk)
            if duplicados.exists():
                raise ValidationError(
                    {"email": "Ya existe un contacto con ese correo electrónico."}
                )

    def save(self, *args, **kwargs):
        self.email = (self.email or "").strip().lower()
        return super().save(*args, **kwargs)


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
        indexes = [
            models.Index(fields=["inicio"], name="correo_evento_inicio_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(fin__isnull=True) | Q(fin__gte=F("inicio")),
                name="correo_evento_fin_gte_inicio",
            ),
        ]

    def __str__(self):
        return self.titulo

    def clean(self):
        super().clean()
        if self.inicio and self.fin and self.fin < self.inicio:
            raise ValidationError({"fin": "El fin debe ser posterior al inicio."})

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
        constraints = [
            # Idempotencia de la copia local del Worker: un mismo Message-ID
            # para un mismo destinatario de sobre solo se guarda una vez.
            models.UniqueConstraint(
                fields=["message_id", "envelope_to"],
                condition=~Q(message_id=""),
                name="correo_entrante_msg_envio_uniq",
            ),
            models.UniqueConstraint(
                fields=["huella", "envelope_to"],
                condition=Q(message_id=""),
                name="correo_entrante_huella_uniq",
            ),
        ]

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
        indexes = [
            models.Index(fields=["estado", "enviado_en"], name="correo_envio_estado_idx"),
            models.Index(fields=["thread_id", "enviado_en"], name="correo_envio_hilo_idx"),
        ]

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
        indexes = [
            models.Index(fields=["envio", "ocurrido"], name="correo_evento_envio_idx"),
            models.Index(fields=["thread_id", "ocurrido"], name="correo_evento_hilo_idx"),
            models.Index(fields=["resend_email_id", "tipo"], name="correo_evento_email_idx"),
        ]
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


class FirmaCorreo(models.Model):
    """Firma editable que se añade al final de los correos salientes."""

    linea1 = models.CharField("línea 1", max_length=200, blank=True, default="")
    linea2 = models.CharField("línea 2", max_length=200, blank=True, default="")
    enlaces = models.JSONField("enlaces", default=list, blank=True)
    icono_linkedin = models.BooleanField(default=True)
    icono_github = models.BooleanField(default=True)
    icono_web = models.BooleanField(default=True)
    icono_email = models.BooleanField(default=True)
    icono_whatsapp = models.BooleanField(default=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "firma de correo"
        verbose_name_plural = "firmas de correo"

    def __str__(self):
        return self.linea1 or "Firma de correo"

    @classmethod
    def load(cls):
        existing = cls.objects.first()
        if existing:
            return existing
        from django.conf import settings as dj_settings

        from portfolio.models import Profile

        site = Profile.load()
        host = getattr(dj_settings, "CANONICAL_HOST", "javierhenao.com") or "javierhenao.com"
        anio = timezone.localdate().year
        linea1 = f"© {anio} {site.name}"
        if site.role:
            linea1 += f" · {site.role}"
        enlaces = [{"texto": host, "url": f"https://{host}"}]
        if site.github_url:
            enlaces.append({"texto": "GitHub", "url": site.github_url})
        if site.linkedin_url:
            enlaces.append({"texto": "LinkedIn", "url": site.linkedin_url})
        if site.whatsapp_link:
            enlaces.append({"texto": "WhatsApp", "url": site.whatsapp_link})
        if site.contact_email:
            enlaces.append({"texto": "Contacto", "url": f"mailto:{site.contact_email}"})
        return cls(
            pk=1,
            linea1=linea1[:200],
            linea2=(site.location or "El Cerrito, Valle del Cauca · Colombia")[:200],
            enlaces=enlaces,
            icono_linkedin=bool(site.linkedin_url),
            icono_github=bool(site.github_url),
            icono_web=True,
            icono_email=bool(site.contact_email),
            icono_whatsapp=bool(site.whatsapp_link),
        )

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def enlaces_validos(self):
        validos = []
        for item in self.enlaces or []:
            if not isinstance(item, dict):
                continue
            texto = str(item.get("texto") or "").strip()[:80]
            url = str(item.get("url") or "").strip()
            if not texto or not url:
                continue
            if not url.startswith(("https://", "http://", "mailto:")):
                continue
            validos.append({"texto": texto, "url": url})
        return validos[:5]

    ICONOS = {
        "linkedin": ("icono-linkedin.png", "LinkedIn", "icono_linkedin"),
        "github": ("icono-github.png", "GitHub", "icono_github"),
        "web": ("icono-web.png", "Sitio web", "icono_web"),
        "whatsapp": ("icono-whatsapp.png", "WhatsApp", "icono_whatsapp"),
        "email": ("icono-email.png", "Correo electrónico", "icono_email"),
    }

    @staticmethod
    def tipo_icono_para_enlace(enlace: dict) -> str:
        """Determina el icono que corresponde a un enlace según su URL/texto."""
        texto = (enlace.get("texto") or "").lower()
        url = (enlace.get("url") or "").strip().lower()
        if url.startswith("mailto:"):
            return "email"
        if "linkedin" in texto or "linkedin.com" in url:
            return "linkedin"
        if "github" in texto or "github.com" in url:
            return "github"
        if (
            "whatsapp" in texto
            or "wa.me" in url
            or "whatsapp.com" in url
            or "whatsapp:" in url
        ):
            return "whatsapp"
        if url.startswith(("http://", "https://")):
            return "web"
        return ""

    def iconos_para_enlaces(self) -> list[dict]:
        """Iconos activos en el mismo orden en que aparecen los enlaces.

        Cada enlace recibe el icono de su tipo (LinkedIn, GitHub, web o correo)
        si está marcado en la firma. Así, si los enlaces se reordenan, los
        iconos se muestran exactamente en ese nuevo orden.
        """
        iconos = []
        for enlace in self.enlaces_validos():
            tipo = self.tipo_icono_para_enlace(enlace)
            if not tipo:
                continue
            archivo, alt, campo = self.ICONOS[tipo]
            if not getattr(self, campo, False):
                continue
            iconos.append(
                {
                    "tipo": tipo,
                    "archivo": archivo,
                    "alt": alt,
                    "url": enlace["url"],
                    "texto": enlace["texto"],
                }
            )
        return iconos

    def render_html(self, absolute: bool = True) -> str:
        import html as html_lib

        from django.conf import settings as dj_settings
        from django.templatetags.static import static

        host = getattr(dj_settings, "CANONICAL_HOST", "javierhenao.com") or "javierhenao.com"
        base = f"https://{host}" if absolute else ""
        esc = html_lib.escape
        enlaces = self.enlaces_validos()
        links_html = ' <span style="color:#9ca3af;">|</span> '.join(
            f'<a href="{esc(item["url"], quote=True)}" style="color:#6b7280;text-decoration:underline;">{esc(item["texto"])}</a>'
            for item in enlaces
        )
        filas = []
        if self.linea1:
            filas.append(
                f'<tr><td style="padding:0 0 6px;font-size:13px;line-height:1.5;color:#6b7280;">{esc(self.linea1)}</td></tr>'
            )
        if self.linea2:
            filas.append(
                f'<tr><td style="padding:0 0 14px;font-size:13px;line-height:1.5;color:#6b7280;">{esc(self.linea2)}</td></tr>'
            )
        if links_html:
            filas.append(
                f'<tr><td style="padding:0 0 14px;font-size:13px;line-height:1.6;">{links_html}</td></tr>'
            )
        iconos = []
        # Los iconos siguen el orden de los enlaces superiores, no un orden fijo
        # por tipo. Cada enlace activo aporta su icono en su posición.
        for icono in self.iconos_para_enlaces():
            imagen = f"{base}{static('correo/firma/' + icono['archivo'])}"
            iconos.append(
                f'<td style="padding:0 5px;vertical-align:middle;">'
                f'<a href="{esc(icono["url"], quote=True)}" style="text-decoration:none;">'
                f'<img src="{esc(imagen, quote=True)}" width="36" height="36" alt="{esc(icono["alt"])}" '
                f'style="display:block;width:36px;height:36px;border:0;border-radius:18px;"></a></td>'
            )
        if iconos:
            filas.append(
                '<tr><td style="padding:0;">'
                '<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" '
                'style="margin:0 auto;border-collapse:collapse;"><tr>' + "".join(iconos) + "</tr></table>"
                "</td></tr>"
            )
        if not filas:
            return ""
        return (
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" '
            'style="margin:28px auto 0;border-collapse:collapse;font-family:Arial,Helvetica,sans-serif;'
            'color:#6b7280;text-align:center;max-width:560px;">'
            + "".join(filas)
            + "</table>"
        )

    def render_text(self) -> str:
        lineas = []
        if self.linea1:
            lineas.append(self.linea1)
        if self.linea2:
            lineas.append(self.linea2)
        enlaces = self.enlaces_validos()
        if enlaces:
            lineas.append(" | ".join(f"{item['texto']}: {item['url']}" for item in enlaces))
        return "\n".join(lineas)


class BorradorCorreo(models.Model):
    """Borrador local del compositor: se guarda aunque esté incompleto."""

    MODO_NUEVO = "nuevo"
    MODO_RESPONDER = "responder"
    MODO_REENVIAR = "reenviar"
    MODOS = [
        (MODO_NUEVO, "Nuevo"),
        (MODO_RESPONDER, "Responder"),
        (MODO_REENVIAR, "Reenviar"),
    ]

    modo = models.CharField(max_length=12, choices=MODOS, default=MODO_NUEVO)
    thread_id = models.CharField(max_length=80, blank=True, default="")
    email_id = models.CharField(max_length=80, blank=True, default="")
    to_texto = models.TextField(blank=True, default="")
    cc_texto = models.TextField(blank=True, default="")
    bcc_texto = models.TextField(blank=True, default="")
    asunto = models.CharField(max_length=300, blank=True, default="")
    html = models.TextField(blank=True, default="")
    text = models.TextField(blank=True, default="")
    incluir_firma = models.BooleanField(default=True)
    solicitar_lectura = models.BooleanField(default=False)
    cv_es = models.BooleanField(default=False)
    cv_en = models.BooleanField(default=False)
    oculto = models.BooleanField("oculto", default=False, db_index=True)
    oculto_en = models.DateTimeField("oculto en", null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizado", "-id"]
        verbose_name = "borrador de correo"
        verbose_name_plural = "borradores de correo"

    def __str__(self):
        return self.asunto or self.to_texto or f"Borrador #{self.pk}"


class CorreoOculto(models.Model):
    """Hilo de la papelera oculto en el panel (no se borra de Resend).

    El panel oculta los hilos con ``oculto=True`` de la carpeta Papelera y de
    su contador. Desde el admin se puede desmarcar ``oculto`` o usar la acción
    «Reactivar» para que vuelva a mostrarse; el correo permanece intacto en
    Resend mientras tanto.
    """

    thread_id = models.CharField("ID del hilo", max_length=80, unique=True)
    asunto = models.CharField("asunto", max_length=300, blank=True, default="")
    remitente = models.CharField("remitente", max_length=320, blank=True, default="")
    oculto = models.BooleanField("oculto", default=True, db_index=True)
    oculto_en = models.DateTimeField("oculto desde", null=True, blank=True)
    reactivado_en = models.DateTimeField("reactivado en", null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-oculto_en", "-id"]
        verbose_name = "correo oculto de la papelera"
        verbose_name_plural = "correos ocultos de la papelera"

    def __str__(self):
        return self.asunto or self.thread_id

    def save(self, *args, **kwargs):
        ahora = timezone.now()
        if self.oculto:
            self.reactivado_en = None
            if not self.oculto_en:
                self.oculto_en = ahora
        else:
            self.oculto_en = None
            if not self.reactivado_en:
                self.reactivado_en = ahora
        return super().save(*args, **kwargs)


class AdjuntoBorrador(models.Model):
    borrador = models.ForeignKey(
        BorradorCorreo, on_delete=models.CASCADE, related_name="adjuntos"
    )
    nombre = models.CharField(max_length=255)
    content_type = models.CharField(max_length=160, blank=True, default="")
    tamano = models.PositiveIntegerField(default=0)
    ruta = models.CharField(max_length=500, blank=True, default="")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "adjunto de borrador"
        verbose_name_plural = "adjuntos de borrador"

    def __str__(self):
        return self.nombre


class ContadorCache(models.Model):
    """Caché compartida entre workers para contadores de correo."""

    clave = models.CharField(max_length=120, primary_key=True)
    datos = models.JSONField(default=dict)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "caché de contador"
        verbose_name_plural = "cachés de contadores"

    def __str__(self):
        return self.clave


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


class AuditoriaQuerySet(models.QuerySet):
    """Impide modificar o borrar eventos de auditoría desde el ORM."""

    def update(self, **kwargs):
        raise PermissionError("Los eventos de auditoría son inmutables.")

    def delete(self):
        raise PermissionError("Los eventos de auditoría son inmutables.")


class Auditoria(models.Model):
    """Bitácora append-only de acciones sensibles del panel.

    La inmutabilidad se protege en tres capas: el modelo (save/delete), el
    QuerySet (update/delete masivos) y un trigger de PostgreSQL que bloquea
    UPDATE/DELETE incluso por SQL directo.
    """

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="auditorias_correo",
    )
    accion = models.CharField("acción", max_length=80, db_index=True)
    objeto_tipo = models.CharField("tipo de objeto", max_length=80)
    objeto_id = models.CharField("ID de objeto", max_length=80)
    resumen = models.CharField("resumen", max_length=255, blank=True, default="")
    metadatos = models.JSONField("metadatos", default=dict, blank=True)
    creado = models.DateTimeField("creado", auto_now_add=True, db_index=True)

    objects = AuditoriaQuerySet.as_manager()

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "evento de auditoría"
        verbose_name_plural = "eventos de auditoría"
        indexes = [
            models.Index(
                fields=["objeto_tipo", "objeto_id", "-creado"],
                name="correo_auditoria_obj_idx",
            ),
        ]

    def __str__(self):
        return f"{self.accion} · {self.objeto_tipo}#{self.objeto_id}"

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValueError("Los eventos de auditoría son inmutables.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Los eventos de auditoría son inmutables.")
