"""F5 面试预测端点。"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_user_id, quota_guard
from app.db import get_db
from app.llm.client import LLMClient
from app.llm.prompts import INTERVIEW_VERSION
from app.services.interview_planner import InterviewPlanner

router = APIRouter(prefix="/api", tags=["interview"])

_client: LLMClient | None = None


def _get_client() -> LLMClient:
    global _client
    if _client is None:
        from app.core.config import get_settings

        _client = LLMClient(get_settings())
    return _client


class InterviewRequest(BaseModel):
    job_post_id: int = Field(default=0, description="可选：目标岗位 JD；0 = 通用预测")


def _q_out(q) -> dict:
    return {
        "id": q.id,
        "category": q.category,
        "question": q.question,
        "intent": q.intent,
        "difficulty": q.difficulty,
        "follow_ups": q.follow_ups,
        "answer_hint": q.answer_hint,
        "prompt_version": q.prompt_version,
        "created_at": q.created_at.isoformat(),
    }


@router.post("/resumes/{resume_id}/interview-questions", dependencies=[Depends(quota_guard("interview"))])
async def generate_interview(
    resume_id: int,
    body: InterviewRequest,
    user_id: str = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    records, stat = await InterviewPlanner(_get_client(), db).plan(user_id, resume_id, body.job_post_id)
    return {
        "count": len(records),
        "items": [_q_out(r) for r in records],
        "cost": {"model": stat.model, "prompt_version": INTERVIEW_VERSION},
    }


@router.get("/interview-questions")
def list_interview(
    resume_id: int | None = None,
    user_id: str = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    records = InterviewPlanner.history(db, user_id, resume_id)
    # 按生成批次分组（同 created_at 分钟级聚合近似一批），保持时间倒序
    batches: list[dict] = []
    for r in records:
        key = r.created_at.strftime("%Y-%m-%d %H:%M")
        if batches and batches[-1]["batch"] == key:
            batches[-1]["items"].append(_q_out(r))
        else:
            batches.append({"batch": key, "resume_id": r.resume_id, "items": [_q_out(r)]})
    return {"batches": batches}
