"""F2 匹配端点：生成/查询匹配报告。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id, quota_guard
from app.db import get_db
from app.llm.client import LLMClient
from app.services.jd_matcher import JdMatcher

router = APIRouter(prefix="/api", tags=["match"])

_client: LLMClient | None = None


def _get_client() -> LLMClient:
    global _client
    if _client is None:
        from app.core.config import get_settings

        _client = LLMClient(get_settings())
    return _client


class MatchBody(BaseModel):
    resume_id: int
    job_post_id: int


def _report_out(r) -> dict:
    return {
        "id": r.id,
        "resume_id": r.resume_id,
        "job_post_id": r.job_post_id,
        "score": r.score,
        "confidence": r.confidence,
        "hard_matches": r.hard_matches,
        "hard_misses": r.hard_misses,
        "strengths": r.strengths,
        "gaps": r.gaps,
        "advice": r.advice,
        "disclaimer": r.disclaimer,
        "model": r.model,
        "prompt_version": r.prompt_version,
        "created_at": r.created_at.isoformat(),
    }


@router.post("/match", dependencies=[Depends(quota_guard("match"))])
async def create_match(body: MatchBody, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    report, stat = await JdMatcher(_get_client(), db).match(user_id, body.resume_id, body.job_post_id)
    return {"report": _report_out(report), "cost": {"model": stat.model, "cache_hit": getattr(stat, "cache_hit", False)}}


@router.get("/match/{resume_id}/{job_post_id}")
def get_match(resume_id: int, job_post_id: int, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    from app.models import MatchReport

    r = (
        db.query(MatchReport)
        .filter_by(user_id=user_id, resume_id=resume_id, job_post_id=job_post_id)
        .order_by(MatchReport.id.desc())
        .first()
    )
    if not r:
        from app.core.errors import NotFoundError

        raise NotFoundError("暂无匹配报告，请先生成")
    return {"report": _report_out(r)}
