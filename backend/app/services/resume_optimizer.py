"""F3 简历优化服务：三道护栏落地处。每条建议落 optimizations 表（原文→改后→理由→采纳状态）。"""
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.llm import mock as mock_lib
from app.llm.client import LLMClient, input_hash
from app.llm.prompts import RESUME_OPTIMIZE_VERSION, SYSTEM_OPTIMIZE, USER_OPTIMIZE_TMPL
from app.llm.schemas import OptimizationResult
from app.models import JobPost, Optimization, Resume
from app.services.jd_matcher import _resume_to_prompt


class ResumeOptimizer:
    def __init__(self, client: LLMClient, db: Session):
        self.client = client
        self.db = db

    async def optimize(
        self, user_id: str, resume_id: int, job_post_id: int
    ) -> tuple[list[Optimization], object]:
        resume = self.db.get(Resume, resume_id)
        job = self.db.get(JobPost, job_post_id)
        if not resume or not job:
            raise NotFoundError("简历或 JD 不存在")

        ctx = _resume_to_prompt(resume)
        real_call = self.client.build_real_call(
            system=SYSTEM_OPTIMIZE,
            user=USER_OPTIMIZE_TMPL.format(
                position_title=job.title, jd_text=job.raw_text, **ctx
            ),
            schema=OptimizationResult,
            temperature=0.5,
        )
        result: OptimizationResult
        result, stat = await self.client.run(
            feature="optimize",
            prompt_version=RESUME_OPTIMIZE_VERSION,
            schema=OptimizationResult,
            user_id=user_id,
            real_call=real_call,
            mock_call=lambda: mock_lib.mock_optimize(
                mock_lib.ParsedResume(**resume.parsed_json), job.raw_text
            ).model_dump(),
            cache_key=input_hash(str(resume_id), str(job_post_id), "opt", resume.updated_at.isoformat()),
        )
        records: list[Optimization] = []
        for item in result.items:
            rec = Optimization(
                user_id=user_id,
                resume_id=resume_id,
                job_post_id=job_post_id,
                item_type=item.item_type,
                item_ref=item.item_ref,
                original_text=item.original_text,
                optimized_text=item.optimized_text,
                reason=item.reason,
                need_user_input=item.need_user_input,
                placeholders=item.placeholders,
            )
            self.db.add(rec)
            records.append(rec)
        self.db.commit()
        for r in records:
            self.db.refresh(r)
        return records, stat

    @staticmethod
    def accept(db: Session, user_id: str, optimization_id: int, accepted: bool) -> Optimization:
        rec = (
            db.query(Optimization)
            .filter_by(id=optimization_id, user_id=user_id)
            .first()
        )
        if not rec:
            raise NotFoundError("优化建议不存在")
        rec.accepted = accepted
        db.commit()
        db.refresh(rec)
        return rec
