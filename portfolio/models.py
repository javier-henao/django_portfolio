import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.fields import CharField, URLField
from django.db.models.fields.files import ImageField
from django.utils import timezone
from django.utils.text import slugify

TRAINING_RESOURCE_MAX_MB = 25
TRAINING_RESOURCE_EXTENSIONS = [
    "zip",
    "py",
    "ipynb",
    "pdf",
    "csv",
    "json",
    "txt",
    "md",
    "html",
    "js",
    "css",
    "sql",
    "png",
    "jpg",
    "jpeg",
    "webp",
    "xlsx",
    "docx",
]


def validate_training_file_size(value):
    """Limita el tamaño de los archivos de una clase de Aprendamos."""
    if value.size > TRAINING_RESOURCE_MAX_MB * 1024 * 1024:
        raise ValidationError(
            f"El archivo no puede superar {TRAINING_RESOURCE_MAX_MB} MB."
        )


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
    order = models.PositiveSmallIntegerField("orden", default=0)
    title = CharField("título", max_length=140)
    title_en = CharField("título (inglés)", max_length=140, blank=True, default="")
    context = CharField(
        "contexto o rol",
        max_length=160,
        blank=True,
        default="",
        help_text="Por ejemplo: «Desarrollo full-stack · Django + PostgreSQL · 2026».",
    )
    context_en = CharField(
        "contexto o rol (inglés)", max_length=160, blank=True, default=""
    )
    description = models.TextField("descripción")
    description_en = models.TextField("descripción (inglés)", blank=True, default="")
    image = ImageField(upload_to="portfolio/images", blank=True)
    url = URLField("enlace del proyecto", blank=True)
    repo_url = models.URLField(
        "repositorio (GitHub)",
        blank=True,
        help_text="Opcional. Enlace al repositorio público del proyecto.",
    )
    featured = models.BooleanField(
        "destacado en el inicio",
        default=False,
        help_text="Si hay destacados, el inicio muestra los tres primeros en el índice del hero.",
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "proyecto"
        verbose_name_plural = "proyectos"

    def __str__(self):
        return self.title


class Profile(models.Model):
    """Contenido editable del sitio. Fila única (pk=1)."""

    name = CharField(max_length=80, default="Javier Henao")
    full_name = CharField(
        "nombre completo (SEO)",
        max_length=120,
        blank=True,
        default="Javier Henao Hernández",
        help_text=(
            "Nombre alternativo para datos estructurados y búsquedas con "
            "apellidos. Déjalo vacío si no quieres mostrarlo."
        ),
    )
    role = CharField(
        max_length=120,
        default="Ingeniero de Software | Docente de tecnología y robótica",
    )
    role_en = CharField(
        "cargo (inglés)",
        max_length=120,
        blank=True,
        default="Software Engineer | Technology and Robotics Teacher",
    )
    location = CharField(
        "ubicación",
        max_length=120,
        blank=True,
        default="El Cerrito, Valle del Cauca",
    )
    availability = CharField(
        "disponibilidad",
        max_length=160,
        blank=True,
        default="Abierto a oportunidades en desarrollo de software y docencia.",
        help_text=(
            "Línea breve que aparece en el hero, la ficha de Perfil y Contacto. "
            "Déjala vacía para ocultarla."
        ),
    )
    availability_en = CharField(
        "disponibilidad (inglés)",
        max_length=160,
        blank=True,
        default="Open to opportunities in software development and teaching.",
    )
    hero_sentence = CharField(
        max_length=160,
        default=(
            "Soy ingeniero de software y docente de tecnología. Desarrollo con "
            "Python y enseño programación, datos e IA con proyectos reales."
        ),
    )
    hero_sentence_en = CharField(
        "frase de portada (inglés)",
        max_length=160,
        blank=True,
        default=(
            "I'm a software engineer and technology teacher. I build with Python "
            "and teach programming, data and AI through real projects."
        ),
    )
    bio = models.TextField(
        default=(
            "Desarrollo software con Python y enseño tecnología. Soy Ingeniero de "
            "Software y Especialista en Ciberseguridad, y estoy terminando la "
            "Especialización en Inteligencia Artificial (grado previsto en marzo de "
            "2027). Me formé en docencia universitaria con un Diplomado de la "
            "Universidad Nacional de Colombia y un curso de ambientes virtuales de "
            "aprendizaje de la UNAD.\n\n"
            "Vengo de 19 años en la industria, en Smurfit Westrock, donde lideré "
            "equipos, documenté procesos y los automaticé con Python y Streamlit. "
            "Hoy llevo esa experiencia al aula: diseño clases virtuales y "
            "presenciales con proyectos reales, laboratorios remotos y evaluación "
            "formativa."
        )
    )
    bio_en = models.TextField(
        "bio (inglés)",
        blank=True,
        default=(
            "I build software with Python and teach technology. I'm a Software "
            "Engineer and Cybersecurity Specialist, currently completing a "
            "Specialization in Artificial Intelligence (expected graduation in "
            "March 2027). I trained in university teaching through a Diploma from "
            "Universidad Nacional de Colombia and a virtual learning environments "
            "course from UNAD.\n\n"
            "I come from 19 years in industry at Smurfit Westrock, where I led "
            "teams, documented processes and automated them with Python and "
            "Streamlit. Today I bring that experience to the classroom: I design "
            "virtual and face-to-face classes with real projects, remote labs and "
            "formative assessment."
        ),
    )
    meta_description = CharField(
        max_length=160,
        default=(
            "Javier Henao, ingeniero de software y docente de tecnología en "
            "El Cerrito, Valle del Cauca. Proyectos con Python y Django, "
            "docencia en datos e IA."
        ),
    )
    meta_description_en = CharField(
        "meta descripción (inglés)",
        max_length=160,
        blank=True,
        default=(
            "Javier Henao, software engineer and technology teacher in El "
            "Cerrito, Valle del Cauca, Colombia. Python and Django projects, "
            "teaching in data and AI."
        ),
    )

    project_intro = models.TextField(
        blank=True,
        default=(
            "Proyectos de software, datos e inteligencia artificial, ciberseguridad, "
            "cloud y automatización. Cada uno con su contexto, tecnologías y "
            "resultados."
        ),
    )
    project_intro_en = models.TextField(
        "introducción de proyectos (inglés)",
        blank=True,
        default=(
            "Software, data and artificial intelligence, cybersecurity, cloud and "
            "automation projects. Each one with its context, technologies and "
            "results."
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
    sheet_role = CharField(
        max_length=120,
        blank=True,
        default="Ingeniero de Software | Docente de tecnología y robótica",
    )
    sheet_role_en = CharField(
        "rol de la ficha (inglés)",
        max_length=120,
        blank=True,
        default="Software Engineer | Technology and Robotics Teacher",
    )
    sheet_education = CharField(max_length=120, blank=True, default="Ingeniería de Software")
    sheet_education_en = CharField(
        "formación de la ficha (inglés)",
        max_length=120,
        blank=True,
        default="Software Engineering",
    )
    sheet_teaching = CharField(
        "formación docente de la ficha",
        max_length=180,
        blank=True,
        default=(
            "Diplomado en Docencia Universitaria (UNAL) y curso de ambientes "
            "virtuales de aprendizaje (UNAD)"
        ),
    )
    sheet_teaching_en = CharField(
        "formación docente de la ficha (inglés)",
        max_length=180,
        blank=True,
        default=(
            "Diploma in University Teaching (UNAL) and virtual learning "
            "environments course (UNAD)"
        ),
    )
    sheet_specialty = CharField(max_length=120, blank=True, default="Ciberseguridad")
    sheet_specialty_en = CharField(
        "especialidad de la ficha (inglés)",
        max_length=120,
        blank=True,
        default="Cybersecurity",
    )
    sheet_learning = CharField(
        max_length=120, blank=True, default="Inteligencia Artificial (en curso)"
    )
    sheet_learning_en = CharField(
        "en curso de la ficha (inglés)",
        max_length=120,
        blank=True,
        default="Artificial Intelligence (in progress)",
    )
    sheet_focus = CharField(
        max_length=120, blank=True, default="Backend, datos, seguridad y docencia"
    )
    sheet_focus_en = CharField(
        "enfoque de la ficha (inglés)",
        max_length=120,
        blank=True,
        default="Backend, data, security and teaching",
    )

    skills = CharField(
        "habilidades (JSON-LD)",
        max_length=300,
        blank=True,
        default=(
            "Python, Django, FastAPI, SQL, PostgreSQL, Power BI, Machine Learning, "
            "Ciberseguridad, Docencia virtual"
        ),
        help_text=(
            "Lista separada por comas; alimenta knowsAbout del JSON-LD Person. "
            "Las competencias visibles se editan en «Competencias técnicas»."
        ),
    )
    skills_en = CharField(
        "habilidades (JSON-LD, inglés)",
        max_length=300,
        blank=True,
        default=(
            "Python, Django, FastAPI, SQL, PostgreSQL, Power BI, Machine Learning, "
            "Cybersecurity, Virtual teaching"
        ),
        help_text=(
            "Lista en inglés para knowsAbout del JSON-LD en las páginas /en/. "
            "Si queda vacía, se usa la lista en español."
        ),
    )
    languages = CharField(
        "idiomas",
        max_length=120,
        blank=True,
        default="Español (nativo) · Inglés B1 (lectura técnica)",
    )
    languages_en = CharField(
        "idiomas (inglés)",
        max_length=120,
        blank=True,
        default="Spanish (native) · English B1 (technical reading)",
    )
    github_url = models.URLField(
        "GitHub", blank=True, default="https://github.com/javier-henao"
    )
    linkedin_url = models.URLField(
        "LinkedIn", blank=True, default="https://www.linkedin.com/in/javier-henao"
    )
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
            "Aprendamos aparece en la navegación siempre que esta casilla esté "
            "activa; sin videos publicados muestra el estado «Próximamente». "
            "Desmárcala para ocultarlo."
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
        help_text=(
            "PDF en español para «Descargar CV». Si está vacío o el archivo no "
            "existe en el servidor, se sirve el CV del repositorio."
        ),
    )
    cv_en = models.FileField(
        "CV en inglés (PDF)",
        upload_to="cv/",
        blank=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text=(
            "Opcional. Si está vacío o el archivo no existe, en la versión en "
            "inglés se sirve el CV en inglés del repositorio."
        ),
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


class VisitaPublica(models.Model):
    """Visita anónima a una página pública, visible solo en el panel privado.

    No guarda IP ni User-Agent completos: solo un hash diario (HMAC-SHA256)
    para contar visitantes únicos del día, la ruta pública sin query string y
    país/ciudad/región tomados de las cabeceras de Cloudflare si están
    disponibles.
    """

    visitado_en = models.DateTimeField(
        "visitado en", default=timezone.now, db_index=True
    )
    ruta = models.CharField("ruta", max_length=255)
    pais_codigo = models.CharField(
        "código de país", max_length=2, blank=True, default=""
    )
    pais_nombre = models.CharField("país", max_length=120, blank=True, default="")
    ciudad = models.CharField("ciudad", max_length=120, blank=True, default="")
    region = models.CharField("región", max_length=120, blank=True, default="")
    visitante_hash = models.CharField(
        "hash de visitante", max_length=64, blank=True, default="", db_index=True
    )

    class Meta:
        ordering = ["-visitado_en", "-id"]
        verbose_name = "visita pública"
        verbose_name_plural = "visitas públicas"
        indexes = [
            models.Index(
                fields=["pais_codigo", "ciudad"], name="portfolio_visita_geo_idx"
            ),
            models.Index(
                fields=["visitado_en", "visitante_hash"],
                name="portfolio_visita_uni_idx",
            ),
        ]

    def __str__(self):
        ubicacion = ", ".join(p for p in (self.ciudad, self.pais_nombre) if p)
        return f"{self.ruta} · {ubicacion or 'sin ubicación'} · {self.visitado_en:%d/%m/%Y %H:%M}"

    @property
    def pais_legible(self) -> str:
        return self.pais_nombre or self.pais_codigo or "No disponible"

    @property
    def ciudad_legible(self) -> str:
        partes = [p for p in (self.ciudad, self.region) if p]
        return ", ".join(partes) if partes else "No disponible"

    @property
    def ubicacion_legible(self) -> str:
        partes = [self.ciudad]
        if self.pais_legible != "No disponible":
            partes.append(self.pais_legible)
        partes = [p for p in partes if p]
        return ", ".join(partes) if partes else "No disponible"


class Experience(models.Model):
    """Experiencia profesional o docente (fila editable en el admin)."""

    KIND_WORK = "work"
    KIND_TEACHING = "teaching"
    KIND_CHOICES = [
        (KIND_WORK, "Profesional"),
        (KIND_TEACHING, "Docente"),
    ]

    kind = CharField("tipo", max_length=16, choices=KIND_CHOICES, default=KIND_WORK)
    order = models.PositiveSmallIntegerField("orden", default=0)
    role = CharField("cargo", max_length=160)
    role_en = CharField("cargo (inglés)", max_length=160, blank=True, default="")
    company = CharField("empresa o institución", max_length=180)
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
    name = CharField("nombre", max_length=180)
    name_en = CharField("nombre (inglés)", max_length=180, blank=True, default="")
    issuer = CharField("emisor", max_length=140, blank=True, default="")
    year = CharField("año", max_length=20, blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "certificación"
        verbose_name_plural = "certificaciones"

    def __str__(self):
        return self.name


class Education(models.Model):
    """Formación académica o formación docente (editable en el admin)."""

    KIND_ACADEMIC = "academic"
    KIND_TEACHING = "teaching"
    KIND_CHOICES = [
        (KIND_ACADEMIC, "Académica"),
        (KIND_TEACHING, "Formación docente"),
    ]

    kind = CharField("tipo", max_length=16, choices=KIND_CHOICES, default=KIND_ACADEMIC)
    order = models.PositiveSmallIntegerField("orden", default=0)
    title = CharField("título", max_length=180)
    title_en = CharField("título (inglés)", max_length=180, blank=True, default="")
    institution = CharField("institución", max_length=180)
    period = CharField("periodo", max_length=80)
    period_en = CharField("periodo (inglés)", max_length=80, blank=True, default="")
    note = CharField("nota", max_length=140, blank=True, default="")
    note_en = CharField("nota (inglés)", max_length=140, blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "formación"
        verbose_name_plural = "formación"

    def __str__(self):
        return f"{self.title} · {self.institution}"


class SkillGroup(models.Model):
    """Grupo de competencias técnicas (editable en el admin)."""

    order = models.PositiveSmallIntegerField("orden", default=0)
    name = CharField("nombre", max_length=80)
    name_en = CharField("nombre (inglés)", max_length=80, blank=True, default="")
    detail = models.TextField("detalle")
    detail_en = models.TextField("detalle (inglés)", blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "competencia técnica"
        verbose_name_plural = "competencias técnicas"

    def __str__(self):
        return self.name


class TeachingArea(models.Model):
    """Área de docencia o práctica de docencia virtual (editable en el admin)."""

    KIND_AREA = "area"
    KIND_VIRTUAL = "virtual"
    KIND_CHOICES = [
        (KIND_AREA, "Área de docencia"),
        (KIND_VIRTUAL, "Docencia virtual"),
    ]

    kind = CharField("tipo", max_length=16, choices=KIND_CHOICES, default=KIND_AREA)
    order = models.PositiveSmallIntegerField("orden", default=0)
    name = CharField("nombre", max_length=120)
    name_en = CharField("nombre (inglés)", max_length=120, blank=True, default="")
    detail = models.TextField("detalle")
    detail_en = models.TextField("detalle (inglés)", blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "contenido de docencia"
        verbose_name_plural = "contenidos de docencia"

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

    LEVEL_BEGINNER = "beginner"
    LEVEL_INTERMEDIATE = "intermediate"
    LEVEL_ADVANCED = "advanced"
    LEVEL_CHOICES = [
        (LEVEL_BEGINNER, "Principiante"),
        (LEVEL_INTERMEDIATE, "Intermedio"),
        (LEVEL_ADVANCED, "Avanzado"),
    ]

    LANGUAGE_PYTHON = "python"
    LANGUAGE_JAVASCRIPT = "javascript"
    LANGUAGE_HTML = "html"
    LANGUAGE_BASH = "bash"
    LANGUAGE_TEXT = "text"
    LANGUAGE_CHOICES = [
        (LANGUAGE_PYTHON, "Python"),
        (LANGUAGE_JAVASCRIPT, "JavaScript"),
        (LANGUAGE_HTML, "HTML"),
        (LANGUAGE_BASH, "Bash"),
        (LANGUAGE_TEXT, "Texto"),
    ]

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

    # Práctica y materiales de la clase
    level = CharField(
        "nivel",
        max_length=16,
        choices=LEVEL_CHOICES,
        default=LEVEL_BEGINNER,
    )
    estimated_minutes = models.PositiveSmallIntegerField(
        "duración estimada (min)", null=True, blank=True
    )
    prerequisites = models.TextField("prerrequisitos", blank=True, default="")
    prerequisites_en = models.TextField(
        "prerrequisitos (inglés)", blank=True, default=""
    )
    practice_intro = models.TextField(
        "consigna de práctica",
        blank=True,
        default="",
        help_text="Qué debe lograr el estudiante antes de ver la solución.",
    )
    practice_intro_en = models.TextField(
        "consigna de práctica (inglés)", blank=True, default=""
    )
    success_criteria = models.TextField(
        "criterios de éxito",
        blank=True,
        default="",
        help_text="Uno por línea; se muestran como lista de verificación.",
    )
    success_criteria_en = models.TextField(
        "criterios de éxito (inglés)", blank=True, default=""
    )
    starter_code = models.TextField(
        "código inicial de la práctica",
        blank=True,
        default="",
        help_text=(
            "Código que aparece en la zona de práctica del navegador. El "
            "estudiante lo completa y puede guardarlo o descargarlo."
        ),
    )
    starter_language = CharField(
        "lenguaje de la práctica",
        max_length=20,
        choices=LANGUAGE_CHOICES,
        default=LANGUAGE_PYTHON,
    )
    starter_filename = CharField(
        "nombre de archivo de la práctica",
        max_length=80,
        default="main.py",
        help_text="Nombre con el que se descarga el código, por ejemplo main.py.",
    )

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

    @property
    def has_practice(self):
        if (
            self.practice_intro
            or self.starter_code
            or self.success_criteria
            or self.steps.all()
        ):
            return True
        return False


class LessonStep(models.Model):
    """Paso de la práctica guiada de una clase de Aprendamos."""

    video = models.ForeignKey(
        TrainingVideo,
        on_delete=models.CASCADE,
        related_name="steps",
        verbose_name="video",
    )
    order = models.PositiveSmallIntegerField("orden", default=0)
    title = CharField("título", max_length=140)
    title_en = CharField("título (inglés)", max_length=140, blank=True, default="")
    instruction = models.TextField("instrucción")
    instruction_en = models.TextField(
        "instrucción (inglés)", blank=True, default=""
    )
    code = models.TextField(
        "código de ejemplo",
        blank=True,
        default="",
        help_text="Opcional. Bloque de código que acompaña al paso.",
    )
    hint = models.TextField("pista", blank=True, default="")
    hint_en = models.TextField("pista (inglés)", blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "paso de práctica"
        verbose_name_plural = "pasos de práctica"

    def __str__(self):
        return f"{self.order:02d} · {self.title}"


class TrainingResource(models.Model):
    """Archivo descargable de una clase (starter, dataset, solución…)."""

    KIND_STARTER = "starter"
    KIND_DATASET = "dataset"
    KIND_NOTEBOOK = "notebook"
    KIND_SHEET = "sheet"
    KIND_SOLUTION = "solution"
    KIND_OTHER = "other"
    KIND_CHOICES = [
        (KIND_STARTER, "Archivo inicial"),
        (KIND_DATASET, "Dataset"),
        (KIND_NOTEBOOK, "Notebook"),
        (KIND_SHEET, "Hoja de referencia"),
        (KIND_SOLUTION, "Solución"),
        (KIND_OTHER, "Otro"),
    ]

    video = models.ForeignKey(
        TrainingVideo,
        on_delete=models.CASCADE,
        related_name="resources",
        verbose_name="video",
    )
    order = models.PositiveSmallIntegerField("orden", default=0)
    kind = CharField(
        "tipo", max_length=16, choices=KIND_CHOICES, default=KIND_OTHER
    )
    title = CharField("título", max_length=140)
    title_en = CharField("título (inglés)", max_length=140, blank=True, default="")
    description = CharField(
        "descripción", max_length=240, blank=True, default=""
    )
    description_en = CharField(
        "descripción (inglés)", max_length=240, blank=True, default=""
    )
    file = models.FileField(
        "archivo",
        upload_to="training/files/",
        validators=[
            FileExtensionValidator(TRAINING_RESOURCE_EXTENSIONS),
            validate_training_file_size,
        ],
    )
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "archivo de la clase"
        verbose_name_plural = "archivos de la clase"

    def __str__(self):
        return f"{self.title} · {self.video.title}"

    @property
    def filename(self):
        return Path(self.file.name).name if self.file else ""
