"""F2 JD 匹配服务：简历 × JD → 参考评分 + 差距分析。报告持久化，同输入不重复烧 token。"""
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.llm import mock as mock_lib
from app.llm.client import LLMClient, input_hash
from app.llm.prompts import JD_MATCH_VERSION, SYSTEM_MATCH, USER_MATCH_TMPL
from app.llm.schemas import MatchResult
from app.models import JobPost, MatchReport, Resume


def _resume_to_prompt(resume: Resume) -> dict[str, str]:
    """把持久化的 parsed_json 转为匹配 Prompt 需要的摘要。"""
    p = resume.parsed_json or {}
    experiences: list[str] = []
    for key in ("work_experience", "projects", "education"):
        for exp in p.get(key, []):
            bullets = "\n".join(f"- {b}" for b in exp.get("bullets", []))
            experiences.append(f"{exp.get('org','')} | {exp.get('title','')} | {exp.get('period','')}\n{bullets}")
    return {
        "resume_summary": p.get("summary", ""),
        "resume_skills": ", ".join(p.get("skills", [])),
        "resume_experience": "\n\n".join(experiences)[:6000],
    }


class JdMatcher:
    def __init__(self, client: LLMClient, db: Session):
        self.client = client
        self.db = db

    async def match(self, user_id: str, resume_id: int, job_post_id: int) -> tuple[MatchReport, object]:
        resume = self.db.get(Resume, resume_id)
        job = self.db.get(JobPost, job_post_id)
        if not resume or not job:
            raise NotFoundError("简历或 JD 不存在")

        # 已有报告直接返回（省 token），仍返回 stat 占位
        existing = (
            self.db.query(MatchReport)
            .filter_by(resume_id=resume_id, job_post_id=job_post_id)
            .order_by(MatchReport.id.desc())
            .first()
        )
        if existing:
            return existing, type("Stat", (), {"cache_hit": True, "success": True, "model": existing.model, "prompt_version": existing.prompt_version, "input_tokens": 0, "output_tokens": 0, "latency_ms": 0, "retries": 0, "error": ""})()

        ctx = _resume_to_prompt(resume)
        real_call = self.client.build_real_call(
            system=SYSTEM_MATCH,
            user=USER_MATCH_TMPL.format(
                position_title=job.title, jd_text=job.raw_text, **ctx
            ),
            schema=MatchResult,
        )
        result: MatchResult
        result, stat = await self.client.run(
            feature="match",
            prompt_version=JD_MATCH_VERSION,
            schema=MatchResult,
            user_id=user_id,
            real_call=real_call,
            mock_call=lambda: mock_lib.mock_match(
                mock_lib.ParsedResume(**resume.parsed_json), job.raw_text
            ).model_dump(),
            cache_key=input_hash(str(resume_id), str(job_post_id), resume.updated_at.isoformat()),
        )
        report = MatchReport(
            user_id=user_id,
            resume_id=resume_id,
            job_post_id=job_post_id,
            score=result.score,
            confidence=result.confidence,
            hard_matches=result.hard_matches,
            hard_misses=result.hard_misses,
            strengths=result.strengths,
            gaps=result.gaps,
            advice=result.advice,
            disclaimer=result.disclaimer,
            model=stat.model,
            prompt_version=JD_MATCH_VERSION,
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report, stat
