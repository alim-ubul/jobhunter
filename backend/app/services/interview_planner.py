"""F5 面试预测服务：基于简历事实反向生成面试问题（锚点铁律）。"""
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.llm import mock as mock_lib
from app.llm.client import LLMClient, input_hash
from app.llm.prompts import INTERVIEW_VERSION, SYSTEM_INTERVIEW, USER_INTERVIEW_TMPL
from app.llm.schemas import InterviewPrediction
from app.models import InterviewQuestion, JobPost, Resume
from app.services.jd_matcher import _resume_to_prompt


class InterviewPlanner:
    def __init__(self, client: LLMClient, db: Session):
        self.client = client
        self.db = db

    async def plan(self, user_id: str, resume_id: int, job_post_id: int = 0) -> tuple[list[InterviewQuestion], object]:
        resume = self.db.get(Resume, resume_id)
        if not resume:
            raise NotFoundError("简历不存在")

        job = self.db.get(JobPost, job_post_id) if job_post_id else None
        ctx = _resume_to_prompt(resume)
        jd_context = f"{job.title}\n{job.raw_text[:3000]}" if job else "（未指定目标岗位，按通用面试预测）"

        real_call = self.client.build_real_call(
            system=SYSTEM_INTERVIEW,
            user=USER_INTERVIEW_TMPL.format(
                position_intent=ctx["resume_summary"] and (resume.parsed_json or {}).get("position_intent", "")
                or (resume.parsed_json or {}).get("position_intent", ""),
                jd_context=jd_context,
                **ctx,
            ),
            schema=InterviewPrediction,
            temperature=0.6,
        )
        result: InterviewPrediction
        result, stat = await self.client.run(
            feature="interview",
            prompt_version=INTERVIEW_VERSION,
            schema=InterviewPrediction,
            user_id=user_id,
            real_call=real_call,
            mock_call=lambda: mock_lib.mock_interview(
                mock_lib.ParsedResume(**resume.parsed_json), job.raw_text if job else ""
            ),
            cache_key=input_hash(str(resume_id), str(job_post_id), "iv", resume.updated_at.isoformat()),
        )

        records: list[InterviewQuestion] = []
        for item in result.items:
            rec = InterviewQuestion(
                user_id=user_id,
                resume_id=resume_id,
                job_post_id=job_post_id,
                category=item.category,
                question=item.question,
                intent=item.intent,
                difficulty=item.difficulty,
                follow_ups=item.follow_ups,
                answer_hint=item.answer_hint,
                model=stat.model,
                prompt_version=INTERVIEW_VERSION,
            )
            self.db.add(rec)
            records.append(rec)
        self.db.commit()
        for r in records:
            self.db.refresh(r)
        return records, stat

    @staticmethod
    def history(db: Session, user_id: str, resume_id: int | None = None) -> list[InterviewQuestion]:
        q = db.query(InterviewQuestion).filter_by(user_id=user_id)
        if resume_id:
            q = q.filter_by(resume_id=resume_id)
        return q.order_by(InterviewQuestion.id.desc()).limit(60).all()
