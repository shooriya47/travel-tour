"""
Django settings for travel_config project (Django 6.1.4).

Security-hardened, environment-driven configuration for both local
development and production deployment. Secrets are loaded from `.env`
or OS environment variables — never hardcoded in source control.
"""

import os
import ipaddress
from urllib.parse import urlsplit, unquote, parse_qs
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal dependency-free .env loader (does not override existing OS env)."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


# ==========================================
# CORE ENVIRONMENT & SECRETS
# ==========================================

DJANGO_ENV = os.environ.get("DJANGO_ENV", "development").strip().lower()
IS_PRODUCTION = DJANGO_ENV == "production"
OFFICIAL_SITE_BASE_URL = "https://www.letstravels.com"
SITE_BASE_URL = (
    os.environ.get("DJANGO_SITE_BASE_URL", "").strip().rstrip("/")
    or (OFFICIAL_SITE_BASE_URL if IS_PRODUCTION else "")
)
PREPEND_WWW = _env_bool("DJANGO_PREPEND_WWW", IS_PRODUCTION)
if IS_PRODUCTION and SITE_BASE_URL:
    parsed_site = urlsplit(SITE_BASE_URL)
    if parsed_site.scheme != "https" or not parsed_site.netloc or parsed_site.path not in ("", "/"):
        raise RuntimeError("DJANGO_SITE_BASE_URL must be an HTTPS origin without a path.")

DEBUG = _env_bool("DJANGO_DEBUG", default=not IS_PRODUCTION)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if IS_PRODUCTION:
        raise RuntimeError(
            "DJANGO_SECRET_KEY environment variable must be set in production."
        )
    # Local fallback only if .env is deleted during dev
    from django.core.management.utils import get_random_secret_key
    SECRET_KEY = get_random_secret_key()

ALLOWED_HOSTS = _env_list(
    "DJANGO_ALLOWED_HOSTS",
    ["127.0.0.1", "localhost"] if not IS_PRODUCTION else [],
)
# Temporary Cloudflare Quick Tunnel support — development only
if DEBUG:
    ALLOWED_HOSTS = [
        *ALLOWED_HOSTS,
        ".trycloudflare.com",
    ]

CSRF_TRUSTED_ORIGINS = _env_list("DJANGO_CSRF_TRUSTED_ORIGINS", [])

# Temporary Cloudflare Quick Tunnel support — development only
if DEBUG:
    CSRF_TRUSTED_ORIGINS = [
        *CSRF_TRUSTED_ORIGINS,
        "https://*.trycloudflare.com",
    ]

if IS_PRODUCTION:
    if DEBUG:
        raise RuntimeError("Production configuration must set DJANGO_DEBUG=False.")
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        raise RuntimeError("Production requires explicit DJANGO_ALLOWED_HOSTS; wildcard hosts are not allowed.")
    for host in ALLOWED_HOSTS:
        if "://" in host or "/" in host or not host.strip():
            raise RuntimeError("DJANGO_ALLOWED_HOSTS entries must be hostnames without schemes or paths.")
    if not CSRF_TRUSTED_ORIGINS:
        raise RuntimeError("Production requires explicit HTTPS DJANGO_CSRF_TRUSTED_ORIGINS.")
    for origin in CSRF_TRUSTED_ORIGINS:
        parsed_origin = urlsplit(origin)
        if parsed_origin.scheme != "https" or not parsed_origin.netloc or parsed_origin.path not in ("", "/"):
            raise RuntimeError("Production CSRF trusted origins must be HTTPS origins without paths.")
        origin_host = parsed_origin.hostname or ""
        if origin_host not in ALLOWED_HOSTS:
            raise RuntimeError("Each production CSRF trusted origin must match a configured allowed host.")

ADMIN_URL = os.environ.get("DJANGO_ADMIN_URL", "admin/").lstrip("/")
if not ADMIN_URL.endswith("/"):
    ADMIN_URL += "/"


# ==========================================
# APPLICATION DEFINITION
# ==========================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "lets_travel_core.apps.LetsTravelCoreConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "lets_travel_core.middleware.SecurityHeadersMiddleware",
]

ROOT_URLCONF = "travel_config.urls"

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
                "lets_travel_core.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "travel_config.wsgi.application"


# ==========================================
# DATABASE & PERFORMANCE
# ==========================================
_DATABASE_ENGINE = os.environ.get("DJANGO_DATABASE_ENGINE", "sqlite").strip().lower()

if _DATABASE_ENGINE == "sqlite":
    _DATABASE_NAME = os.environ.get("DJANGO_DATABASE_NAME", "").strip()

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(_DATABASE_NAME).resolve() if _DATABASE_NAME else BASE_DIR / "db.sqlite3",
            "CONN_MAX_AGE": 60,
            "OPTIONS": {"timeout": 20},
        }
    }

elif _DATABASE_ENGINE == "postgresql":

    # Direct URL can be supplied separately for migrations.
    # Otherwise, use Prisma's pooled connection for website traffic.
    _POSTGRES_URL = (
        os.environ.get("DJANGO_DATABASE_URL", "").strip()
        or os.environ.get("TRAVEL_TOUR_POSTGRES_DATABASE_URL_POOLED", "").strip()
        or os.environ.get("TRAVEL_TOUR_POSTGRES_PRISMA_DATABASE_URL", "").strip()
        or os.environ.get("TRAVEL_TOUR_POSTGRES_DATABASE_URL", "").strip()
    )

    if not _POSTGRES_URL:
        raise RuntimeError("Prisma PostgreSQL connection URL is missing.")

    _DB_URL = urlsplit(_POSTGRES_URL)

    if _DB_URL.scheme not in {"postgres", "postgresql"}:
        raise RuntimeError("Invalid PostgreSQL connection URL.")

    if not _DB_URL.hostname or not _DB_URL.path.strip("/"):
        raise RuntimeError("PostgreSQL connection URL is incomplete.")

    _DB_QUERY = parse_qs(_DB_URL.query)

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(_DB_URL.path.lstrip("/")),
            "USER": unquote(_DB_URL.username or ""),
            "PASSWORD": unquote(_DB_URL.password or ""),
            "HOST": _DB_URL.hostname,
            "PORT": str(_DB_URL.port or 5432),
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": True,
            "DISABLE_SERVER_SIDE_CURSORS": True,
            "OPTIONS": {
                "sslmode": _DB_QUERY.get("sslmode", ["require"])[0],
                "connect_timeout": 10,
            },
        }
    }

else:
    raise RuntimeError(
        "DJANGO_DATABASE_ENGINE must be 'sqlite' or 'postgresql'."
    )

# Cache backend — LocMemCache locally; environment-driven shared cache in production
_CACHE_BACKEND = os.environ.get("DJANGO_CACHE_BACKEND", "").strip()
_CACHE_LOCATION = os.environ.get("DJANGO_CACHE_LOCATION", "").strip()
if _CACHE_BACKEND:
    CACHES = {
        "default": {
            "BACKEND": _CACHE_BACKEND,
            "LOCATION": _CACHE_LOCATION or "lets-travel-cache",
            "TIMEOUT": int(os.environ.get("DJANGO_CACHE_TIMEOUT", "300")),
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "lets-travel-cache",
            "TIMEOUT": 300,
        }
    }
    if IS_PRODUCTION:
        raise RuntimeError("Production requires DJANGO_CACHE_BACKEND for shared rate limiting.")


# ==========================================
# SESSION, COOKIE & BROWSER SECURITY
# ==========================================

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8  # 8-hour staff session expiry
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

# Limit request body size to mitigate large-payload DoS attacks
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024  # 2 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024  # 2 MB

if IS_PRODUCTION:
    SECURE_SSL_REDIRECT = _env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "0"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = _env_bool("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
    SECURE_HSTS_PRELOAD = _env_bool("DJANGO_SECURE_HSTS_PRELOAD", False)
    TRUSTED_PROXY_CIDRS = _env_list("DJANGO_TRUSTED_PROXY_CIDRS", [])
    try:
        TRUSTED_PROXY_CIDRS = [str(ipaddress.ip_network(value, strict=False)) for value in TRUSTED_PROXY_CIDRS]
    except ValueError as exc:
        raise RuntimeError("DJANGO_TRUSTED_PROXY_CIDRS contains an invalid network.") from exc
    if _env_bool("DJANGO_TRUST_PROXY_SSL_HEADER", False):
        if not TRUSTED_PROXY_CIDRS:
            raise RuntimeError("Proxy SSL header trust requires DJANGO_TRUSTED_PROXY_CIDRS.")
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    else:
        TRUSTED_PROXY_CIDRS = []


# ==========================================
# PASSWORD VALIDATION
# ==========================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# ==========================================
# INTERNATIONALIZATION
# ==========================================

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Karachi"
USE_I18N = True
USE_TZ = True


# ==========================================
# STATIC & MEDIA FILES
# ==========================================

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = os.environ.get("DJANGO_MEDIA_URL", "/media/").strip() or "/media/"
_MEDIA_ROOT = os.environ.get("DJANGO_MEDIA_ROOT", "").strip()
MEDIA_ROOT = Path(_MEDIA_ROOT).resolve() if _MEDIA_ROOT else BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ==========================================
# EMAIL (DJANGO 6.1 MAILERS API)
# ==========================================

_EMAIL_HOST = os.environ.get("EMAIL_HOST", "").strip()
SMTP_EMAIL_ENABLED = bool(_EMAIL_HOST)
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "Let's Travel & Tours <info@letstravels.com>"
)
ENQUIRY_NOTIFICATION_EMAIL = os.environ.get(
    "ENQUIRY_NOTIFICATION_EMAIL", "info@letstravels.com"
).strip()

if _EMAIL_HOST:
    _EMAIL_USE_TLS = _env_bool("EMAIL_USE_TLS", True)
    _EMAIL_USE_SSL = _env_bool("EMAIL_USE_SSL", False)
    if _EMAIL_USE_TLS and _EMAIL_USE_SSL:
        raise RuntimeError("EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be enabled.")
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": _EMAIL_HOST,
                "port": int(os.environ.get("EMAIL_PORT", "587")),
                "username": os.environ.get("EMAIL_HOST_USER", ""),
                "password": os.environ.get("EMAIL_HOST_PASSWORD", ""),
                "use_tls": _EMAIL_USE_TLS,
                "use_ssl": _EMAIL_USE_SSL,
                "timeout": 10,
            },
        },
    }
else:
    if IS_PRODUCTION:
        raise RuntimeError("Production requires EMAIL_HOST; console email is development-only.")
    MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.console.EmailBackend",
        },
    }

if IS_PRODUCTION and not ENQUIRY_NOTIFICATION_EMAIL.strip():
    raise RuntimeError("Production requires ENQUIRY_NOTIFICATION_EMAIL.")


# ==========================================
# LOGGING (SECURITY & ERROR VISIBILITY)
# ==========================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "loggers": {
        # Unhandled errors, so a 500 page always leaves a traceback in the host's logs
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
        "lets_travel_core.security": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
