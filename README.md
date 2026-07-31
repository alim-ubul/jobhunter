<div align="center">

# JobHunter Agent

**AI 求职全流程智能体** · 简历解析 → JD 匹配 → 逐句优化 → 面试预测 → 多版本管理 → 求职追踪

[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/backend-FastAPI-teal)
![React](https://img.shields.io/badge/frontend-React18-61dafb)
![Tests](https://img.shields.io/badge/tests-21%20passed-brightgreen)

> 🎯 **想直接体验？** 访问在线 Demo 站（SaaS 版，开箱即用）→ **https://jobhunter-demo.example.com**
> 开源版面向开发者：本地跑、可改造、可私有化；Demo 站面向求职者：上传即用。

</div>

---

## 为什么做这个

求职是典型的高频、高焦虑、强信息差场景。现有工具要么只做单点（改简历），要么让你把简历"交出去"（隐私与信任风险）。JobHunter Agent 的答案是：

- **本地优先**：数据留在自己手里，开源可私有化部署
- **真实护栏**：AI 只改表达、不编造事实——量化数字必须来自原文或由你补充
- **全流程闭环**：从投递前的简历打磨，到面试前的预测演练，到投递后的进度追踪

## 功能

| 模块 | 说明 | 状态 |
|------|------|------|
| F1 简历解析 | PDF/TXT/MD → 结构化 JSON，**结果可人工修正**，解析溯源到模型与 Prompt 版本 | ✅ |
| F2 JD 匹配 | 简历 × JD → 参考评分 + 硬性要求命中/缺失 + 差距建议（**明示非权威**） | ✅ |
| F3 简历优化 | 逐句优化 + **三道真实性护栏**（数字护栏 / 动词升级约束 / 意向不得变事实） | ✅ |
| F5 面试预测 | 基于简历事实反向生成面试题：技术深挖/项目拷问/行为/动机，含追问链与回答方向 | ✅ |
| F6 多版本管理 | 版本快照/回退/结构化对比；优化建议**一键应用生成新版本** | ✅ |
| F7 求职追踪 | 状态机看板（投递→笔试→一面→二面→HR→Offer）+ 转化漏斗 | ✅ |
| F4 ATS 模拟 | 关键词覆盖率模拟（降级版，明示非真实 ATS） | 🚧 规划中 |

## 核心亮点

**1. LLM 唯一出口（`app/llm/client.py`）**
所有 AI 调用只走一个方法：Pydantic 契约校验（schema 自动注入请求，输出按契约稳定）、三重 JSON 兜底（直接解析→正则提取→LLM 修复）、重试只对网络错误、输入缓存 24h、每次调用落 `api_call_logs`（成本与质量可审计）。

**2. 三道真实性护栏（简历优化的生命线）**
- **数字护栏**：模糊量化（"提升了效率"）→ 占位符「[请补充具体数字]」，补完才允许写进正式简历
- **动词升级约束**：证据不足时禁止把"参与"改"主导"，升级必须给出依据
- **意向不得变事实**：「有兴趣/学习/了解」禁止升级为「有经验/实战」（真实模型实战验证中发现并封堵的越界行为）

**3. 黄金集回归（AI 功能防退化）**
`tests/fixtures/golden/` 下每份简历 = 原文 + 字段级标注。改 Prompt / 换模型必跑回归，字段准确率低于基线即 CI 失败。

**4. 成本可控**
默认 DeepSeek（中文好、成本低），MVP 全链路实测单次成本 < ¥0.01；免费额度按功能按日硬限制（防薅羊毛）。

## 快速开始

### 方式一：Docker 一键（最快）

```bash
docker compose up -d          # 后端 http://127.0.0.1:8000（API 文档 /docs）
```

### 方式二：本地开发

```bash
# 后端（Python ≥ 3.11）
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env          # 默认 LLM_MODE=mock，无需任何 Key
uvicorn app.main:app --reload

# 前端（Node ≥ 18）
cd frontend
npm install
npm run dev                   # http://localhost:5173（/api 已代理到 8000）
```

### 接入真实 LLM（可选，30 秒）

```bash
# backend/.env
LLM_MODE=real
DEEPSEEK_API_KEY=sk-xxxx
```

默认模型 `deepseek-chat`。切换 GPT-4o 等模型注意成本约 ×15。

## 测试

```bash
cd backend
pytest                        # 21 项：LLM 兜底 + 黄金集回归 + 端到端 API + F5/F6

# 真实模型验证（需 Key，发版前跑）：黄金集解析 + 匹配 + 面试预测三步
PYTHONIOENCODING=utf-8 python scripts/verify_real.py
```

## 架构

```
React 18 + Vite + TS + Tailwind + Zustand + ECharts（亮/暗主题）
        │ REST /api/*
FastAPI + SQLAlchemy + SQLite（可平滑迁 PostgreSQL）
        │ 唯一出口
LLMClient（mock / real 双模式）
  ├─ httpx 裸调 DeepSeek（OpenAI 兼容协议）
  ├─ Pydantic 契约校验 + schema 注入
  ├─ 三重 JSON 兜底 · 重试退避 · 缓存 24h
  └─ api_call_logs 全量留痕
```

```
jobhunter-agent/
├── backend/    FastAPI：app/api 路由 · app/services 业务 · app/llm AI 链路 · tests
├── frontend/   React：pages 五个业务页 · components · stores · api
└── docs/       prompts-changelog（Prompt 版本变更日志）等
```

## 工程规范（团队红线）

1. 一切 LLM 输出必须过 Pydantic 校验，禁止裸 `json.loads`
2. AI 调用全部落 `api_call_logs`，成本与失败率每周抽查
3. Prompt 变更 = 代码变更：走 PR、跑黄金集回归、版本号 +1（记录在 `docs/prompts-changelog.md`）
4. 优化结果中的量化数字必须有来源（原文 / 用户确认 / 占位符）
5. 错误码统一：`503 AI_SERVICE_UNAVAILABLE` / `429 QUOTA_EXCEEDED` / `422 EMPTY_RESUME`

## Roadmap

- **V1.1**：F4 ATS 关键词覆盖率模拟 · 优化建议应用前 diff 预览 · 黄金集扩至 20+
- **V2.0**：F8 文字版模拟面试 · 登录与多设备同步 · PostgreSQL 平滑迁移
- **V3.0**：F10 能力差距分析 · F11 薪资助手（众包数据）· 社区与企业端

## License

[MIT](LICENSE)

---

> **免责声明**：匹配评分为参考性评估，不代表招聘方真实筛选结果；优化建议只改表达、不编造事实，量化数据需本人补充确认。本项目不提供、不鼓励任何形式的招聘信息爬取。
