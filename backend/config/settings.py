import os
from decimal import Decimal
from pathlib import Path

from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-torobjob-key-change-in-production")
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend").split(",")
CSRF_TRUSTED_ORIGINS = [
    value for value in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if value
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "django_filters",
    "drf_spectacular",
    "jobs",
    "career",
    "intelligence",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "career.middleware.ResumeUploadLimitMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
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
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "torobjob"),
        "USER": os.getenv("POSTGRES_USER", "torobjob"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", "torobjob"),
        "HOST": os.getenv("POSTGRES_HOST", "localhost"),
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = Path(os.getenv("PRIVATE_MEDIA_ROOT", BASE_DIR / "private_media"))
MEDIA_URL = "/private-media/"
FILE_UPLOAD_PERMISSIONS = 0o600
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o700
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        "OPTIONS": {"file_permissions_mode": 0o644, "directory_permissions_mode": 0o755},
    },
}
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = (
    os.getenv("DJANGO_SECURE_COOKIES", "false").lower() == "true"
)
SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "false").lower() == "true"
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
if os.getenv("DJANGO_TRUST_PROXY", "false").lower() == "true":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0"))
PASSWORD_RESET_TIMEOUT = 3600
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() == "true"
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "TorobJob <noreply@localhost>")
PUBLIC_APP_URL = os.getenv("PUBLIC_APP_URL", "")
PASSWORD_RESET_ENABLED = bool(EMAIL_HOST and PUBLIC_APP_URL)
CACHE_URL = os.getenv("CACHE_URL")
CACHES = (
    {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": CACHE_URL}}
    if CACHE_URL
    else {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_THROTTLE_RATES": {
        "account": "120/min",
        "account_identity": "10/min",
        "resumes": "30/hour",
        "ai_search": "30/min",
        "ai_read": "120/min",
        "ai_analysis": "10/min",
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "jobs.pagination.JobPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}
SPECTACULAR_SETTINGS = {
    "TITLE": "TorobJob API",
    "DESCRIPTION": "Unified job search, personal career profiles and application tracking",
    "VERSION": "0.2.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
CELERY_BROKER_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_TASK_IGNORE_RESULT = True
CELERY_WORKER_HIJACK_ROOT_LOGGER = False
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_SOFT_TIME_LIMIT = 900
CELERY_TASK_TIME_LIMIT = 960
CELERY_BEAT_SCHEDULE = {
    "collect-jobs-every-six-hours": {
        "task": "jobs.tasks.schedule_collection",
        "schedule": crontab(minute=0, hour="*/6"),
    },
    "career-alerts-every-fifteen-minutes": {
        "task": "career.tasks.schedule_alerts",
        "schedule": crontab(minute="*/15"),
    },
    "index-jobs-every-five-minutes": {
        "task": "intelligence.tasks.refresh_catalog",
        "schedule": crontab(minute="*/5"),
    },
    "clean-ai-runs-hourly": {
        "task": "intelligence.tasks.clean_runs",
        "schedule": crontab(minute=35),
    },
    "expire-jobs-hourly": {"task": "jobs.tasks.expire_jobs", "schedule": crontab(minute=15)},
}
CRAWLER_USER_AGENT = os.getenv(
    "CRAWLER_USER_AGENT", "TorobJobBot/0.1 (unofficial recruitment challenge)"
)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.json.JsonFormatter",
            "fmt": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": os.getenv("LOG_LEVEL", "INFO")},
    "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}


# All provider settings are server-side. An empty key keeps network AI disabled.
AI_ENABLED = os.getenv("AI_ENABLED", "true").lower() == "true"
AI_PROVIDER = os.getenv("AI_PROVIDER", "openai")
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://api.openai.com/v1")
AI_API_KEY = os.getenv("AI_API_KEY") or os.getenv("OPENAI_API_KEY", "")
AI_ALLOW_KEYLESS = os.getenv("AI_ALLOW_KEYLESS", "false").lower() == "true"
AI_ALLOW_PRIVATE_DATA = os.getenv("AI_ALLOW_PRIVATE_DATA", "false").lower() == "true"
AI_CHAT_MODEL = os.getenv("AI_CHAT_MODEL", "gpt-4o-mini")
AI_CHAT_TOKEN_PARAMETER = os.getenv("AI_CHAT_TOKEN_PARAMETER", "max_tokens")
AI_CHAT_REASONING_EFFORT = os.getenv("AI_CHAT_REASONING_EFFORT", "")
AI_CHAT_MIN_INTERVAL_SECONDS = max(0, int(os.getenv("AI_CHAT_MIN_INTERVAL_SECONDS", "0")))
AI_EMBEDDING_MIN_INTERVAL_SECONDS = max(0, int(os.getenv("AI_EMBEDDING_MIN_INTERVAL_SECONDS", "0")))
AI_EMBEDDING_MODEL = os.getenv("AI_EMBEDDING_MODEL", "text-embedding-3-small")
AI_EMBEDDING_DIMENSIONS = int(os.getenv("AI_EMBEDDING_DIMENSIONS", "1536"))
AI_SEND_EMBEDDING_DIMENSIONS = os.getenv("AI_SEND_EMBEDDING_DIMENSIONS", "true").lower() == "true"
AI_RESPONSE_FORMAT = os.getenv("AI_RESPONSE_FORMAT", "schema")
AI_TIMEOUT_SECONDS = int(os.getenv("AI_TIMEOUT_SECONDS", "15"))
AI_MAX_OUTPUT_TOKENS = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "1000"))
AI_DAILY_REQUEST_LIMIT = int(os.getenv("AI_DAILY_REQUEST_LIMIT", "500"))
AI_INDEX_BATCH_SIZE = int(os.getenv("AI_INDEX_BATCH_SIZE", "40"))
AI_REMOTE_BATCH_SIZE = int(os.getenv("AI_REMOTE_BATCH_SIZE", "10"))
AI_INPUT_COST_PER_MILLION = (
    Decimal(os.environ["AI_INPUT_COST_PER_MILLION"])
    if os.getenv("AI_INPUT_COST_PER_MILLION")
    else None
)
AI_OUTPUT_COST_PER_MILLION = (
    Decimal(os.environ["AI_OUTPUT_COST_PER_MILLION"])
    if os.getenv("AI_OUTPUT_COST_PER_MILLION")
    else None
)
AI_EMBEDDING_COST_PER_MILLION = (
    Decimal(os.environ["AI_EMBEDDING_COST_PER_MILLION"])
    if os.getenv("AI_EMBEDDING_COST_PER_MILLION")
    else None
)
