"""Failures before the runner takes over (agent import, checkpointer connection)."""

from contextlib import contextmanager

import pytest

from app.models import Run
from worker import tasks


@contextmanager
def broken_agent():
    raise ConnectionError("checkpointer is down")
    yield


@pytest.mark.parametrize(("task", "status"), [(tasks.start_run, "queued"), (tasks.resume_run, "applying")])
def test_setup_failure_marks_the_run_failed(monkeypatch, session_factory, task, status):
    monkeypatch.setattr(tasks, "open_agent", broken_agent)
    with session_factory() as db:
        db.add(Run(id="r1", status=status, resume_name="cv.pdf", resume_path="/tmp/cv.pdf"))
        db.commit()

    assert task("r1") == "failed"
    with session_factory() as db:
        run = db.get(Run, "r1")
        assert run.status == "failed"
        assert "checkpointer is down" in run.error
