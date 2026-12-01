"""Celery app. Only used when TASK_RUNNER=celery; the default thread runner needs no broker."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("manga_factory")
# namespace="CELERY" so settings such as CELERY_BROKER_URL / CELERY_TASK_ALWAYS_EAGER take effect.
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
