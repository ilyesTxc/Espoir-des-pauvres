"""Django settings (backend only: no views, no frontend yet).

Everything that depends on the machine is read from the environment or from the git-ignored
Backend/.env (see .env.example). Production is the default: DEBUG is false unless DEBUG=1, and
without DEBUG the application refuses to start when SECRET_KEY is missing. The tests use
config.settings_test.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Read KEY=VALUE lines from a git-ignored .env file (existing variables win)."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _env_bool(name: str) -> bool:
    """True for 1, true, yes or on (any case); false otherwise, also when it is missing."""
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.environ.get(name, "").strip()
    if not value:
        return default
    try:
        return int(value)
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be a whole number, not {value!r}.") from None


def _env_list(name: str) -> list[str]:
    """A comma-separated list ("a.tn, b.tn"); empty entries are dropped."""
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


_load_dotenv(BASE_DIR / ".env")

# Production unless DEBUG=1 (development machine only).
DEBUG = _env_bool("DEBUG")
SECRET_KEY = os.environ.get("SECRET_KEY", "").strip()
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "SECRET_KEY is not set. Put it in Backend/.env (see .env.example), "
            "or set DEBUG=1 on a development machine."
        )
    # Not a secret: a placeholder used with DEBUG only, never in production.
    SECRET_KEY = "django-insecure-development-only"  # nosec B105
ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "app",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# HTML pages: Django templates in app/templates (no JavaScript framework).
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "app.context_processors.link_validity",
                "app.context_processors.unread_notifications",
                "app.context_processors.submission_key",
            ],
        },
    },
]

# CSS in app/static. `collectstatic` copies it to STATIC_ROOT for the web server in production.
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# The built web application (`npm run build` in Frontend/): its files are served under
# /static/spa/ and its index.html by app.views.spa.
FRONTEND_DIST = BASE_DIR.parent / "Frontend" / "dist"
STATICFILES_DIRS = [("spa", FRONTEND_DIST)] if FRONTEND_DIST.is_dir() else []

AUTH_USER_MODEL = "app.Member"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"

# Django's standard password rules.
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Session ends after 1 hour without activity.
SESSION_COOKIE_AGE = 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True

# HTTPS only in production (the development server has no HTTPS): cookies sent over HTTPS only,
# HTTP redirected to HTTPS, and browsers told to use HTTPS only (HSTS, one year by default).
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = _env_int("SECURE_HSTS_SECONDS", 365 * 24 * 60 * 60)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# Behind a proxy that ends HTTPS, Django sees plain HTTP and would redirect for ever: it can then
# read the X-Forwarded-Proto header. Off by default: without a proxy that sets the header itself,
# anyone could send it and pass for HTTPS.
if _env_bool("SECURE_PROXY_SSL_HEADER"):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# A refused CSRF token: JSON for the API, Django's page elsewhere.
CSRF_FAILURE_VIEW = "app.api.http.csrf_failure"

# Login lockout per IP address: 5 failed logins in a row block the address for 15 minutes.
LOGIN_MAX_FAILED_ATTEMPTS = 5
LOGIN_LOCKOUT_MINUTES = 15

# SQLite by default (tests, CI). Set DB_ENGINE=mysql to use MySQL.
if os.environ.get("DB_ENGINE") == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.environ.get("DB_NAME", "projet_gl"),
            "USER": os.environ.get("DB_USER", "gl"),
            "PASSWORD": os.environ.get("DB_PASSWORD", ""),
            "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "3306"),
            "OPTIONS": {"charset": "utf8mb4"},
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            # SQLITE_PATH keeps the end-to-end and performance runs off the developer's data.
            "NAME": os.environ.get("SQLITE_PATH") or BASE_DIR / "db.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "en"  # the whole interface is in English (Step 15b), as the Gherkin
TIME_ZONE = "Africa/Tunis"
USE_I18N = True
USE_TZ = True

# Backup files (database exports, with personal data): a private folder, outside static/,
# git-ignored, downloaded only by an administrator through the Administration page.
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR") or BASE_DIR / "backups")

# Name printed in the header of every PDF document.
ASSOCIATION_NAME = os.environ.get("ASSOCIATION_NAME", "L'espoir des Pauvres")

# Confirmation links and notifications (emails only).
CONFIRMATION_LINK_BASE_URL = os.environ.get(
    "CONFIRMATION_LINK_BASE_URL", "http://localhost:8000/confirmations/"
)
NOTIFICATION_GATEWAY = "app.gateways.DjangoEmailGateway"
NOTIFICATION_LANGUAGE = os.environ.get("NOTIFICATION_LANGUAGE", "en")  # "en" (default) or "fr"

# Email: set EMAIL_HOST (and the credentials) to send for real through any SMTP provider;
# otherwise emails are only printed in the console.
if os.environ.get("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["EMAIL_HOST"]
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "1") == "1"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "L'espoir des Pauvres <no-reply@localhost>"
)
