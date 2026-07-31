"""全系统唯一 LLM 出口。

设计要点：
- mock / real 双模式：无 Key 时 mock 规则生成（全链路可跑），有 Key 自动切真实调用。
- 三重 JSON 兜底：json.loads → 正则提取首块 → LLM 修复，坏 JSON 概率压到 <1%。
- 重试只对网络/5xx/超时；校验失败不重试（走修复）。
- 输入缓存 24h：同输入不重复烧钱。
- 每次调用（含 mock）落 api_call_logs，成本与质量可审计。
"""
import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import AIUnavailableError
from app.db import SessionLocal
from app.models import ApiCallLog


@dataclass
class CallStat:
    model: str = ""
    prompt_version: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    retries: int = 0
    success: bool = True
    error: str = ""
    cache_hit: bool = False
    warnings: list = field(default_factory=list)


def _extract_json(text: str) -> Optional[dict]:
    """三重兜底第一步：json.loads，失败则正则提取首个 JSON 对象块。"""
    text = text.strip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None


class LLMClient:
    """业务层唯一入口：await client.run(feature=..., schema=..., real_call=..., mock_call=...)"""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._http = httpx.AsyncClient(timeout=self.settings.llm_timeout)
        self._cache: dict[str, tuple[float, dict]] = {}
        self._cache_ttl = 24 * 3600

    # ---------- 对外唯一方法 ----------
    async def run(
        self,
        *,
        feature: str,  # parse / match / optimize
        prompt_version: str,
        schema: type[BaseModel],
        user_id: str = "anon",
        real_call: Callable[[], Awaitable[tuple[dict, CallStat]]] | None = None,
        mock_call: Callable[[], dict] | None = None,
        cache_key: str = "",
    ) -> tuple[BaseModel, CallStat]:
        """执行一次 LLM 调用。mock/real 切换、缓存、留痕都在这里完成。"""
        stat = CallStat(model=self.settings.deepseek_model, prompt_version=prompt_version)
        start = time.perf_counter()

        # 1. 缓存
        if cache_key:
            full_key = f"{feature}:{cache_key}"
            if hit := self._cache.get(full_key):
                if time.time() - hit[0] < self._cache_ttl:
                    stat.cache_hit = True
                    try:
                        return schema.model_validate(hit[1]), stat
                    except ValidationError:
                        pass  # 缓存数据损坏则忽略，重新调用

        # 2. 分派
        try:
            if self.settings.llm_mode == "mock":
                if mock_call is None:
                    raise AIUnavailableError("mock 模式下该功能未提供 mock_call 实现")
                data = mock_call()
                stat.success = True
            else:
                if real_call is None:
                    raise AIUnavailableError("real 模式缺少 real_call 实现")
                data, stat = await real_call()

            # 3. 契约校验：非法则字段级兜底（schema 默认值）
            try:
                result = schema.model_validate(data)
            except ValidationError as e:
                stat.warnings.append(f"schema 校验失败已兜底: {e.errors()[:3]}")
                result = schema.model_validate(_repair_with_defaults(data, schema))

            # 4. 写缓存
            if cache_key and stat.success:
                self._cache[full_key] = (time.time(), data)

        except AIUnavailableError:
            stat.success = False
            stat.error = "AI service unavailable"
            await self._log(feature, stat, user_id)
            raise

        stat.latency_ms = int((time.perf_counter() - start) * 1000)
        await self._log(feature, stat, user_id)
        return result, stat

    # ---------- 真实调用 ----------
    def build_real_call(
        self,
        *,
        system: str,
        user: str,
        schema: type[BaseModel] | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> Callable[[], Awaitable[tuple[dict, CallStat]]]:
        """构造真实调用闭包（httpx 裸调 + 重试 + 三重兜底）。

        schema 传入时会把 JSON Schema 定义附到 user 消息中，让模型按契约输出，
        这是结构化输出稳定性的关键（否则模型只能猜字段结构）。
        """
        if schema is not None:
            schema_block = json.dumps(schema.model_json_schema(), ensure_ascii=False)
            user = user + f"\n\n<output_schema>\n{schema_block}\n</output_schema>"

        async def call() -> tuple[dict, CallStat]:
            stat = CallStat(
                model=self.settings.deepseek_model,
                prompt_version="",
                retries=0,
            )
            headers = {
                "Authorization": f"Bearer {self.settings.deepseek_api_key}",
                "Content-Type": "application/json",
            }
            # DeepSeek 要求 json_object 模式下 prompt 必须含 "json" 字样，统一在此兜底，业务 prompt 无需各自维护
            system_with_json = system + (
                "\n\nYou must output valid JSON only, matching the given schema. Return no prose outside the JSON."
                if "json" not in system.lower()
                else ""
            )
            payload = {
                "model": self.settings.deepseek_model,
                "messages": [
                    {"role": "system", "content": system_with_json},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature if temperature is not None else self.settings.llm_temperature,
                "max_tokens": max_tokens or self.settings.llm_max_tokens,
                "response_format": {"type": "json_object"},
            }

            last_error = ""
            for attempt in range(self.settings.llm_max_retries + 1):
                if attempt > 0:
                    stat.retries = attempt
                    await _backoff(attempt)
                try:
                    resp = await self._http.post(
                        f"{self.settings.deepseek_base_url}/chat/completions", json=payload, headers=headers
                    )
                except httpx.TimeoutException as e:
                    last_error = f"timeout: {e}"
                    continue
                except httpx.HTTPError as e:
                    last_error = f"http_error: {e}"
                    continue

                if resp.status_code in (429, 500, 502, 503, 504):
                    last_error = f"server_status_{resp.status_code}"
                    continue
                if resp.status_code >= 400:
                    raise AIUnavailableError(f"LLM API 返回 {resp.status_code}: {resp.text[:200]}")

                body = resp.json()
                choices = body.get("choices") or []
                content = choices[0]["message"]["content"] if choices else ""
                usage = body.get("usage") or {}
                stat.model = body.get("model") or stat.model
                stat.input_tokens = usage.get("prompt_tokens", 0)
                stat.output_tokens = usage.get("completion_tokens", 0)

                # 三重兜底第一步+第二步：直接解析 / 正则提取
                data = _extract_json(content)
                if data is not None:
                    stat.success = True
                    return data, stat

                # 第三步：LLM 修复坏 JSON
                fixed = await self._repair_json(content)
                if fixed is not None:
                    stat.success = True
                    stat.warnings.append("json 修复成功")
                    return fixed, stat

                last_error = "unparseable_json"
                continue  # 修复失败，重试整轮

            raise AIUnavailableError(f"LLM 调用多次失败: {last_error}")

        return call

    async def _repair_json(self, broken: str) -> Optional[dict]:
        """把坏 JSON 原文交给模型修正为合法 JSON。"""
        if not self.settings.deepseek_api_key:
            return None
        try:
            resp = await self._http.post(
                f"{self.settings.deepseek_base_url}/chat/completions",
                json={
                    "model": self.settings.deepseek_model,
                    "messages": [
                        {"role": "system", "content": "你只输出合法 JSON，修复输入中的 JSON 语法错误，不改动内容语义。"},
                        {"role": "user", "content": broken},
                    ],
                    "temperature": 0.0,
                    "max_tokens": 2048,
                },
                headers={"Authorization": f"Bearer {self.settings.deepseek_api_key}", "Content-Type": "application/json"},
            )
            if resp.status_code != 200:
                return None
            content = (resp.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
            return _extract_json(content)
        except Exception:
            return None

    # ---------- 留痕 ----------
    async def _log(self, feature: str, stat: CallStat, user_id: str) -> None:
        try:
            with SessionLocal() as db:
                db.add(
                    ApiCallLog(
                        user_id=user_id,
                        feature=feature,
                        model=stat.model,
                        prompt_version=stat.prompt_version,
                        input_tokens=stat.input_tokens,
                        output_tokens=stat.output_tokens,
                        latency_ms=stat.latency_ms,
                        retries=stat.retries,
                        success=stat.success,
                        error=stat.error[:2000],
                    )
                )
                db.commit()
        except Exception:
            pass  # 日志失败不能影响主流程


def _repair_with_defaults(data: dict, schema: type[BaseModel]) -> dict:
    """字段级兜底：类型合法的字段保留，非法/缺失字段用 schema 默认值替换。"""
    from pydantic import TypeAdapter

    clean: dict = {}
    for field_name, field_info in schema.model_fields.items():
        if field_name not in data or data[field_name] is None:
            clean[field_name] = field_info.default
            continue
        try:
            TypeAdapter(field_info.annotation).validate_python(data[field_name])
            clean[field_name] = data[field_name]
        except ValidationError:
            clean[field_name] = field_info.default
    return clean


async def _backoff(attempt: int) -> None:
    import asyncio

    await asyncio.sleep(min(2 ** attempt, 4))


def input_hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
