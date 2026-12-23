from django.contrib import admin

from .models import Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "title_en", "date")
    search_fields = ("title", "description", "title_en", "description_en")
    fieldsets = (
        (
            "Contenido",
            {"fields": ("title", "description", "image", "date")},
        ),
        (
            "English",
            {"fields": ("title_en", "description_en")},
        ),
    )
