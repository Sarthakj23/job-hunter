"""The API only *sends* tasks, by name, so it never imports the agent or Playwright.
The worker (worker/tasks.py) registers the same names against this Celery app."""

from celery import Celery

from app.config import get_settings

START_RUN = "job_hunter.start_run"
RESUME_RUN = "job_hunter.resume_run"

celery_app = Celery("job_hunter", broker=get_settings().redis_url)
celery_app.conf.update(
    task_acks_late=True,  # a worker crash re-queues the task instead of losing it
    worker_prefetch_multiplier=1,  # one browser session at a time per worker
    broker_connection_retry_on_startup=True,
    task_default_queue="runs",
)


def enqueue_start(run_id: str) -> None:
    celery_app.send_task(START_RUN, args=[run_id])


def enqueue_resume(run_id: str) -> None:
    celery_app.send_task(RESUME_RUN, args=[run_id])
