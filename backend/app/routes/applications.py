from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Application
from app.schemas import ApplicationOut, application_out

router = APIRouter(prefix="/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationOut])
def list_applications(limit: int = 200, db: Session = Depends(get_db)) -> list[ApplicationOut]:
    rows = db.scalars(
        select(Application)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .limit(min(limit, 500))
    ).all()
    return [application_out(a) for a in rows]
