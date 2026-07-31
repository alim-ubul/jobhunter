"""路由依赖：用户标识（X-User-Id）+ 免费额度检查。"""
from datetime import date

from fastapi import Header, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import QuotaExceededError
from app.db import get_db
from app.models import Usage


def get_user_id(x_user_id: str = Header(default="local-dev")) -> str:
    """MVP：前端生成 UUID 存 localStorage 并随请求头发送；后续替换为真实认证。"""
    return x_user_id.strip() or "local-dev"


def quota_guard(feature: str):
    """额度守卫依赖工厂：今日超限抛 429，通过则计数 +1。"""

    def _guard(user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
        settings = get_settings()
        limit = settings.quota_for(feature)
        today = date.today().isoformat()
        row = db.query(Usage).filter_by(user_id=user_id, date=today, feature=feature).first()
        used = row.count if row else 0
        if limit > 0 and used >= limit:
            raise QuotaExceededError(
                f"今日 {feature} 次数已达上限（{limit} 次），请明日再试或升级套餐"
            )
        if row:
            row.count += 1
        else:
            db.add(Usage(user_id=user_id, date=today, feature=feature, count=1))
        db.commit()

    return _guard
