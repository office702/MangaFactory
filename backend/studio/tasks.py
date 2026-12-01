"""Celery entry points (TASK_RUNNER=celery)."""
from celery import shared_task


@shared_task(acks_late=True)
def run_batch_task(batch_id: int):
    from .services.runner import run_batch

    run_batch(batch_id)
