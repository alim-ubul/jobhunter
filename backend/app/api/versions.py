"""F6 版本端点：快照/列表/切换/结构化 diff/优化建议一键应用。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.db import get_db
from app.services import version_service as vs

router = APIRouter(prefix="/api/resumes/{resume_id}", tags=["versions"])


class CreateVersionBody(BaseModel):
    label: str = ""
    note: str = ""
    source: str = "manual"  # manual/optimize/reparse


class ApplyOptimizationsBody(BaseModel):
    optimization_ids: list[int]
    label: str = ""
    note: str = ""


def _ver_out(v) -> dict:
    return {
        "id": v.id,
        "version_no": v.version_no,
        "label": v.label,
        "source": v.source,
        "note": v.note,
        "created_at": v.created_at.isoformat(),
    }


@router.post("/versions", status_code=201)
def create_version(
    resume_id: int, body: CreateVersionBody,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    ver = vs.create_snapshot(db, user_id, resume_id, body.label, body.note, body.source)
    return {"version": _ver_out(ver)}


@router.get("/versions")
def list_versions(
    resume_id: int,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    vs._get_resume(db, user_id, resume_id)  # 校验归属
    rows = (
        db.query(vs.ResumeVersion)
        .filter_by(resume_id=resume_id)
        .order_by(vs.ResumeVersion.version_no.desc())
        .all()
    )
    return {"versions": [_ver_out(v) for v in rows]}


@router.post("/versions/{version_id}/apply")
def apply_version(
    resume_id: int, version_id: int,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    r = vs.apply_version(db, user_id, resume_id, version_id)
    from app.api.resumes import _resume_out

    return {"resume": _resume_out(r)}


@router.get("/versions/{version_id}/diff")
def version_diff(
    resume_id: int, version_id: int,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    r = vs._get_resume(db, user_id, resume_id)
    ver = db.get(vs.ResumeVersion, version_id)
    if not ver or ver.resume_id != resume_id:
        raise vs.NotFoundError("版本不存在")
    changes = vs.diff_versions(r.parsed_json or {}, ver.parsed_json or {})
    return {"changes": changes, "count": len(changes)}


@router.post("/apply-optimizations", status_code=201)
def apply_optimizations(
    resume_id: int, body: ApplyOptimizationsBody,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    ver, applied, skipped = vs.apply_optimizations(
        db, user_id, resume_id, body.optimization_ids, body.label, body.note
    )
    return {"version": _ver_out(ver), "applied": applied, "skipped": skipped}
