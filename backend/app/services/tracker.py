"""F7 求职追踪服务：状态机 + CRUD + 看板漏斗统计。"""
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailedError
from app.models import Application

# 状态机（有序）
STATUS_FLOW = ["applied", "written_test", "interview1", "interview2", "hr_round", "offer"]
TERMINAL_STATUS = ["rejected", "offer"]
ALL_STATUS = STATUS_FLOW + TERMINAL_STATUS

STATUS_LABELS = {
    "applied": "已投递",
    "written_test": "笔试",
    "interview1": "一面",
    "interview2": "二面",
    "hr_round": "HR 面",
    "offer": "Offer",
    "rejected": "已拒绝",
}

VALID_TRANSITIONS = {
    "applied": ["written_test", "rejected"],
    "written_test": ["interview1", "rejected"],
    "interview1": ["interview2", "hr_round", "rejected"],
    "interview2": ["hr_round", "rejected"],
    "hr_round": ["offer", "rejected"],
}


class Tracker:
    def __init__(self, db: Session):
        self.db = db

    def create(self, user_id: str, *, company: str, position: str, resume_id: int | None = None,
               job_post_id: int | None = None, notes: str = "") -> Application:
        if not company or not position:
            raise ValidationFailedError("公司和岗位不能为空")
        app = Application(user_id=user_id, company=company, position=position,
                          resume_id=resume_id, job_post_id=job_post_id, notes=notes)
        self.db.add(app)
        self.db.commit()
        self.db.refresh(app)
        return app

    def list_applications(self, user_id: str, status: str | None = None) -> list[Application]:
        q = self.db.query(Application).filter_by(user_id=user_id)
        if status:
            q = q.filter_by(status=status)
        return q.order_by(Application.updated_at.desc()).all()

    def update_status(self, user_id: str, app_id: int, status: str, next_action: str = "") -> Application:
        if status not in ALL_STATUS:
            raise ValidationFailedError(f"非法状态: {status}")
        rec = self.db.get(Application, app_id)
        if not rec or rec.user_id != user_id:
            raise NotFoundError("投递记录不存在")
        if rec.status in TERMINAL_STATUS:
            raise ValidationFailedError("已结束的流程不可再变更状态")
        if status != rec.status and status not in VALID_TRANSITIONS.get(rec.status, []):
            raise ValidationFailedError(
                f"不允许从「{STATUS_LABELS.get(rec.status, rec.status)}」跳到「{STATUS_LABELS.get(status, status)}」"
            )
        rec.status = status
        if next_action:
            rec.next_action = next_action
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def delete(self, user_id: str, app_id: int) -> None:
        rec = self.db.get(Application, app_id)
        if not rec or rec.user_id != user_id:
            raise NotFoundError("投递记录不存在")
        self.db.delete(rec)
        self.db.commit()

    @staticmethod
    def funnel(records: list[Application]) -> dict[str, int]:
        """看板漏斗：各状态计数。"""
        counts = {s: 0 for s in ALL_STATUS}
        for r in records:
            counts[r.status] = counts.get(r.status, 0) + 1
        return counts
