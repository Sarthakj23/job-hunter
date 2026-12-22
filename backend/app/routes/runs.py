import logging
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import queue
from app.config import get_settings
from app.db import get_db
from app.models import Run
from app.schemas import ApproveIn, RunOut, run_out

router = APIRouter(prefix="/runs", tags=["runs"])
log = logging.getLogger(__name__)


def _get_run(db: Session, run_id: str) -> Run:
    run = db.get(Run, run_id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found")
    return run


@router.post("", response_model=RunOut, status_code=status.HTTP_201_CREATED)
async def create_run(
    resume: UploadFile = File(..., description="Resume as a PDF"),
    role: str = Form("", max_length=200),
    location: str = Form("", max_length=200),
    score_threshold: int = Form(70, ge=0, le=100),
    db: Session = Depends(get_db),
) -> RunOut:
    settings = get_settings()
    name = resume.filename or "resume.pdf"
    if not name.lower().endswith(".pdf") and resume.content_type != "application/pdf":
        raise HTTPException(422, "The resume has to be a PDF.")

    limit = settings.max_upload_mb * 1024 * 1024
    data = await resume.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Resume is over {settings.max_upload_mb} MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(422, "That file is not a valid PDF.")

    run_id = uuid.uuid4().hex[:12]
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    path = settings.upload_dir / f"{run_id}.pdf"
    path.write_bytes(data)

    run = Run(
        id=run_id,
        role=role.strip(),
        location=location.strip(),
        score_threshold=score_threshold,
        resume_name=name[:255],
        resume_path=str(path.resolve()),
    )
    db.add(run)
    db.commit()

    try:
        queue.enqueue_start(run.id)
    except Exception as exc:  # noqa: BLE001  (broker down)
        log.exception("Could not enqueue run %s", run.id)
        run.status, run.error = "failed", "The job queue is unavailable. Try again in a minute."
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, run.error) from exc

    db.refresh(run)
    return run_out(run)


@router.get("", response_model=list[RunOut])
def list_runs(limit: int = 20, db: Session = Depends(get_db)) -> list[RunOut]:
    runs = db.scalars(select(Run).order_by(Run.created_at.desc()).limit(min(limit, 100))).all()
    return [run_out(r) for r in runs]


@router.get("/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunOut:
    return run_out(_get_run(db, run_id))


@router.post("/{run_id}/approve", response_model=RunOut)
def approve_run(run_id: str, body: ApproveIn, db: Session = Depends(get_db)) -> RunOut:
    """The human-in-the-loop step. Only a run paused at approval can move on."""
    run = _get_run(db, run_id)
    if run.status != "awaiting_approval":
        raise HTTPException(status.HTTP_409_CONFLICT, "This run is not waiting for approval.")

    known = {j.job_key for j in run.jobs}
    unknown = [i for i in body.approved_job_ids if i not in known]
    if unknown:
        raise HTTPException(422, f"Unknown job ids: {', '.join(unknown)}")

    run.approved_job_ids = list(dict.fromkeys(body.approved_job_ids))
    run.mode = body.mode
    run.status = "applying" if run.approved_job_ids else "declined"
    db.commit()

    try:
        queue.enqueue_resume(run.id)  # also sent when declined, so the graph thread finishes
    except Exception as exc:  # noqa: BLE001
        log.exception("Could not enqueue resume for %s", run.id)
        run.status = "awaiting_approval"
        db.commit()
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The job queue is unavailable.") from exc

    db.refresh(run)
    return run_out(run)
