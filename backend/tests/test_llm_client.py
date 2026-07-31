"""LLM 客户端核心兜底逻辑测试（纯函数，不依赖网络）。"""
from pydantic import BaseModel, Field

from app.llm.client import _extract_json, _repair_with_defaults


class Dummy(BaseModel):
    name: str = ""
    score: int = 0
    tags: list[str] = []


def test_extract_plain_json():
    assert _extract_json('{"name": "张三"}') == {"name": "张三"}


def test_extract_json_inside_markdown():
    text = '```json\n{"name": "张三", "score": 88}\n```'
    assert _extract_json(text) == {"name": "张三", "score": 88}


def test_extract_json_from_prose():
    text = '分析结果如下：{"score": 72, "advice": ["补充量化指标"]} 希望对你有帮助。'
    data = _extract_json(text)
    assert data is not None and data["score"] == 72


def test_extract_garbage_returns_none():
    assert _extract_json("这不是 JSON，连花括号都没有") is None
    assert _extract_json('{"broken": [1,2}') is None


def test_repair_with_defaults_keeps_valid_fields():
    data = _repair_with_defaults({"name": "张三", "score": "not-an-int"}, Dummy)
    assert data["name"] == "张三"
    assert data["score"] == 0  # 非法类型 → 默认值
    assert data["tags"] == []  # 缺失 → 默认值
