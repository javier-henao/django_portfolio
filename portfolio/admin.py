from django.conf import settings
from django.contrib import admin

from .emails import send_contact_email
from .models import Certification, ContactMessage, Experience, Profile, Project

admin.site.site_header = "Portafolio"
admin.site.site_title = "Portafolio"
admin.site.index_title = "Contenido"


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "title_en", "url")
    search_fields = ("title", "description", "title_en", "description_en")
    fieldsets = (
        (
            "Contenido",
            {"fields": ("title", "description", "image", "url")},
        ),
        (
            "English",
            {"fields": ("title_en", "description_en")},
        ),
    )


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    fieldsets = (
        (
            "Identidad",
            {
                "fields": ("name", "role", "role_en", "photo"),
                "description": "Nombre, cargo y retrato que encabezan el sitio.",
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
                    "cv_heading",
                    "cv_heading_en",
                ),
            },
        ),
        (
            "Trayectoria",
            {
                "fields": ("skills", "languages", "languages_en"),
                "description": "Habilidades e idiomas que se muestran en la sección Trayectoria.",
            },
        ),
        (
            "Contacto",
            {
                "fields": ("contact_email", "whatsapp", "github_url", "linkedin_url"),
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
    list_display = ("role", "company", "period", "order")
    list_editable = ("order",)
    search_fields = ("role", "company", "description")
    fieldsets = (
        ("Contenido", {"fields": ("order", "role", "company", "period", "description")}),
        ("English", {"fields": ("role_en", "period_en", "description_en")}),
    )


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ("name", "issuer", "year", "order")
    list_editable = ("order",)
    search_fields = ("name", "issuer")
    fields = ("order", "name", "issuer", "year")
