"""Response/request shapes. They match frontend/src/api/types.ts field for field."""

from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app import models

RunStatus = Literal[
    "queued",
    "parsing",
    "searching",
    "scoring",
    "awaiting_approval",
    "applying",
    "done",
    "no_matches",
    "declined",
    "failed",
]
ApplyMode = Literal["fill_and_stop", "fill_and_submit"]


class RunPreferences(BaseModel):
    role: str
    location: str
    score_threshold: int


class JobOut(BaseModel):
    id: str
    title: str
    company: str
    location: str
    url: str
    board: str
    score: int
    verdict: str
    reasoning: str
    matched_skills: list[str]
    missing_skills: list[str]


class UnscoredJobOut(BaseModel):
    id: str
    title: str
    company: str
    url: str
    board: str


class ApplicationOut(BaseModel):
    id: str
    run_id: str
    job_id: str
    title: str
    company: str
    board: str
    url: str
    score: int
    status: str
    screenshot_url: str | None
    unfilled_required: list[str]
    error: str | None
    created_at: datetime


class RunOut(BaseModel):
    id: str
    status: RunStatus
    created_at: datetime
    preferences: RunPreferences
    resume_name: str
    found_count: int
    jobs: list[JobOut]
    unscored_jobs: list[UnscoredJobOut]
    approved_job_ids: list[str]
    mode: ApplyMode
    results: list[ApplicationOut]
    error: str | None


class ApproveIn(BaseModel):
    approved_job_ids: list[str] = Field(default_factory=list, max_length=50)
    mode: ApplyMode = "fill_and_stop"


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "unavailable"]


def job_out(job: models.Job) -> JobOut:
    return JobOut(
        id=job.job_key,
        title=job.title,
        company=job.company,
        location=job.location,
        url=job.url,
        board=job.board,
        score=job.score,
        verdict=job.verdict,
        reasoning=job.reasoning,
        matched_skills=job.matched_skills or [],
        missing_skills=job.missing_skills or [],
    )


def application_out(app: models.Application) -> ApplicationOut:
    shot = f"/api/artifacts/{Path(app.screenshot_path).name}" if app.screenshot_path else None
    return ApplicationOut(
        id=str(app.id),
        run_id=app.run_id,
        job_id=app.job_key,
        title=app.title,
        company=app.company,
        board=app.board,
        url=app.url,
        score=app.score,
        status=app.status,
        screenshot_url=shot,
        unfilled_required=app.unfilled_required or [],
        error=app.error,
        created_at=app.created_at,
    )


def run_out(run: models.Run) -> RunOut:
    return RunOut(
        id=run.id,
        status=run.status,  # type: ignore[arg-type]
        created_at=run.created_at,
        preferences=RunPreferences(role=run.role, location=run.location, score_threshold=run.score_threshold),
        resume_name=run.resume_name,
        found_count=run.found_count,
        jobs=[job_out(j) for j in run.jobs],
        unscored_jobs=[
            UnscoredJobOut(id=j.job_key, title=j.title, company=j.company, url=j.url, board=j.board)
            for j in run.unscored_jobs
        ],
        approved_job_ids=run.approved_job_ids or [],
        mode=run.mode,  # type: ignore[arg-type]
        results=[application_out(a) for a in run.applications],
        error=run.error,
    )
