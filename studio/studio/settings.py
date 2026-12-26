from pathlib import Path
import os
import secrets
import time

BASE_DIR = Path(__file__).resolve().parent.parent
VIDEOS_ROOT = BASE_DIR.parent
DATA_ROOT = VIDEOS_ROOT / "data"

# Local-only overrides. This file is intentionally gitignored.
try:
    from studio.local_settings import *  # noqa: F401,F403
except ImportError:
    pass


def _persistent_secret_key() -> str:
    """Load or atomically create this installation's Django secret key."""
    runtime_dir = DATA_ROOT / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    key_path = runtime_dir / "django_secret_key.txt"

    for _ in range(3):
        try:
            existing = key_path.read_text(encoding="utf-8").strip()
        except OSError:
            existing = ""
        if existing:
            return existing
        if key_path.exists():
            # Another process may be publishing its key right now.
            time.sleep(0.05)
            try:
                existing = key_path.read_text(encoding="utf-8").strip()
            except OSError:
                existing = ""
            if existing:
                return existing

        candidate = secrets.token_urlsafe(64)
        temp_path = runtime_dir / f".django_secret_key.{os.getpid()}.{secrets.token_hex(8)}.tmp"
        try:
            with open(temp_path, "x", encoding="utf-8") as handle:
                handle.write(candidate)
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temp_path, 0o600)
            except OSError:
                pass
            try:
                # Publishing the complete file via hard link is atomic and never
                # overwrites a key created concurrently by another process.
                os.link(temp_path, key_path)
            except FileExistsError:
                pass
            except OSError:
                # Fallback for filesystems without hard-link support.
                try:
                    fd = os.open(str(key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                except FileExistsError:
                    pass
                else:
                    with os.fdopen(fd, "w", encoding="utf-8") as handle:
                        handle.write(candidate)
                        handle.flush()
                        os.fsync(handle.fileno())
        finally:
            try:
                temp_path.unlink()
            except OSError:
                pass

    try:
        key = key_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise RuntimeError("Could not read the persistent Django secret key from data/runtime.") from exc
    if not key:
        raise RuntimeError("Could not initialize the persistent Django secret key in data/runtime.")
    return key


_secret_key = (os.environ.get("DJANGO_SECRET_KEY") or os.environ.get("SECRET_KEY") or "").strip()
_local_secret = globals().get("SECRET_KEY")
if not _secret_key and isinstance(_local_secret, str):
    _secret_key = _local_secret.strip()
if not _secret_key:
    _secret_key = _persistent_secret_key()
SECRET_KEY = _secret_key
del _secret_key, _local_secret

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
