"""Celery entrypoint:  celery -A worker.tasks:celery_app worker"""

import logging

from celery.signals import worker_ready
from dotenv import load_dotenv

from app.db import SessionLocal, init_db
from app.models import Run
from app.queue import RESUME_RUN, START_RUN, celery_app
from worker import runner
from worker.agent_adapter import open_agent

# Outside Docker, pick up the repo's .env (compose passes it in itself). This has to
# happen before agent.graph is imported, which open_agent() does lazily.
load_dotenv()

log = logging.getLogger(__name__)

__all__ = ["celery_app", "start_run", "resume_run"]


@worker_ready.connect
def _ensure_tables(**_: object) -> None:
    init_db()


def _fail(run_id: str, exc: Exception) -> str:
    """The runner handles agent errors itself; this catches what happens before it
    gets control (agent import, checkpointer connection), so no run is left 'queued'."""
    log.exception("Run %s failed before the agent started", run_id)
    with SessionLocal() as db:
        run = db.get(Run, run_id)
        if run is not None:
            run.status, run.error = "failed", f"The worker could not start the agent: {exc}"
            db.commit()
    return "failed"


@celery_app.task(name=START_RUN)
def start_run(run_id: str) -> str | None:
    try:
        with open_agent() as agent:
            return runner.start_run(run_id, agent, SessionLocal)
    except Exception as exc:  # noqa: BLE001
        return _fail(run_id, exc)


@celery_app.task(name=RESUME_RUN)
def resume_run(run_id: str) -> str | None:
    try:
        with open_agent() as agent:
            return runner.resume_run(run_id, agent, SessionLocal)
    except Exception as exc:  # noqa: BLE001
        return _fail(run_id, exc)
