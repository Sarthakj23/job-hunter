import os
import tempfile
from pathlib import Path

# Settings are read at import time, so point them somewhere disposable first.
# CI overrides DATABASE_URL to run the same tests against a real Postgres.
_tmp = Path(tempfile.mkdtemp(prefix="jh-tests-"))
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp / 'test.db'}")
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")
os.environ["ARTIFACT_DIR"] = str(_tmp / "artifacts")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models, queue  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

PDF = b"%PDF-1.4\n% test resume\n"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def enqueued(monkeypatch):
    """Capture tasks instead of sending them to Redis."""
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(queue, "enqueue_start", lambda run_id: calls.append(("start", run_id)))
    monkeypatch.setattr(queue, "enqueue_resume", lambda run_id: calls.append(("resume", run_id)))
    return calls


@pytest.fixture
def client(enqueued):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def session_factory():
    return SessionLocal


def make_job(key: str, score: int, url: str | None = None) -> models.Job:
    return models.Job(
        job_key=key,
        title=f"Engineer {key}",
        company="Acme",
        location="Remote",
        url=url or f"https://boards.greenhouse.io/acme/jobs/{key}",
        board="Greenhouse",
        score=score,
        verdict="strong",
        reasoning="Good fit.",
        matched_skills=["Python"],
        missing_skills=[],
    )


@pytest.fixture
def awaiting_run():
    """A run paused at the approval step with two shortlisted jobs."""
    with SessionLocal() as db:
        run = models.Run(
            id="run123",
            status="awaiting_approval",
            role="Backend",
            location="Remote",
            score_threshold=70,
            resume_name="cv.pdf",
            resume_path="/tmp/cv.pdf",
            found_count=12,
        )
        run.jobs = [make_job("aaa", 91), make_job("bbb", 75)]
        db.add(run)
        db.commit()
    return "run123"
