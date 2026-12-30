"""
URL configuration for django_portfolio project.
"""

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

from portfolio import views

handler500 = "portfolio.views.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", views.healthz, name="healthz"),
    path("readyz/", views.readyz, name="readyz"),
    path("sitemap.xml", views.sitemap, name="sitemap"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("panel/", include("correo.urls")),
]

# Español en / y /blog/; inglés en /en/ y /en/blog/.
urlpatterns += i18n_patterns(
    path("", views.home, name="home"),
    path("perfil/", views.profile, name="profile"),
    path("docencia/", views.teaching, name="teaching"),
    path("trayectoria/", views.career, name="career"),
    path("proyectos/", views.projects, name="projects"),
    path(
        "aprendamos/<slug:slug>/archivos/<int:resource_id>/",
        views.training_resource_download,
        name="training_resource",
    ),
    path("aprendamos/<slug:slug>/", views.lesson, name="lesson"),
    path("aprendamos/", views.training, name="training"),
    path("contacto/", views.contact, name="contact"),
    path("blog/", include("blog.urls")),
    prefix_default_language=False,
)

# Archivos subidos (imágenes de proyectos/posts). En Railway el disco es
# efímero: los archivos del repositorio se sirven bien, pero lo que se suba
# desde /admin se pierde en cada redeploy salvo que uses un volumen o S3.
urlpatterns += [
    re_path(
        r"^media/(?P<path>.*)$",
        serve,
        {"document_root": settings.MEDIA_ROOT},
    ),
]
