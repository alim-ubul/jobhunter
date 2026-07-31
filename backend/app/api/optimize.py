"""F3 优化端点：生成优化建议（三道护栏）+ 用户采纳/拒绝反馈。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id, quota_guard
from app.db import get_db
from app.llm.client import LLMClient
from app.services.resume_optimizer import ResumeOptimizer

router = APIRouter(prefix="/api", tags=["optimize"])

_client: LLMClient | None = None


def _get_client() -> LLMClient:
    global _client
    if _client is None:
        from app.core.config import get_settings

        _client = LLMClient(get_settings())
    return _client


class OptimizeBody(BaseModel):
    job_post_id: int


class AcceptBody(BaseModel):
    accepted: bool


def _opt_out(o) -> dict:
    return {
        "id": o.id,
        "item_type": o.item_type,
        "item_ref": o.item_ref,
        "original_text": o.original_text,
        "optimized_text": o.optimized_text,
        "reason": o.reason,
        "need_user_input": o.need_user_input,
        "placeholders": o.placeholders,
        "accepted": o.accepted,
    }


@router.post("/resumes/{resume_id}/optimize", dependencies=[Depends(quota_guard("optimize"))])
async def create_optimize(
    resume_id: int, body: OptimizeBody,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    records, stat = await ResumeOptimizer(_get_client(), db).optimize(user_id, resume_id, body.job_post_id)
    return {
        "items": [_opt_out(o) for o in records],
        "count": len(records),
        "cost": {"model": stat.model, "cache_hit": getattr(stat, "cache_hit", False)},
    }


@router.patch("/optimizations/{optimization_id}")
def accept_optimization(
    optimization_id: int, body: AcceptBody,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    rec = ResumeOptimizer.accept(db, user_id, optimization_id, body.accepted)
    return {"item": _opt_out(rec)}
