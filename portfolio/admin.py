from django.conf import settings
from django.contrib import admin

from .emails import send_contact_email
from .models import (
    Certification,
    ContactMessage,
    Education,
    Experience,
    LessonStep,
    Profile,
    Project,
    SkillGroup,
    TeachingArea,
    TrainingResource,
    TrainingTopic,
    TrainingVideo,
    VisitaPublica,
)

admin.site.site_header = "Portafolio"
admin.site.site_title = "Portafolio"
admin.site.index_title = "Contenido"


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "order", "featured", "url", "repo_url")
    list_editable = ("order", "featured")
    search_fields = ("title", "description", "title_en", "description_en", "context")
    fieldsets = (
        (
            "Contenido",
            {
                "fields": (
                    "order",
                    "title",
                    "context",
                    "description",
                    "image",
                    "url",
                    "repo_url",
                    "featured",
                ),
                "description": (
                    "La imagen es opcional: si falta, la placa se dibuja con el "
                    "título y el contexto sobre el papel de la web."
                ),
            },
        ),
        (
            "English",
            {"fields": ("title_en", "context_en", "description_en")},
        ),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    fieldsets = (
        (
            "Identidad",
            {
                "fields": (
                    "name",
                    "full_name",
                    "role",
                    "role_en",
                    "location",
                    "photo",
                ),
                "description": (
                    "Nombre, nombre completo para buscadores, cargo, ubicación y "
                    "retrato que encabezan el sitio."
                ),
            },
        ),
        (
            "Disponibilidad",
            {
                "fields": ("availability", "availability_en"),
                "description": (
                    "Línea breve que aparece en el hero, la ficha de Perfil y "
                    "Contacto. Déjala vacía para ocultarla."
                ),
            },
        ),
        (
            "Portada",
            {
                "fields": ("hero_sentence", "hero_sentence_en"),
            },
        ),
        (
            "Perfil",
            {
                "fields": (
                    "bio",
                    "bio_en",
                    "sheet_role",
                    "sheet_role_en",
                    "sheet_education",
                    "sheet_education_en",
                    "sheet_teaching",
                    "sheet_teaching_en",
                    "sheet_specialty",
                    "sheet_specialty_en",
                    "sheet_learning",
                    "sheet_learning_en",
                    "sheet_focus",
                    "sheet_focus_en",
                ),
                "description": "La bio y las filas de la ficha. Deja una fila vacía para ocultarla.",
            },
        ),
        (
            "Proyectos y CV",
            {
                "fields": (
                    "project_intro",
                    "project_intro_en",
                    "cv",
                    "cv_en",
                ),
                "description": (
                    "El CV subido se usa solo si el archivo existe en el servidor; "
                    "si falta, se sirve el PDF del repositorio (español o inglés "
                    "según el idioma)."
                ),
            },
        ),
        (
            "Perfil y Trayectoria",
            {
                "fields": ("skills", "skills_en", "languages", "languages_en"),
                "description": (
                    "Idiomas visibles en Perfil. «Habilidades» alimenta el JSON-LD "
                    "Person en español y en inglés; las competencias visibles están "
                    "en «Competencias técnicas»."
                ),
            },
        ),
        (
            "Aprendamos",
            {
                "fields": (
                    "show_training",
                    "youtube_url",
                    "training_intro",
                    "training_intro_en",
                ),
                "description": (
                    "Sección de clases gratuitas en video. Si está activa aparece "
                    "en la navegación; sin videos publicados muestra «Próximamente»."
                ),
            },
        ),
        (
            "Contacto",
            {
                "fields": (
                    "contact_email",
                    "whatsapp",
                    "github_url",
                    "linkedin_url",
                ),
                "description": "Destino del formulario, WhatsApp y perfiles profesionales.",
            },
        ),
        (
            "Navegación",
            {
                "fields": ("show_blog",),
            },
        ),
        (
            "Buscadores",
            {
                "fields": ("meta_description", "meta_description_en"),
            },
        ),
        ("Registro", {"fields": ("updated_at",)}),
    )
    readonly_fields = ("updated_at",)

    def has_add_permission(self, request):
        return not Profile.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created_at", "email_sent")
    list_filter = ("email_sent",)
    search_fields = ("name", "email", "message")
    readonly_fields = ("name", "email", "message", "created_at", "email_sent", "error")
    fields = ("name", "email", "message", "created_at", "email_sent", "error")
    actions = ["resend_email"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Reenviar correo")
    def resend_email(self, request, queryset):
        site = Profile.load()
        recipient = site.contact_email or settings.CONTACT_EMAIL
        sent = 0
        for item in queryset:
            ok, error = send_contact_email(
                name=item.name,
                email=item.email,
                message=item.message,
                recipient=recipient,
            )
            item.email_sent = ok
            item.error = "" if ok else error
            item.save(update_fields=["email_sent", "error"])
            sent += int(ok)
        self.message_user(request, f"Correos enviados: {sent} de {queryset.count()}.")


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ("role", "kind", "company", "period", "order")
    list_filter = ("kind",)
    list_editable = ("order",)
    search_fields = ("role", "company", "description")
    fieldsets = (
        (
            "Contenido",
            {"fields": ("kind", "order", "role", "company", "period", "description")},
        ),
        ("English", {"fields": ("role_en", "period_en", "description_en")}),
    )


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ("name", "issuer", "year", "order")
    list_editable = ("order",)
    search_fields = ("name", "name_en", "issuer")
    fieldsets = (
        ("Contenido", {"fields": ("order", "name", "issuer", "year")}),
        ("English", {"fields": ("name_en",)}),
    )


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "institution", "period", "order")
    list_filter = ("kind",)
    list_editable = ("order",)
    search_fields = ("title", "title_en", "institution")
    fieldsets = (
        (
            "Contenido",
            {"fields": ("kind", "order", "title", "institution", "period", "note")},
        ),
        ("English", {"fields": ("title_en", "period_en", "note_en")}),
    )


@admin.register(SkillGroup)
class SkillGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "order")
    list_editable = ("order",)
    search_fields = ("name", "name_en", "detail")
    fieldsets = (
        ("Contenido", {"fields": ("order", "name", "detail")}),
        ("English", {"fields": ("name_en", "detail_en")}),
    )


@admin.register(TeachingArea)
class TeachingAreaAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "order")
    list_filter = ("kind",)
    list_editable = ("order",)
    search_fields = ("name", "name_en", "detail")
    fieldsets = (
        ("Contenido", {"fields": ("kind", "order", "name", "detail")}),
        ("English", {"fields": ("name_en", "detail_en")}),
    )


@admin.register(TrainingTopic)
class TrainingTopicAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    list_editable = ("order",)
    search_fields = ("name", "name_en", "description")
    fieldsets = (
        (
            "Contenido",
            {"fields": ("order", "name", "slug", "description")},
        ),
        ("English", {"fields": ("name_en", "description_en")}),
    )


class LessonStepInline(admin.StackedInline):
    model = LessonStep
    extra = 0
    fields = (
        "order",
        "title",
        "title_en",
        "instruction",
        "instruction_en",
        "code",
        "hint",
        "hint_en",
    )
    ordering = ("order", "id")
    verbose_name = "paso de práctica"
    verbose_name_plural = "pasos de práctica"


class TrainingResourceInline(admin.StackedInline):
    model = TrainingResource
    extra = 0
    fields = (
        "order",
        "kind",
        "title",
        "title_en",
        "description",
        "description_en",
        "file",
    )
    ordering = ("order", "id")
    verbose_name = "archivo de la clase"
    verbose_name_plural = "archivos de la clase"


@admin.register(TrainingVideo)
class TrainingVideoAdmin(admin.ModelAdmin):
    list_display = ("title", "topic", "level", "duration", "order", "is_published")
    list_editable = ("order", "is_published")
    list_filter = ("is_published", "level", "topic")
    search_fields = ("title", "title_en", "summary", "summary_en")
    readonly_fields = ("youtube_id",)
    inlines = [LessonStepInline, TrainingResourceInline]
    fieldsets = (
        (
            "Contenido",
            {
                "fields": (
                    "title",
                    "slug",
                    "summary",
                    "duration",
                    "order",
                    "is_published",
                )
            },
        ),
        (
            "YouTube",
            {
                "fields": ("topic", "youtube_url", "youtube_id"),
                "description": (
                    "Sube el video a YouTube como «No listado» (no «Privado»): "
                    "no aparecerá en tu canal ni en búsquedas, pero se verá "
                    "incrustado en tu web. La miniatura se toma de YouTube; "
                    "no hace falta subir imágenes."
                ),
            },
        ),
        (
            "Práctica",
            {
                "fields": (
                    "level",
                    "estimated_minutes",
                    "prerequisites",
                    "prerequisites_en",
                    "practice_intro",
                    "practice_intro_en",
                    "success_criteria",
                    "success_criteria_en",
                    "starter_language",
                    "starter_filename",
                    "starter_code",
                ),
                "description": (
                    "La práctica se muestra en la página propia de la clase. "
                    "Agrega los pasos y los archivos descargables en los "
                    "bloques de abajo."
                ),
            },
        ),
        ("English", {"fields": ("title_en", "summary_en")}),
    )


@admin.register(VisitaPublica)
class VisitaPublicaAdmin(admin.ModelAdmin):
    """Solo lectura: las visitas se consultan en el panel privado."""

    list_display = ("visitado_en", "ruta", "pais_nombre", "ciudad", "region")
    list_filter = ("pais_nombre",)
    search_fields = ("ruta", "pais_nombre", "ciudad", "region")
    readonly_fields = (
        "visitado_en",
        "ruta",
        "pais_codigo",
        "pais_nombre",
        "ciudad",
        "region",
        "visitante_hash",
    )
    date_hierarchy = "visitado_en"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
