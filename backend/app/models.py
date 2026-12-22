from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Run(Base):
    """One pass of the agent: resume in, shortlist out, applications after approval.
    The LangGraph thread_id is the run id, so the checkpoint and the row line up."""

    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    role: Mapped[str] = mapped_column(String(200), default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    score_threshold: Mapped[int] = mapped_column(Integer, default=70)
    resume_name: Mapped[str] = mapped_column(String(255))
    resume_path: Mapped[str] = mapped_column(String(500))
    found_count: Mapped[int] = mapped_column(Integer, default=0)
    mode: Mapped[str] = mapped_column(String(20), default="fill_and_stop")
    approved_job_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    jobs: Mapped[list["Job"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="Job.score.desc()"
    )
    unscored_jobs: Mapped[list["UnscoredJob"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="UnscoredJob.id"
    )
    applications: Mapped[list["Application"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="Application.id"
    )


class Job(Base):
    """A shortlisted posting (at or above the run's threshold)."""

    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("run_id", "job_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    job_key: Mapped[str] = mapped_column(String(32))  # the agent's job_id(url)
    title: Mapped[str] = mapped_column(String(300), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    location: Mapped[str] = mapped_column(String(200), default="")
    url: Mapped[str] = mapped_column(Text)
    board: Mapped[str] = mapped_column(String(40), default="Other")
    score: Mapped[int] = mapped_column(Integer, default=0)
    verdict: Mapped[str] = mapped_column(String(20), default="weak")
    reasoning: Mapped[str] = mapped_column(Text, default="")
    matched_skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    missing_skills: Mapped[list[str]] = mapped_column(JSON, default=list)

    run: Mapped[Run] = relationship(back_populates="jobs")


class UnscoredJob(Base):
    """A posting Gemini never managed to score, kept so the UI can show it was missed.
    A table rather than a column on runs: create_all adds it to existing databases."""

    __tablename__ = "unscored_jobs"
    __table_args__ = (UniqueConstraint("run_id", "job_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    job_key: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(300), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    url: Mapped[str] = mapped_column(Text)
    board: Mapped[str] = mapped_column(String(40), default="Other")

    run: Mapped[Run] = relationship(back_populates="unscored_jobs")


class Application(Base):
    """What the Playwright tool did for one approved job."""

    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    job_key: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(300), default="")
    company: Mapped[str] = mapped_column(String(200), default="")
    board: Mapped[str] = mapped_column(String(40), default="Other")
    url: Mapped[str] = mapped_column(Text)
    score: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(32))
    screenshot_path: Mapped[str | None] = mapped_column(String(500), default=None)
    unfilled_required: Mapped[list[str]] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    run: Mapped[Run] = relationship(back_populates="applications")
