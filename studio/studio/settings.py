from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent
VIDEOS_ROOT = BASE_DIR.parent
DATA_ROOT = VIDEOS_ROOT / "data"

# Local-only overrides. This file is intentionally gitignored.
try:
    from studio.local_settings import *  # noqa: F401,F403
except ImportError:
    SECRET_KEY = "django-insecure-change-this-local-only-key"

DEBUG = globals().get("DEBUG", False)
ALLOWED_HOSTS = globals().get("ALLOWED_HOSTS", ["127.0.0.1", "localhost", "testserver"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "rest_framework",
    "django_filters",
    "library",
    "analytics",
    "content",
    "exports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "studio.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "studio.wsgi.application"

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Athens"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
ASSETS_URL = "/assets/"
ASSETS_ROOT = DATA_ROOT
STUDIO_ASSETS_URL = "/studio-assets/"
STUDIO_ASSETS_ROOT = DATA_ROOT / "assets"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = True
WHITENOISE_MAX_AGE = 0

CSRF_TRUSTED_ORIGINS = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
]
_studio_port = os.environ.get("STUDIO_PORT", "").strip()
if _studio_port.isdigit() and _studio_port != "8000":
    CSRF_TRUSTED_ORIGINS.extend([
        f"http://127.0.0.1:{_studio_port}",
        f"http://localhost:{_studio_port}",
    ])
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_HTTPONLY = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 100,
}

# Local legacy publishing service retained for the separate legacy workflow.
SOCIALD_URL = "http://127.0.0.1:8790"
SOCIAL_FB_PAGE_URL = ""

CATCHSTATS_API_BASE = "https://www.catchandstats.com/api"
PLAYWRIGHT_HEADLESS = True
