"""真实 DeepSeek 验证脚本：黄金集解析 + JD 匹配的质量与成本评估。

用法（backend 目录下）：
    PYTHONIOENCODING=utf-8 python scripts/verify_real.py

输出：解析结果与黄金集标注的对比、匹配结果、每次调用 token/延迟。
"""
import asyncio
import json
import os
import sys
from pathlib import Path

os.environ["LLM_MODE"] = "real"  # 必须在 import app 之前设置
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.llm import mock as mock_lib
from app.llm.client import LLMClient, input_hash
from app.llm.prompts import (
    INTERVIEW_VERSION,
    JD_MATCH_VERSION,
    RESUME_PARSE_VERSION,
    SYSTEM_INTERVIEW,
    SYSTEM_MATCH,
    SYSTEM_PARSE,
    USER_INTERVIEW_TMPL,
    USER_MATCH_TMPL,
    USER_PARSE_TMPL,
)
from app.llm.schemas import InterviewPrediction, MatchResult, ParsedResume

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
GOLDEN = FIXTURES / "golden"


def _check_parse(parsed: ParsedResume, expected: dict) -> list[str]:
    """与黄金集标注对比，返回差异清单（空 = 全命中）。"""
    issues: list[str] = []
    for key in ("name", "phone", "email", "city", "position_intent"):
        if expected.get(key) and getattr(parsed, key) != expected[key]:
            issues.append(f"  ✕ {key}: 期望「{expected[key]}」 实际「{getattr(parsed, key)}」")
    for s in expected.get("skills_include", []):
        if s not in parsed.skills:
            issues.append(f"  ✕ 技能缺失: {s}")
    for exp_key in ("education", "work_experience", "projects"):
        for want in expected.get(exp_key, []):
            ok = any(e.title == want["title"] for e in getattr(parsed, exp_key))
            if not ok:
                issues.append(f"  ✕ {exp_key} 缺少条目: {want['title']}")
    return issues


async def main() -> None:
    client = LLMClient()
    total_cost = 0.0  # 按 DeepSeek 官方价估算：input ¥1/M, output ¥2/M

    # ---------- 1. 黄金集真实解析 ----------
    print("=" * 60)
    print("STEP 1 · 黄金集真实解析（DeepSeek）")
    print("=" * 60)
    case = GOLDEN / "case_001.txt"
    expected = json.loads((case.with_suffix(".expected.json")).read_text(encoding="utf-8"))
    raw_text = case.read_text(encoding="utf-8")

    real_call = client.build_real_call(
        system=SYSTEM_PARSE,
        user=USER_PARSE_TMPL.format(resume_text=raw_text[:12000]),
        schema=ParsedResume,
    )
    parsed, stat = await client.run(
        feature="parse",
        prompt_version=RESUME_PARSE_VERSION,
        schema=ParsedResume,
        user_id="verify-real",
        real_call=real_call,
        mock_call=lambda: mock_lib.mock_parse(raw_text).model_dump(),
        cache_key=input_hash(raw_text),
    )
    cost = stat.input_tokens * 1e-6 + stat.output_tokens * 2e-6
    total_cost += cost
    print(f"模型: {stat.model} | tokens: in={stat.input_tokens} out={stat.output_tokens} "
          f"| 耗时: {stat.latency_ms}ms | 重试: {stat.retries} | 成本: ¥{cost:.4f}")

    print(f"\n姓名: {parsed.name} | 电话: {parsed.phone} | 邮箱: {parsed.email} | 城市: {parsed.city}")
    print(f"意向: {parsed.position_intent} | 年限: {parsed.years_experience}")
    print(f"技能({len(parsed.skills)}): {', '.join(parsed.skills)}")
    print(f"教育({len(parsed.education)}): {[(e.title, e.org, e.period) for e in parsed.education]}")
    print(f"工作({len(parsed.work_experience)}): {[(e.title, e.org, e.period) for e in parsed.work_experience]}")
    print(f"项目({len(parsed.projects)}): {[(e.title, e.org, e.period) for e in parsed.projects]}")
    print(f"总结: {parsed.summary[:100]}...")

    issues = _check_parse(parsed, expected)
    print(f"\n黄金集对比: {'✅ 全部命中' if not issues else f'{len(issues)} 处差异'}")
    for i in issues:
        print(i)

    # ---------- 2. 真实匹配 ----------
    print("\n" + "=" * 60)
    print("STEP 2 · JD 匹配（真实解析结果 × 真实 JD）")
    print("=" * 60)
    jd_text = (FIXTURES / "sample_jd.txt").read_text(encoding="utf-8")
    ctx = {
        "resume_summary": parsed.summary,
        "resume_skills": ", ".join(parsed.skills),
        "resume_experience": "\n\n".join(
            f"{e.org} | {e.title} | {e.period}\n" + "\n".join(f"- {b}" for b in e.bullets)
            for e in parsed.work_experience + parsed.projects + parsed.education
        )[:6000],
    }
    real_match = client.build_real_call(
        system=SYSTEM_MATCH,
        user=USER_MATCH_TMPL.format(
            position_title="高级前端开发工程师", jd_text=jd_text, **ctx
        ),
        schema=MatchResult,
    )
    match_result, mstat = await client.run(
        feature="match",
        prompt_version=JD_MATCH_VERSION,
        schema=MatchResult,
        user_id="verify-real",
        real_call=real_match,
        mock_call=lambda: mock_lib.mock_match(parsed, jd_text).model_dump(),
        cache_key=input_hash("verify", jd_text[:200]),
    )
    mcost = mstat.input_tokens * 1e-6 + mstat.output_tokens * 2e-6
    total_cost += mcost
    print(f"模型: {mstat.model} | tokens: in={mstat.input_tokens} out={mstat.output_tokens} "
          f"| 耗时: {mstat.latency_ms}ms | 成本: ¥{mcost:.4f}")
    print(f"评分: {match_result.score} | 置信度: {match_result.confidence}")
    print(f"硬性命中: {match_result.hard_matches}")
    print(f"硬性待核对: {match_result.hard_misses}")
    print(f"优势: {match_result.strengths}")
    print(f"建议: {match_result.advice[:3]}")
    print(f"声明: {match_result.disclaimer}")

    # ---------- 3. 真实面试预测（F5） ----------
    print("\n" + "=" * 60)
    print("STEP 3 · 面试预测（真实解析结果）")
    print("=" * 60)
    real_interview = client.build_real_call(
        system=SYSTEM_INTERVIEW,
        user=USER_INTERVIEW_TMPL.format(
            position_intent=parsed.position_intent,
            jd_context="（未指定目标岗位，按通用面试预测）",
            resume_summary=parsed.summary,
            resume_skills=", ".join(parsed.skills),
            resume_experience="\n\n".join(
                f"{e.org} | {e.title} | {e.period}\n" + "\n".join(f"- {b}" for b in e.bullets)
                for e in parsed.work_experience + parsed.projects + parsed.education
            )[:6000],
        ),
        schema=InterviewPrediction,
        temperature=0.6,
    )
    iv_result, ivstat = await client.run(
        feature="interview",
        prompt_version=INTERVIEW_VERSION,
        schema=InterviewPrediction,
        user_id="verify-real",
        real_call=real_interview,
        mock_call=lambda: mock_lib.mock_interview(parsed),
        cache_key=input_hash("verify-interview", parsed.name or "anon"),
    )
    ivcost = ivstat.input_tokens * 1e-6 + ivstat.output_tokens * 2e-6
    total_cost += ivcost
    print(f"模型: {ivstat.model} | tokens: in={ivstat.input_tokens} out={ivstat.output_tokens} "
          f"| 耗时: {ivstat.latency_ms}ms | 成本: ¥{ivcost:.4f}")
    print(f"共 {len(iv_result.items)} 题 | 分类: "
          f"{ {c: sum(1 for i in iv_result.items if i.category == c) for c in ('tech','project','behavior','fundamental')} }")
    for i in iv_result.items[:3]:
        print(f"  [{i.category}/{i.difficulty}] {i.question[:50]}")
        print(f"       考察: {i.intent[:42]}")

    print("\n" + "=" * 60)
    print(f"合计成本: ¥{total_cost:.4f}（DeepSeek 估算）")
    print("验证完成 ✅")


if __name__ == "__main__":
    asyncio.run(main())
