# JobHunter Agent — 交付概览

> **交付日期**：2026-07-31
> **交付内容**：可运行的 MVP 全栈工程（mock 模式，无需 API Key）
> **验证结果**：后端 12 项测试全绿 · 前后端全链路联通 · 前端构建通过（gzip 214KB）

## 本次交付清单

| 交付物 | 路径 | 说明 |
|--------|------|------|
| 可行性评估报告 | `可行性评估报告_资深开发者评审.md` | 功能评分、风险清单、里程碑修正 |
| 技术实施方案 | `技术实施方案_v1.0.md` | 架构、数据模型、API、Prompt、6 周计划 |
| 后端工程 | `jobhunter-agent/backend/` | FastAPI + SQLAlchemy + SQLite + LLM 双模式客户端 |
| 前端工程 | `jobhunter-agent/frontend/` | React 18 + Vite + TS + Tailwind + Zustand + ECharts |
| 测试套件 | `jobhunter-agent/backend/tests/` | 12 项测试：LLM 兜底 + 黄金集回归 + 端到端 API |

## 关键设计落地情况

1. **LLM 唯一出口**：`app/llm/client.py` — mock/real 双模式、三重 JSON 兜底、重试、缓存、`api_call_logs` 留痕
2. **三道真实性护栏**：mock 优化链路已演示动词升级 + 量化占位符 + 理由追溯，`optimizations` 表全字段落库
3. **黄金集回归**：`tests/fixtures/golden/case_001` 起跑，改 Prompt 必跑回归
4. **状态机**：投递流转有合法性校验（跳步返回 422）
5. **免费额度**：`usage` 表按日计数，超限返回 429（测试环境放开为 100）

## 修复的工程问题（过程沉淀）

- Python 类体内 `def list` 遮蔽内置 `list` 导致注解崩溃 → 改名 `list_applications`
- 简历解析正则分隔符单字符误吞组织名 → 分隔符支持"空白+符号"
- Prompt 模板占位符键名不一致 → 统一 `resume_experience`
- Pydantic 字段兜底改用 `TypeAdapter` 做类型级校验
- ECharts 全量引入 → 按需引入，bundle 1.28MB → 635KB

## 如何运行

```bash
# 后端（已运行在 127.0.0.1:8000）
cd jobhunter-agent/backend && uvicorn app.main:app --reload

# 前端（已运行在 localhost:5173）
cd jobhunter-agent/frontend && npm run dev
```

接真实 Key：`backend/.env` 改 `LLM_MODE=real` + 填 `DEEPSEEK_API_KEY`。

## 后续（Phase 2 候选）

- 接真实 DeepSeek 验证解析质量（需用户提供 Key）
- 黄金数据集扩充至 20+ 份
- F5 面试预测、F6 多版本简历管理
- GitHub 开源发布 + README CTA
