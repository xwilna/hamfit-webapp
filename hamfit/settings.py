import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env_list(name, default=""):
    return [part.strip() for part in os.getenv(name, default).split(",") if part.strip()]


DEBUG = os.getenv("DJANGO_DEBUG") == "1"
ENABLE_DEMO_TEMPLATES = (
    os.getenv("HAMFIT_ENVIRONMENT") == "development" and os.getenv("HAMFIT_ENABLE_DEMO_TEMPLATES") == "1"
)
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY") or ("django-insecure-hamfit-local-only" if DEBUG else "")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_FRONTEND_ORIGINS")
CORS_ALLOWED_ORIGINS = CSRF_TRUSTED_ORIGINS
CORS_ALLOW_CREDENTIALS = True
CORS_URLS_REGEX = r"^/api/"
CSRF_FAILURE_VIEW = "training.views.csrf_failure"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "training.apps.TrainingConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "hamfit.urls"
WSGI_APPLICATION = "hamfit.wsgi.application"
ASGI_APPLICATION = "hamfit.asgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {
        "context_processors": [
            "django.template.context_processors.request",
            "django.contrib.auth.context_processors.auth",
            "django.contrib.messages.context_processors.messages",
        ],
    },
}]

if os.getenv("HAMFIT_TESTING") == "1":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
else:
    database_url = os.getenv("DATABASE_URL")
    if not database_url or urlsplit(database_url).scheme not in {"postgres", "postgresql"}:
        raise ImproperlyConfigured("Set DATABASE_URL to the PostgreSQL URI in the repository root .env.")
    database = dj_database_url.parse(database_url, conn_max_age=0)
    if database["HOST"].endswith(".supabase.com") or database["HOST"].endswith(".supabase.co"):
        options = database.setdefault("OPTIONS", {})
        if options.get("sslmode") not in {"verify-ca", "verify-full"}:
            options["sslmode"] = "require"
        if os.getenv("PGSSLROOTCERT"):
            options.update(sslmode="verify-full", sslrootcert=os.environ["PGSSLROOTCERT"])
    DATABASES = {"default": database}

AUTH_USER_MODEL = "training.User"
AUTHENTICATION_BACKENDS = ["training.auth.EmailOrPhoneBackend"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Tehran"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = 3600 if not DEBUG else 0

FRONTEND_URL = os.getenv("DJANGO_FRONTEND_URL", "http://localhost:8000").rstrip("/")
DEFAULT_FROM_EMAIL = os.getenv("DJANGO_FROM_EMAIL") or "HamFit <noreply@hamfit.invalid>"
PASSWORD_RESET_TIMEOUT = 60 * 60
email_url = urlsplit(os.getenv("DJANGO_EMAIL_URL", ""))
if email_url.scheme in {"smtp", "smtps"} and email_url.hostname:
    EMAIL_HOST = email_url.hostname
    EMAIL_PORT = email_url.port or (465 if email_url.scheme == "smtps" else 587)
    EMAIL_HOST_USER = unquote(email_url.username or "")
    EMAIL_HOST_PASSWORD = unquote(email_url.password or "")
    EMAIL_USE_TLS = email_url.scheme == "smtp"
    EMAIL_USE_SSL = email_url.scheme == "smtps"
    EMAIL_TIMEOUT = 10
elif DEBUG:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
else:
    raise ImproperlyConfigured("Set DJANGO_EMAIL_URL to an SMTP connection URL.")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_RATES": {"account": "15/hour"},
    "NUM_PROXIES": int(os.getenv("DJANGO_PROXY_COUNT", "0")),
}
SPECTACULAR_SETTINGS = {
    "TITLE": "HamFit API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
