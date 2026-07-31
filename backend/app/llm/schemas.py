"""LLM 输出契约：所有 AI 返回必须校验为这些 Pydantic 模型，禁止裸 json。"""
from typing import Literal

from pydantic import BaseModel, Field


class Experience(BaseModel):
    model_config = {"json_schema_extra": {"examples": [
        {"type": "work", "title": "前端开发工程师", "org": "某某科技", "period": "2022.06 - 至今", "bullets": ["负责核心模块开发"]},
        {"type": "education", "title": "南京审计大学", "org": "信息管理", "period": "2018.09 - 2022.06", "bullets": ["主修数据结构"]},
    ]}}

    type: Literal["education", "work", "project", "skill", "award"] = "work"
    title: str = ""
    org: str = ""
    period: str = ""  # 保真原文时间，禁止推断补全
    bullets: list[str] = []


class ParsedResume(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""
    city: str = ""
    position_intent: str = ""
    years_experience: str = ""  # 原文口径，字符串保真
    education: list[Experience] = []
    work_experience: list[Experience] = []
    projects: list[Experience] = []
    skills: list[str] = []
    certifications: list[str] = []
    summary: str = ""
    language: Literal["zh", "en", "mixed"] = "zh"


class MatchResult(BaseModel):
    score: int = Field(ge=0, le=100)
    confidence: Literal["low", "medium", "high"] = "low"
    hard_matches: list[str] = []
    hard_misses: list[str] = []
    strengths: list[str] = []
    gaps: list[str] = []
    advice: list[str] = []
    disclaimer: str = "本评分为参考性匹配评估，不代表招聘方真实筛选结果"


class OptimizationItem(BaseModel):
    item_type: Literal["summary", "experience", "bullet"] = "bullet"
    item_ref: str = ""  # 被改条目定位（experience id / bullet index / summary）
    original_text: str = ""
    optimized_text: str = ""
    reason: str = ""
    need_user_input: bool = False
    placeholders: list[str] = []


class OptimizationResult(BaseModel):
    items: list[OptimizationItem] = []
    summary: str = ""


class InterviewQuestionItem(BaseModel):
    model_config = {"json_schema_extra": {"examples": [
        {"category": "tech", "question": "你在项目中如何使用 React 的 hooks 进行状态管理？",
         "intent": "考察 React 实战深度", "difficulty": "medium",
         "follow_ups": ["如何避免不必要的重渲染？"], "answer_hint": "结合简历中的组件库建设经历回答"},
    ]}}

    category: Literal["tech", "project", "behavior", "fundamental"] = "tech"
    question: str = ""
    intent: str = ""  # 考察点
    difficulty: Literal["low", "medium", "high"] = "medium"
    follow_ups: list[str] = []  # 追问链
    answer_hint: str = ""  # 回答方向（必须基于简历事实）


class InterviewPrediction(BaseModel):
    items: list[InterviewQuestionItem] = []
    summary: str = ""
