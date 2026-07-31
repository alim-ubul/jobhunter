"""F1 简历解析服务：raw_text → 结构化 ParsedResume（用户可在前端修正，修正结果覆盖 parsed_json）。"""
from typing import Callable, Coroutine

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.llm import mock as mock_lib
from app.llm.client import LLMClient, input_hash
from app.llm.prompts import RESUME_PARSE_VERSION, SYSTEM_PARSE, USER_PARSE_TMPL
from app.llm.schemas import ParsedResume


class ResumeParser:
    def __init__(self, client: LLMClient, db: Session):
        self.client = client
        self.db = db

    async def parse(self, user_id: str, raw_text: str) -> tuple[ParsedResume, object]:
        """返回 (结构化结果, CallStat)。"""
        real_call: Callable[[], Coroutine] = self.client.build_real_call(
            system=SYSTEM_PARSE,
            user=USER_PARSE_TMPL.format(resume_text=raw_text[:12000]),
            schema=ParsedResume,
        )
        result, stat = await self.client.run(
            feature="parse",
            prompt_version=RESUME_PARSE_VERSION,
            schema=ParsedResume,
            user_id=user_id,
            real_call=real_call,
            mock_call=lambda: mock_lib.mock_parse(raw_text).model_dump(),
            cache_key=input_hash(raw_text),
        )
        return result, stat
