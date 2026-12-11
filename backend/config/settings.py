"""Django settings. Everything environment-specific comes from .env at the repo root."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
REPO_DIR = BASE_DIR.parent
# .env is committed (shared defaults); secrets such as API keys go in the git-ignored .env.local,
# which is loaded first so its values win. Tests skip it so they never call a paid API.
TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"
if not TESTING:
    load_dotenv(REPO_DIR / ".env.local")
load_dotenv(REPO_DIR / ".env")


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = [h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "studio",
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
ASGI_APPLICATION = "config.asgi.application"

DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "studio.sqlite3",
        "OPTIONS": {"timeout": 20},
    }
}

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "media"))
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["studio.auth.StaticTokenAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["studio.auth.HasStaticToken"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PAGINATION_CLASS": None,
    "UNAUTHENTICATED_USER": None,
}

# --- studio ---
API_TOKEN = os.getenv("API_TOKEN", "").strip()
TASK_RUNNER = os.getenv("TASK_RUNNER", "thread").strip()  # thread | celery | sync (tests)
TASK_THREADS = int(os.getenv("TASK_THREADS", "4"))
DEFAULT_IMAGE_PROVIDER = os.getenv("DEFAULT_IMAGE_PROVIDER", "mock").strip()
HEALTHCAREGAME_DIR = Path(os.getenv("HEALTHCAREGAME_DIR", "E:/Project/healthcaregame"))
EXPORT_SCENES_DIR = Path(os.getenv("EXPORT_SCENES_DIR") or (REPO_DIR / "export" / "scenes"))
GENERATION_MAX_RETRIES = int(os.getenv("GENERATION_MAX_RETRIES", "2"))

# Qianwen (DashScope-compatible) image / video models
QWEN_API_KEY = "" if TESTING else (os.getenv("QWEN_API_KEY") or os.getenv("DASHSCOPE_API_KEY") or "").strip()
QWEN_BASE_URL = os.getenv("QWEN_BASE_URL", "https://maas.qianwenaiapi.com/api/v1").strip()
QWEN_IMAGE_MODEL = os.getenv("QWEN_IMAGE_MODEL", "qwen-image-2.1-pro").strip()
QWEN_WAN_IMAGE_MODEL = os.getenv("QWEN_WAN_IMAGE_MODEL", "wan2.7-image-pro").strip()
QWEN_VIDEO_MODEL = os.getenv("QWEN_VIDEO_MODEL", "happywan-prime").strip()
# DeepSeek (OpenAI-compatible) plans scenes from a surgery record and expands prompts. Key in .env.local.
DEEPSEEK_API_KEY = "" if TESTING else os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip()
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()
VIDEO_THREADS = int(os.getenv("VIDEO_THREADS", "2"))
# Background removal model for cut-outs (rembg). Keep a commercially usable one: isnet-general-use / u2net are MIT/Apache.
REMBG_MODEL = os.getenv("REMBG_MODEL", "isnet-general-use")

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/0")
CELERY_TASK_ALWAYS_EAGER = False
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"studio": {"handlers": ["console"], "level": "INFO"}},
}
