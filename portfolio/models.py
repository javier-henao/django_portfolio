import re
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.fields import CharField, URLField
from django.db.models.fields.files import ImageField
from django.utils.text import slugify


def extract_youtube_id(url: str) -> str:
    """Devuelve el ID de 11 caracteres de una URL de YouTube, o "" si no sirve."""
    if not url:
        return ""
    raw = url.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", raw):
        return raw
    if "://" not in raw:
        raw = "https://" + raw
    try:
        parsed = urlparse(raw)
    except ValueError:
        return ""
    host = (parsed.hostname or "").lower().removeprefix("www.")

    def valid(candidate: str) -> str:
        return candidate if re.fullmatch(r"[A-Za-z0-9_-]{11}", candidate or "") else ""

    if host == "youtu.be":
        return valid(parsed.path.lstrip("/").split("/")[0])
    if host not in {
        "youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube-nocookie.com",
    }:
        return ""
    if parsed.path == "/watch":
        values = parse_qs(parsed.query).get("v") or [""]
        return valid(values[0])
    for prefix in ("/shorts/", "/embed/", "/live/", "/v/"):
        if parsed.path.startswith(prefix):
            return valid(parsed.path[len(prefix) :].split("/")[0])
    return ""


def unique_slug(model, value, fallback="video", max_length=120, exclude_pk=None):
    """Genera un slug único a partir de un texto."""
    base = slugify(value)[:max_length].strip("-") or fallback
    slug = base
    counter = 2
    queryset = model.objects.all()
    if exclude_pk:
        queryset = queryset.exclude(pk=exclude_pk)
    while queryset.filter(slug=slug).exists():
        suffix = f"-{counter}"
        slug = f"{base[: max_length - len(suffix)]}{suffix}"
        counter += 1
    return slug


class Project(models.Model):
    title = CharField(max_length=100)
    description = CharField(max_length=150)
    title_en = CharField("título (inglés)", max_length=100, blank=True, default="")
    description_en = CharField(
        "descripción (inglés)", max_length=150, blank=True, default=""
    )
    image = ImageField(upload_to="portfolio/images")
    url = URLField(blank=True)

    def __str__(self):
        return self.title


class Profile(models.Model):
    """Contenido editable del sitio. Fila única (pk=1)."""

    name = CharField(max_length=80, default="Javier Henao")
    role = CharField(max_length=80, default="Python FullStack Developer")
    role_en = CharField(
        "cargo (inglés)",
        max_length=80,
        blank=True,
        default="Python FullStack Developer",
    )
    hero_sentence = CharField(
        max_length=160,
        default="Ingeniero de software y especialista en ciberseguridad.",
    )
    hero_sentence_en = CharField(
        "frase de portada (inglés)",
        max_length=160,
        blank=True,
        default="Software engineer and cybersecurity specialist.",
    )
    bio = models.TextField(
        default=(
            "Ingeniero de Software, Especialista en Ciberseguridad y Especialista "
            "en Inteligencia Artificial (en formación), con experiencia en entornos "
            "industriales, optimización de procesos y liderazgo operativo. Poseo "
            "conocimientos en desarrollo backend, análisis de datos, seguridad "
            "informática y metodologías ágiles."
        )
    )
    bio_en = models.TextField(
        "bio (inglés)",
        blank=True,
        default=(
            "Software Engineer, Cybersecurity Specialist and Artificial Intelligence "
            "Specialist (in training), with experience in industrial environments, "
            "process optimization and operational leadership. I have knowledge in "
            "backend development, data analysis, information security and agile "
            "methodologies."
        ),
    )
    meta_description = CharField(
        max_length=160,
        default=(
            "Portafolio de Javier Henao, ingeniero de software especializado en "
            "ciberseguridad e inteligencia artificial."
        ),
    )
    meta_description_en = CharField(
        "meta descripción (inglés)",
        max_length=160,
        blank=True,
        default=(
            "Portfolio of Javier Henao, software engineer specialized in "
            "cybersecurity and artificial intelligence."
        ),
    )

    project_intro = models.TextField(
        blank=True,
        default=(
            "A continuación encontrarás todos los proyectos que he realizado "
            "y los que están en desarrollo:"
        ),
    )
    project_intro_en = models.TextField(
        "introducción de proyectos (inglés)",
        blank=True,
        default=(
            "Below is a list of all the projects I have completed and those "
            "currently in progress:"
        ),
    )
    training_intro = models.TextField(
        "introducción de Aprendamos",
        blank=True,
        default=(
            "Clases gratuitas en video, sin registro. Aprendamos juntos "
            "programación, datos e IA, ciberseguridad y robótica."
        ),
    )
    training_intro_en = models.TextField(
        "introducción de Aprendamos (inglés)",
        blank=True,
        default=(
            "Free video classes, no sign-up. Let's learn programming, data "
            "and AI, cybersecurity and robotics together."
        ),
    )
    cv_heading = CharField(max_length=120, default="El CV completo, en PDF")
    cv_heading_en = CharField(
        "texto del CV (inglés)",
        max_length=120,
        blank=True,
        default="The full CV, in PDF",
    )

    sheet_role = CharField(max_length=80, blank=True, default="Python FullStack Developer")
    sheet_role_en = CharField(
        "rol de la ficha (inglés)",
        max_length=80,
        blank=True,
        default="Python FullStack Developer",
    )
    sheet_education = CharField(max_length=80, blank=True, default="Ingeniería de Software")
    sheet_education_en = CharField(
        "formación de la ficha (inglés)",
        max_length=80,
        blank=True,
        default="Software Engineering",
    )
    sheet_specialty = CharField(max_length=80, blank=True, default="Ciberseguridad")
    sheet_specialty_en = CharField(
        "especialidad de la ficha (inglés)",
        max_length=80,
        blank=True,
        default="Cybersecurity",
    )
    sheet_learning = CharField(max_length=80, blank=True, default="Inteligencia Artificial")
    sheet_learning_en = CharField(
        "en curso de la ficha (inglés)",
        max_length=80,
        blank=True,
        default="Artificial Intelligence",
    )
    sheet_focus = CharField(max_length=80, blank=True, default="Backend, datos y seguridad")
    sheet_focus_en = CharField(
        "enfoque de la ficha (inglés)",
        max_length=80,
        blank=True,
        default="Backend, data and security",
    )

    skills = CharField(
        "habilidades",
        max_length=300,
        blank=True,
        default="Python, Django, SQL, Power BI, Cybersecurity Fundamentals, Scrum",
    )
    languages = CharField("idiomas", max_length=120, blank=True, default="Inglés A2")
    languages_en = CharField(
        "idiomas (inglés)", max_length=120, blank=True, default="English A2"
    )
    github_url = models.URLField(
        "GitHub", blank=True, default="https://github.com/javier-henao"
    )
    linkedin_url = models.URLField("LinkedIn", blank=True)
    youtube_url = models.URLField(
        "canal de YouTube",
        blank=True,
        default="",
        help_text="Opcional. Enlace al canal para el botón «Ver canal en YouTube».",
    )
    show_blog = models.BooleanField(
        "mostrar Blog en la navegación",
        default=False,
        help_text="Actívalo cuando haya entradas reales en el blog.",
    )
    show_training = models.BooleanField(
        "mostrar Aprendamos",
        default=True,
        help_text=(
            "Aprendamos solo aparece cuando hay al menos un video publicado; "
            "desmarca esta casilla para ocultarlo aunque haya videos."
        ),
    )

    contact_email = models.EmailField(default="contacto@javierhenao.com")
    whatsapp = CharField(
        max_length=30,
        default="+57 310 429 3734",
        help_text="Número con indicativo. El enlace de WhatsApp se genera solo.",
    )

    photo = ImageField(upload_to="photo/", blank=True)
    cv = models.FileField(
        upload_to="cv/",
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="PDF que se descarga con el botón «Descargar CV».",
    )
    cv_en = models.FileField(
        "CV en inglés (PDF)",
        upload_to="cv/",
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="Opcional. Si está vacío, en la versión en inglés se sirve el CV en español.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "contenido del sitio"
        verbose_name_plural = "contenido del sitio"

    def __str__(self):
        return self.name

    @classmethod
    def load(cls):
        """Devuelve la fila única o una instancia con los valores por defecto."""
        return cls.objects.first() or cls()

    @property
    def whatsapp_link(self):
        digits = re.sub(r"\D", "", self.whatsapp or "")
        return f"https://wa.me/{digits}" if digits else ""

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)


class ContactMessage(models.Model):
    """Copia de cada mensaje recibido por el formulario de contacto."""

    name = CharField(max_length=80)
    email = models.EmailField(max_length=120)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    email_sent = models.BooleanField(default=False)
    error = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "mensaje de contacto"
        verbose_name_plural = "mensajes de contacto"

    def __str__(self):
        return f"{self.name} <{self.email}>"


class Experience(models.Model):
    """Trayectoria laboral (fila editable en el admin)."""

    order = models.PositiveSmallIntegerField("orden", default=0)
    role = CharField("cargo", max_length=140)
    role_en = CharField("cargo (inglés)", max_length=140, blank=True, default="")
    company = CharField("empresa", max_length=140)
    period = CharField("periodo", max_length=80)
    period_en = CharField("periodo (inglés)", max_length=80, blank=True, default="")
    description = models.TextField("descripción", blank=True, default="")
    description_en = models.TextField(
        "descripción (inglés)", blank=True, default=""
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "experiencia"
        verbose_name_plural = "experiencias"

    def __str__(self):
        return f"{self.role} · {self.company}"


class Certification(models.Model):
    """Certificación (fila editable en el admin)."""

    order = models.PositiveSmallIntegerField("orden", default=0)
    name = CharField("nombre", max_length=160)
    issuer = CharField("emisor", max_length=120, blank=True, default="")
    year = CharField("año", max_length=20, blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "certificación"
        verbose_name_plural = "certificaciones"

    def __str__(self):
        return self.name


class TrainingTopic(models.Model):
    """Tema de la sección Aprendamos (editable en el admin)."""

    order = models.PositiveSmallIntegerField("orden", default=0)
    name = CharField("nombre", max_length=80)
    name_en = CharField("nombre (inglés)", max_length=80, blank=True, default="")
    slug = models.SlugField(
        "slug",
        max_length=80,
        unique=True,
        blank=True,
        help_text="Se genera solo a partir del nombre si lo dejas vacío.",
    )
    description = CharField("descripción", max_length=160, blank=True, default="")
    description_en = CharField(
        "descripción (inglés)", max_length=160, blank=True, default=""
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "tema de Aprendamos"
        verbose_name_plural = "temas de Aprendamos"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(
                TrainingTopic,
                self.name,
                fallback="tema",
                max_length=80,
                exclude_pk=self.pk,
            )
        super().save(*args, **kwargs)


class TrainingVideo(models.Model):
    """Video de YouTube de la sección Aprendamos (editable en el admin)."""

    order = models.PositiveSmallIntegerField("orden", default=0)
    title = CharField("título", max_length=140)
    title_en = CharField("título (inglés)", max_length=140, blank=True, default="")
    slug = models.SlugField(
        "slug",
        max_length=120,
        unique=True,
        blank=True,
        help_text="Se genera solo a partir del título si lo dejas vacío.",
    )
    summary = models.TextField(
        "resumen",
        blank=True,
        default="",
        help_text="Una o dos frases sobre lo que aprenderá quien vea el video.",
    )
    summary_en = models.TextField("resumen (inglés)", blank=True, default="")
    topic = models.ForeignKey(
        TrainingTopic,
        on_delete=models.PROTECT,
        related_name="videos",
        verbose_name="tema",
    )
    youtube_url = models.URLField(
        "enlace de YouTube",
        max_length=500,
        help_text=(
            "Pega el enlace del video (watch, youtu.be, shorts, embed o live). "
            "En YouTube debe estar como «No listado», no como «Privado»."
        ),
    )
    youtube_id = CharField("ID de YouTube", max_length=11, blank=True, editable=False)
    duration = CharField(
        "duración",
        max_length=20,
        blank=True,
        default="",
        help_text="Opcional, por ejemplo «12:40».",
    )
    is_published = models.BooleanField("publicado", default=True)
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "video de Aprendamos"
        verbose_name_plural = "videos de Aprendamos"

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        video_id = extract_youtube_id(self.youtube_url)
        if not video_id:
            raise ValidationError(
                {
                    "youtube_url": (
                        "Pega un enlace válido de YouTube "
                        "(youtube.com/watch?v=…, youtu.be/…, /shorts/… o /embed/…)."
                    )
                }
            )
        self.youtube_id = video_id

    def save(self, *args, **kwargs):
        self.youtube_id = extract_youtube_id(self.youtube_url)
        if not self.slug:
            self.slug = unique_slug(
                TrainingVideo,
                self.title,
                fallback="video",
                max_length=120,
                exclude_pk=self.pk,
            )
        super().save(*args, **kwargs)

    @property
    def youtube_watch_url(self):
        if self.youtube_id:
            return f"https://www.youtube.com/watch?v={self.youtube_id}"
        return self.youtube_url

    @property
    def youtube_embed_url(self):
        if not self.youtube_id:
            return ""
        return (
            f"https://www.youtube-nocookie.com/embed/{self.youtube_id}"
            "?playsinline=1&rel=0"
        )

    @property
    def thumbnail_url(self):
        if not self.youtube_id:
            return ""
        return f"https://i.ytimg.com/vi/{self.youtube_id}/hqdefault.jpg"
