"""F7 求职追踪端点：CRUD + 状态流转 + 看板漏斗。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.db import get_db
from app.models import Application
from app.services.tracker import STATUS_LABELS, Tracker

router = APIRouter(prefix="/api/applications", tags=["applications"])


class AppCreate(BaseModel):
    company: str
    position: str
    resume_id: int | None = None
    job_post_id: int | None = None
    notes: str = ""


class AppUpdate(BaseModel):
    status: str
    next_action: str = ""


def _app_out(a: Application) -> dict:
    return {
        "id": a.id,
        "company": a.company,
        "position": a.position,
        "status": a.status,
        "status_label": STATUS_LABELS.get(a.status, a.status),
        "resume_id": a.resume_id,
        "job_post_id": a.job_post_id,
        "next_action": a.next_action,
        "notes": a.notes,
        "created_at": a.created_at.isoformat(),
        "updated_at": a.updated_at.isoformat(),
    }


@router.post("", status_code=201)
def create_app(body: AppCreate, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    app = Tracker(db).create(user_id, company=body.company, position=body.position,
                             resume_id=body.resume_id, job_post_id=body.job_post_id, notes=body.notes)
    return {"application": _app_out(app)}


@router.get("")
def list_apps(status: str | None = None, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    rows = Tracker(db).list_applications(user_id, status)
    funnel = Tracker.funnel(rows)
    return {"applications": [_app_out(a) for a in rows], "funnel": funnel}


@router.patch("/{app_id}")
def update_app(app_id: int, body: AppUpdate, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    app = Tracker(db).update_status(user_id, app_id, body.status, body.next_action)
    return {"application": _app_out(app)}


@router.delete("/{app_id}", status_code=204)
def delete_app(app_id: int, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    Tracker(db).delete(user_id, app_id)
