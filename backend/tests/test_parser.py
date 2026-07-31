"""黄金集回归测试：解析质量防退化。新增简历样本 = 往 golden/ 加 {case}.txt + {case}.expected.json。"""
import json
from pathlib import Path

from app.llm.mock import mock_parse

GOLDEN_DIR = Path(__file__).parent / "fixtures" / "golden"


def test_golden_cases_field_accuracy():
    """对黄金集逐份解析，断言关键字段命中。字段级准确率不达标即失败。"""
    assert GOLDEN_DIR.exists(), "黄金集目录缺失"

    cases = sorted(GOLDEN_DIR.glob("case_*.txt"))
    assert cases, "黄金集为空"

    for case in cases:
        expected_file = case.with_suffix(".expected.json")
        assert expected_file.exists(), f"缺少标注文件 {expected_file.name}"
        expected = json.loads(expected_file.read_text(encoding="utf-8"))

        parsed = mock_parse(case.read_text(encoding="utf-8"))

        # 1. 标量字段精确匹配
        for key in ("name", "phone", "email", "city", "position_intent"):
            if expected.get(key):
                assert getattr(parsed, key) == expected[key], f"[{case.name}] {key} 不匹配"

        # 2. 经历条目：存在性 + 关键字段
        for exp_key in ("education", "work_experience", "projects"):
            for want in expected.get(exp_key, []):
                matched = any(
                    e.title == want["title"] and e.org == want["org"] and e.period == want["period"]
                    for e in getattr(parsed, exp_key)
                )
                assert matched, f"[{case.name}] {exp_key} 缺少条目: {want}"

        # 3. 技能/总结：包含性校验（宽容匹配，mock 规则覆盖度）
        for s in expected.get("skills_include", []):
            assert s in parsed.skills, f"[{case.name}] 技能缺失: {s}"
        if expected.get("summary_contains"):
            assert expected["summary_contains"] in parsed.summary, f"[{case.name}] 总结未命中"
