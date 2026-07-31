"""用量端点：今日各功能调用次数与 token 概览（免费额度可视化）。"""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_user_id
from app.core.config import get_settings
from app.db import get_db
from app.models import ApiCallLog, Usage

router = APIRouter(prefix="/api/usage", tags=["usage"])


@router.get("")
def get_usage(user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    settings = get_settings()
    today = date.today().isoformat()
    rows = db.query(Usage).filter_by(user_id=user_id, date=today).all()
    used = {r.feature: r.count for r in rows}
    quota = {
        "parse": settings.free_quota_parse,
        "match": settings.free_quota_match,
        "optimize": settings.free_quota_optimize,
        "interview": settings.free_quota_interview,
    }
    today_tokens = (
        db.query(ApiCallLog)
        .filter(ApiCallLog.user_id == user_id, ApiCallLog.created_at >= today)
        .all()
    )
    total_tokens = sum(l.input_tokens + l.output_tokens for l in today_tokens)
    return {
        "date": today,
        "used": used,
        "quota": quota,
        "today_tokens": total_tokens,
    }
