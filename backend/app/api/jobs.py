"""JD 端点：手动粘贴录入（MVP 不做爬虫）。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.core.errors import ValidationFailedError
from app.db import get_db
from app.models import JobPost

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobCreate(BaseModel):
    title: str
    company: str = ""
    raw_text: str


def _job_out(j: JobPost) -> dict:
    return {
        "id": j.id,
        "title": j.title,
        "company": j.company,
        "raw_text": j.raw_text,
        "created_at": j.created_at.isoformat(),
    }


@router.post("", status_code=201)
def create_job(body: JobCreate, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    if not body.title or len(body.raw_text) < 20:
        raise ValidationFailedError("岗位标题必填，JD 文本至少 20 字")
    job = JobPost(user_id=user_id, title=body.title, company=body.company, raw_text=body.raw_text)
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"job": _job_out(job)}


@router.get("")
def list_jobs(user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    rows = db.query(JobPost).filter_by(user_id=user_id).order_by(JobPost.created_at.desc()).all()
    return {"jobs": [_job_out(j) for j in rows]}
