"""
Django settings for django_portfolio project.

Configuración preparada para desarrollo local y despliegue en Railway.
"""

import os
import sys
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.utils.csp import CSP
from dotenv import load_dotenv

load_dotenv()

_RUNNING_TESTS = (
    "test" in sys.argv
    or "pytest" in sys.modules
    or "pytest" in Path(sys.argv[0]).name.lower()
)

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    """Lee un booleano desde una variable de entorno."""
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str) -> list[str]:
    """Lee una lista separada por comas desde una variable de entorno."""
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


# SECRET_KEY: obligatoria por entorno (Railway en producción, .env en local).
# No hay valor inseguro embebido en el código.
SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if not SECRET_KEY:
    raise RuntimeError(
        "Define SECRET_KEY en las variables de entorno (o en .env para desarrollo local)."
    )

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env_bool("DEBUG", False)


# Hosts permitidos. Railway inyecta RAILWAY_PUBLIC_DOMAIN automáticamente.
# Los hosts no canónicos (incluido el dominio de Railway) se redirigen al
# dominio propio en CanonicalHostMiddleware antes de validar el host.
CANONICAL_HOST = os.getenv("CANONICAL_HOST", "javierhenao.com").strip().lower()

_default_hosts = [
    "localhost",
    "127.0.0.1",
    "www.javierhenao.com",
    "javierhenao.com",
    # Dominio del servicio Railway: solo /healthz/ responde ahí; el resto de
    # rutas lo redirige CanonicalHostMiddleware al dominio propio.
    "web-production-1ee9b.up.railway.app",
]

_railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN")
if _railway_domain:
    _default_hosts.append(_railway_domain)

ALLOWED_HOSTS = list(dict.fromkeys(_default_hosts + env_list("ALLOWED_HOSTS")))

# Orígenes de confianza para CSRF (deben incluir esquema y host válidos).
_default_csrf_origins = [
    "https://www.javierhenao.com",
    "https://javierhenao.com",
]

CSRF_TRUSTED_ORIGINS = list(
    dict.fromkeys(_default_csrf_origins + env_list("CSRF_TRUSTED_ORIGINS"))
)


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "whitenoise.runserver_nostatic",
    "axes",
    "blog",
    "portfolio",
    "correo",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django_portfolio.middleware.CanonicalHostMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django_portfolio.middleware.SecurityHeadersMiddleware",
    "correo.middleware.PrivatePanelMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "portfolio.middleware.RegistroVisitasMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "django_portfolio.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.csp",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portfolio.context_processors.site_content",
                "correo.context_processors.panel",
            ],
        },
    },
]

WSGI_APPLICATION = "django_portfolio.wsgi.application"


# Database: PostgreSQL obligatorio en todos los entornos (local, tests,
# CI y producción). DATABASE_URL es la única fuente de configuración;
# DATABASE_PUBLIC_URL y las variables PGHOST/PGUSER… de Railway quedan como
# respaldo. No hay fallback a SQLite.
#
# Directorio de datos: si Railway monta un volumen, los medios y archivos
# privados viven ahí y sobreviven a los redeploys.
DATA_DIR = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH") or BASE_DIR)

DATABASE_URL = os.getenv("DATABASE_URL") or os.getenv("DATABASE_PUBLIC_URL")

# Respaldo: variables sueltas del plugin PostgreSQL de Railway.
if not DATABASE_URL and os.getenv("PGHOST"):
    from urllib.parse import quote_plus

    DATABASE_URL = "postgresql://{user}:{password}@{host}:{port}/{name}".format(
        user=quote_plus(os.getenv("PGUSER", "postgres")),
        password=quote_plus(os.getenv("PGPASSWORD", "")),
        host=os.getenv("PGHOST"),
        port=os.getenv("PGPORT", "5432"),
        name=os.getenv("PGDATABASE", "railway"),
    )

if not DATABASE_URL:
    raise RuntimeError(
        "Define DATABASE_URL con una URL de PostgreSQL "
        "(por ejemplo postgresql://usuario:clave@127.0.0.1:5432/django_portfolio)."
    )

if not DATABASE_URL.startswith(("postgres://", "postgresql://")):
    raise RuntimeError("DATABASE_URL debe ser una URL de PostgreSQL.")

_db_config = dj_database_url.parse(
    DATABASE_URL,
    conn_max_age=600,
    conn_health_checks=True,
)

# Railway exige TLS en la URL pública (proxy TCP). En la red interna
# (*.railway.internal) o en local la conexión va sin TLS.
_host = (_db_config.get("HOST") or "").split(":")[0]
_is_internal = _host.endswith(".railway.internal") or _host in {
    "localhost",
    "127.0.0.1",
    "::1",
}
_options = _db_config.setdefault("OPTIONS", {})
if not _is_internal and "sslmode" not in _options:
    _options["sslmode"] = "require"

DATABASES = {"default": _db_config}


# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization

LANGUAGE_CODE = "es"

LANGUAGES = [
    ("es", "Español"),
    ("en", "English"),
]

LOCALE_PATHS = [BASE_DIR / "locale"]

TIME_ZONE = "America/Bogota"

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = DATA_DIR / "media"

# STORAGES reemplaza a STATICFILES_STORAGE (eliminado en Django 5.1+).
# El manifiesto añade un hash de contenido al nombre de cada estático y
# WhiteNoise los sirve con caché inmutable de un año: ya no hace falta ?v=.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django_portfolio.storage.PortfolioManifestStaticFilesStorage",
    },
}

# Default primary key field type

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# Correo (formulario de contacto)
# Recomendado: RESEND_API_KEY (API HTTPS de Resend; funciona en cualquier plan
# de Railway). SMTP queda como respaldo opcional (solo plan Pro de Railway).
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "Portafolio <no-reply@javierhenao.com>"
)
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "contacto@javierhenao.com")

# Panel privado de correo (Resend Inboxes) y agenda
RESEND_INBOX_API_KEY = os.getenv("RESEND_INBOX_API_KEY", "")
RESEND_INBOX_ID = os.getenv("RESEND_INBOX_ID", "")
RESEND_INBOX_ADDRESS = os.getenv("RESEND_INBOX_ADDRESS", "contacto@javierhenao.com")
RESEND_API_BASE = os.getenv("RESEND_API_BASE", "https://api.resend.com")
RESEND_WEBHOOK_SECRET = os.getenv("RESEND_WEBHOOK_SECRET", "")
MAIL_INBOUND_SECRET = os.getenv("MAIL_INBOUND_SECRET", "")
RESEND_DAILY_LIMIT = int(os.getenv("RESEND_DAILY_LIMIT", "100"))
RESEND_MONTHLY_LIMIT = int(os.getenv("RESEND_MONTHLY_LIMIT", "3000"))
PRIVATE_MAIL_ROOT = DATA_DIR / "private_mail"
PRIVATE_MAIL_MAX_BYTES = int(
    os.getenv("PRIVATE_MAIL_MAX_BYTES", str(10 * 1024 * 1024))
)
PRIVATE_MAIL_RETENTION_DAYS = int(os.getenv("PRIVATE_MAIL_RETENTION_DAYS", "30"))
# Retención de visitas públicas agregadas en el panel (días).
VISITAS_RETENCION_DIAS = int(os.getenv("VISITAS_RETENCION_DIAS", "90"))

# Acceso privado: misma cuenta de superusuario y límite de intentos (django-axes)
LOGIN_URL = "/panel/login/"
LOGIN_REDIRECT_URL = "/panel/"
LOGOUT_REDIRECT_URL = "/panel/login/"

# Cierre automático de sesión tras inactividad (panel y admin comparten sesión).
# SESSION_SAVE_EVERY_REQUEST hace que cada petición renueve el plazo deslizante.
SESSION_IDLE_MINUTES = int(os.getenv("SESSION_IDLE_MINUTES", "15"))
SESSION_COOKIE_AGE = int(
    os.getenv("SESSION_COOKIE_AGE", str(SESSION_IDLE_MINUTES * 60))
)
SESSION_SAVE_EVERY_REQUEST = True
# Aviso previo antes del cierre por inactividad (el usuario puede extender).
SESSION_WARN_SECONDS = int(os.getenv("SESSION_WARN_SECONDS", "60"))

AXES_FAILURE_LIMIT = int(os.getenv("AXES_FAILURE_LIMIT", "5"))
AXES_COOLOFF_TIME = timedelta(minutes=int(os.getenv("AXES_COOLOFF_MINUTES", "15")))
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = True
AXES_HTTP_RESPONSE_CODE = 429
AXES_ENABLE_RETRY_AFTER_HEADER = True
AXES_LOCKOUT_CALLABLE = "correo.views.axes_lockout"
# Cloudflare antepone CF-Connecting-IP con la IP real del cliente; no se confía
# en X-Forwarded-For arbitrario enviado por el cliente.
AXES_IPWARE_META_PRECEDENCE_ORDER = ["HTTP_CF_CONNECTING_IP", "REMOTE_ADDR"]

if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"


# Seguridad detrás del proxy de Railway
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool(
    "SECURE_SSL_REDIRECT", not DEBUG and not _RUNNING_TESTS
)
# En pruebas se usan los valores de producción aunque el .env local tenga
# DEBUG=True, para que la suite verifique las cabeceras reales de seguridad.
SECURE_HSTS_SECONDS = int(
    os.getenv(
        "SECURE_HSTS_SECONDS",
        "0" if (DEBUG and not _RUNNING_TESTS) else "31536000",
    )
)
# No incluir subdominios: casin.javierhenao.com se sirve aparte.
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", not DEBUG)
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not DEBUG)

# El sitio no usa estilos inline; se permite 'unsafe-inline' solo para el
# <style> mínimo del admin de Django. Los scripts inline llevan nonce.
# jsdelivr solo se usa para cargar Pyodide bajo demanda en la práctica de una
# clase de Aprendamos; el resto del sitio no depende de terceros.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [
        CSP.SELF,
        CSP.NONCE,
        CSP.WASM_UNSAFE_EVAL,
        "https://cdn.jsdelivr.net",
    ],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF, "data:", "https://i.ytimg.com"],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF, "https://cdn.jsdelivr.net"],
    "frame-src": ["https://www.youtube-nocookie.com"],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}


# Logs a stdout para verlos en Railway
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": os.getenv("LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}
