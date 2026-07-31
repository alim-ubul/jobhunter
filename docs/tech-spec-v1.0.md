# JobHunter Agent 技术实施方案 v1.0

> **制定人**：Senior Developer（高级开发工程师）
> **依据**：《可行性评估报告_资深开发者评审.md》（2026-07-31 已确认）
> **定位**：从策划案到可执行代码的桥梁。本方案确定 MVP 的架构、数据、接口、Prompt 与开发计划，评审通过后即进入编码阶段。

---

## 1. 方案概览

### 1.1 MVP 范围（严格限定，不加戏）

| 功能 | 说明 | 来源 |
|------|------|------|
| F1 简历解析 | PDF/文本 → 结构化 JSON，**用户可编辑修正** | 策划案 F1 |
| F2 JD 匹配 | 简历 × JD → 参考评分 + 差距分析（明示非权威） | 策划案 F2 |
| F3 简历优化 | 逐句优化，**三道真实性护栏** | 策划案 F3 |
| F7 求职追踪 | 投递状态机看板（ECharts 漏斗） | 策划案 F7 |

**明确不做**：登录注册（MVP 用本地用户数据 + `user_id` 字段预留）、付费、ATS 独立功能、岗位爬虫、语音、多 Agent。

### 1.2 技术栈（最终定版）

```
前端     React 18 + Vite + TypeScript + Tailwind + shadcn/ui + Zustand + ECharts
后端     FastAPI + SQLAlchemy + Pydantic v2 + SQLite（单文件，后续可平滑迁 PostgreSQL）
AI 链路  httpx 裸调 DeepSeek-V3（兼容 OpenAI SDK 协议），Pydantic 输出校验
PDF      PyMuPDF（fitz），解析失败降级提示用户粘贴文本
测试     pytest + 简历黄金数据集（≥20 份字段级标注）+ 回归脚本
部署     Docker Compose（本地） + Vercel/静态托管（前端 Demo）
日志     structlog 结构化日志 + SQLite 内 api_call_logs 表
```

### 1.3 核心工程原则（代码评审红线）

1. **一切 LLM 输出必须过 Pydantic 校验**，禁止裸 `json.loads`
2. **AI 调用全部留痕**：`api_call_logs` 记录 model / prompt_version / tokens / 耗时 / 重试次数
3. **Prompt 版本化**：prompt 文件带 `version`，改 Prompt = 改版本号 + 跑黄金集回归
4. **数字护栏**：优化结果中所有量化数字必须有来源（原文 or 用户确认 or 占位符）
5. **MVP 不用 LangChain / Celery / Redis**，复杂度按需引入

---

## 2. 系统架构

```
┌────────────────────────────────────────────────────┐
│  React 18 前端（Vite + TS）                          │
│  pages: 简历管理 / 匹配分析 / 优化中心 / 求职看板     │
│  shadcn/ui + Tailwind + ECharts + Zustand           │
└───────────────────┬────────────────────────────────┘
                    │ REST /api/* (JSON, Bearer: user_id)
┌───────────────────▼────────────────────────────────┐
│  FastAPI 后端                                       │
│  ┌──────────────────────────────────────────────┐  │
│  │ api/        路由层（薄，只做参数校验+编排）     │  │
│  │ services/   业务层                            │  │
│  │   resume_parser.py    F1 解析                 │  │
│  │   jd_matcher.py       F2 匹配                 │  │
│  │   resume_optimizer.py F3 优化（护栏在此）      │  │
│  │   tracker.py          F7 追踪                 │  │
│  │ llm/        AI 链路（唯一出口）                │  │
│  │   client.py   裸调 + 重试 + 超时 + 成本控制    │  │
│  │   schemas.py  Pydantic 输出契约               │  │
│  │   prompts/    prompts_resume_parse_v1.py 等   │  │
│  │ models/      SQLAlchemy 模型                  │  │
│  │ core/        配置 / 日志 / 错误码              │  │
│  └──────────────────────────────────────────────┘  │
└───────────────────┬────────────────────────────────┘
                    │
┌───────────────────▼────────────────────────────────┐
│  SQLite (jobhunter.db) + uploads/ 简历原始文件      │
└────────────────────────────────────────────────────┘
```

**关键设计决策**：
- **解析/匹配/优化三条链路完全独立**，各自一个 service + 一个 prompt 版本，互不依赖——避免"改优化影响了解析"这种蝴蝶效应
- **LLM 客户端是唯一出口**：业务层不直接 import openai/httpx，统一走 `llm/client.py`，成本与质量监控只需盯一个点
- **上传文件与解析结果分离存储**：原始 PDF 存 `uploads/`，解析结果存 JSON 列，用户修正后更新 JSON 列——可随时重解析对比

---

## 3. 数据模型（SQLAlchemy）

### 3.1 表结构总览

```mermaid
erDiagram
    RESUMES ||--o{ EXPERIENCES : contains
    RESUMES ||--o{ RESUME_VERSIONS : versions
    RESUMES ||--o{ OPTIMIZATIONS : optimized_into
    JOB_POSTS ||--o{ MATCH_REPORTS : matched
    RESUMES ||--o{ MATCH_REPORTS : matched
    RESUMES ||--o{ APPLICATIONS : tracked
    JOB_POSTS ||--o{ APPLICATIONS : applied
    API_CALL_LOGS }o--|| PROMPT_VERSIONS : uses
```

### 3.2 关键表定义（字段级）

**resumes**（简历主表）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| user_id | str | MVP 用设备生成的 UUID，预留多用户 |
| file_path | str | 原始文件存储路径 |
| file_type | str | pdf / txt / md |
| raw_text | text | 提取的纯文本 |
| parsed_json | JSON | 解析结果（schema 见 3.3），**用户修正后更新此列** |
| parse_model | str | 解析所用模型 |
| prompt_version | str | 解析 Prompt 版本 |
| created_at / updated_at | datetime | |

**experiences**（结构化经历表 —— F6 多版本的原子化基础）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| resume_id | FK | |
| type | str | education / work / project / skill / award |
| title | str | 职位名 / 项目名 / 学历 |
| org | str | 公司 / 学校 / 组织 |
| period | str | 原文时间（保真，避免日期推理错误） |
| bullets | JSON | 逐条要点数组，**每条带原文 id**（供优化追溯） |

**job_posts**（JD 表，手动粘贴）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| user_id | str | |
| title | str | 岗位名 |
| company | str | 公司名 |
| raw_text | text | 完整 JD |
| created_at | datetime | |

**match_reports**（匹配报告，**持久化可回看**）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| resume_id / job_post_id | FK | |
| score | int | 0-100 参考分 |
| confidence | str | low / medium / high |
| hard_matches | JSON | 硬性要求命中清单 |
| hard_misses | JSON | 硬性要求缺失清单 |
| strengths / gaps / advice | JSON | 亮点 / 差距 / 建议 |
| model / prompt_version | str | 溯源 |
| created_at | datetime | |

**optimizations**（优化记录，**改动可追溯的核心表**）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| resume_id / job_post_id | FK | |
| item_type | str | summary / experience / bullet |
| item_ref | str | 被改条目的原文 id |
| original_text | text | 原文 |
| optimized_text | text | 改后 |
| reason | text | 理由（必须具体） |
| need_user_input | bool | 是否含占位符需用户补数据 |
| placeholders | JSON | 占位符清单 |
| accepted | bool | 用户采纳状态（默认 null，可反馈） |
| created_at | datetime | |

**applications**（求职追踪，状态机）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| user_id / resume_id / job_post_id | FK | |
| company / position | str | |
| status | enum | applied → written_test → interview1 → interview2 → hr_round → offer → rejected |
| next_action | str | 下一步动作 + 提醒日期 |
| notes | text | |
| created_at / updated_at | datetime | |

**api_call_logs**（成本与质量监控）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| user_id | str | |
| feature | str | parse / match / optimize |
| model | str | |
| prompt_version | str | |
| input_tokens / output_tokens | int | 成本核算依据 |
| latency_ms | int | |
| retries | int | |
| success | bool | |
| error | text | 失败原因 |
| created_at | datetime | |

**prompt_versions**（Prompt 版本登记表）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | int PK | |
| feature | str | |
| version | str | 语义化版本，如 v1.2 |
| content | text | Prompt 全文快照 |
| eval_score | float | 黄金集评估得分 |
| note | text | 变更说明 |
| created_at | datetime | |

### 3.3 解析结果 schema（Pydantic 契约）

```python
class Experience(BaseModel):
    type: Literal["education", "work", "project", "skill", "award"]
    title: str = ""
    org: str = ""
    period: str = ""          # 保真原文，如 "2021.09 - 2024.06"
    bullets: list[str] = []   # 逐条要点

class ParsedResume(BaseModel):
    name: str = ""
    phone: str = ""
    email: str = ""
    city: str = ""
    position_intent: str = ""       # 求职意向
    years_experience: str = ""      # 原文口径，不做数值推断
    education: list[Experience] = []
    work_experience: list[Experience] = []
    projects: list[Experience] = []
    skills: list[str] = []
    certifications: list[str] = []
    summary: str = ""
    language: Literal["zh", "en", "mixed"] = "zh"
```

> **设计意图**：`period` 保真不推断（日期推理是 LLM 幻觉高发区）；`years_experience` 用字符串保留原文口径。解析引擎只做"搬运"，不做"推断"。

---

## 4. API 设计（REST）

统一前缀 `/api`，请求头 `X-User-Id: <uuid>`。错误统一 `{ "code": "ERR_XXX", "message": "...", "detail": {} }`。

### 4.1 端点清单

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/resumes` | multipart 上传简历（pdf/txt/md），同步返回解析结果 |
| GET | `/api/resumes` | 简历列表 |
| GET | `/api/resumes/{id}` | 简历详情（含 parsed_json） |
| PUT | `/api/resumes/{id}` | **用户修正解析结果**（整体覆盖 parsed_json，记录 updated_at） |
| POST | `/api/resumes/{id}/reparse` | 重新解析（模型/Prompt 升级后用） |
| POST | `/api/jobs` | 手动录入 JD |
| GET | `/api/jobs` | JD 列表 |
| POST | `/api/match` | body: `{resume_id, job_post_id}` → 生成匹配报告 |
| GET | `/api/match/{resume_id}/{job_id}` | 取历史报告（已存在则直接返回，省 token） |
| POST | `/api/resumes/{id}/optimize` | body: `{job_post_id, scope: ["summary","experience"]}` → 逐条优化建议 |
| PATCH | `/api/optimizations/{id}` | 用户采纳/拒绝建议 |
| GET | `/api/applications` | 追踪列表（可按状态筛选） |
| POST | `/api/applications` | 新增投递 |
| PATCH | `/api/applications/{id}` | 更新状态 / 下一步动作 |
| GET | `/api/usage` | 今日调用次数与 token 用量（免费额度硬限制用） |

### 4.2 关键响应示例

**POST /api/resumes（解析成功）**
```json
{
  "resume_id": 1,
  "parse": {
    "name": "张三",
    "position_intent": "前端开发工程师",
    "years_experience": "3 年",
    "skills": ["React", "TypeScript", "Node.js"],
    "work_experience": [
      { "type": "work", "title": "前端工程师", "org": "某某科技",
        "period": "2022.06 - 至今", "bullets": ["负责..."] }
    ],
    "summary": "..."
  },
  "warnings": ["未识别到手机号", "教育经历字段为空"],
  "cost": { "model": "deepseek-chat", "tokens": 2340 }
}
```

**POST /api/match**
```json
{
  "report_id": 7,
  "score": 72,
  "confidence": "medium",
  "hard_matches": ["学历: 本科要求满足", "必备技能: React 命中"],
  "hard_misses": ["必备技能: Vue3 未提及", "年限: 要求5年, 简历显示3年"],
  "strengths": ["项目经历与岗位方向高度相关"],
  "gaps": ["缺少性能优化相关描述"],
  "advice": ["补充第3个项目中的性能指标", "技能区补上 Vue3 学习经历"],
  "disclaimer": "评分为参考性匹配评估，不代表招聘方真实筛选结果"
}
```

---

## 5. LLM 链路设计（核心质量关卡）

### 5.1 调用封装（llm/client.py 骨架）

```python
# llm/client.py —— 全系统唯一 LLM 出口
class LLMClient:
    def __init__(self, model: str = "deepseek-chat",
                 base_url: str = "https://api.deepseek.com",
                 max_retries: int = 2, timeout: float = 60):
        self._http = httpx.AsyncClient(timeout=timeout)
        ...

    async def complete_json(
        self, *, system: str, user: str,
        schema: type[BaseModel],
        feature: str, prompt_version: str,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        user_id: str = "anon",
    ) -> tuple[BaseModel, CallStat]:
        """裸调用 + Pydantic 校验 + 重试 + 成本留痕。业务层只调这一个方法。"""
        # 1. 缓存命中检查（输入 hash，24h 有效，省 token）
        # 2. 循环调用（重试 ≤ max_retries，指数退避 1s/2s）
        #    - response_format={"type": "json_object"} 强制 JSON
        # 3. 响应解析：
        #    - 优先 json.loads
        #    - 失败则正则提取首个 {...} 块
        #    - 再失败则调用 repair：把原始响应交给模型"修正为合法 JSON"
        # 4. schema.model_validate(data)，校验失败 → 字段级兜底默认值 + warning
        # 5. 写 api_call_logs（成功/失败都记）
        # 6. 返回 (model 实例, CallStat)
```

**关键决策**：
- `response_format=json_object` + 三重解析兜底（json → 正则提取 → LLM 修复），把"LLM 输出坏 JSON"的概率压到 <1%
- 重试只对**网络/5xx/超时**重试；校验失败不重试（重试也没用，直接走修复）
- 默认 `temperature=0.2`（解析/匹配要稳定），优化任务可放宽到 0.5
- **缓存**：解析结果 24h 内同输入直接返回（同份简历反复打开不重复烧钱）

### 5.2 免费额度硬限制（防薅羊毛）

```python
FREE_QUOTA = {
    "parse":   {"daily": 5},    # 每日 5 次
    "match":   {"daily": 10},
    "optimize": {"daily": 3},   # 优化最贵，最严
}
# 实现：usage 表按 user_id+date 累计，超出返回 429 + 明确提示
```

### 5.3 成本预算（DeepSeek-V3 定价估算）

| 场景 | 平均 input | 平均 output | 单次成本(≈) | 月成本假设 |
|------|-----------|------------|------------|-----------|
| 解析 | 3K tokens | 1.5K tokens | ¥0.006 | 1000 次 ≈ ¥6 |
| 匹配 | 2K | 1K | ¥0.004 | 3000 次 ≈ ¥12 |
| 优化 | 8K | 3K | ¥0.014 | 1000 次 ≈ ¥14 |

> 结论：DeepSeek 下 MVP 月成本几十元，可忽略。**一旦切 GPT-4o，成本 ×15，必须保持"优化默认 DeepSeek、高端模型需用户手动开启"的配置。**

---

## 6. Prompt 工程初稿（v1.0 完整文本）

> Prompt 全部按"系统提示 + 任务 + 输出约束"三段式，输出契约与 Pydantic schema 严格一致。文件存放 `backend/app/llm/prompts/`，带版本号。

### 6.1 简历解析 prompt_resume_parse_v1.py

```python
SYSTEM_PARSE = """
你是一个专业的简历解析引擎。你的任务是把简历原文忠实提取为结构化 JSON。
铁律：
1. 只提取原文中明确存在的信息，禁止推测、补全、编造。
2. 缺失字段返回空字符串或空数组，绝不用占位文本（如"无"、"未提供"）。
3. 时间字段（period）一律保留原文写法（如"2021.09 - 2024.06"），禁止换算、推断、补全年份。
4. 工作经历、项目经历、教育经历逐条拆分；同一段经历内的多个要点拆为 bullets 数组。
5. summary 只做忠实精简，不增删任何事实，禁止润色美化。
6. 数字、公司名、项目名必须与原文完全一致，一字不改。
7. 输出必须是合法 JSON，字段严格遵循给定 schema；语言字段：简历以中文为主填 zh，英文为主填 en，混排填 mixed。
"""

USER_PARSE = """
请解析以下简历，输出结构化 JSON：

<resume_text>
{resume_text}
</resume_text>
"""
```

### 6.2 JD 匹配 prompt_jd_match_v1.py

```python
SYSTEM_MATCH = """
你是一位资深 HR 分析师，负责评估简历与岗位 JD 的匹配度。
输出约束：
1. 硬性要求（hard requirements）逐条核对：学历、工作年限、必备技能、证书、语言。命中/缺失分开列出，每项注明依据。
2. 评分规则：总分 0-100。关键必备技能缺失每项扣 15 分；其他硬性要求缺失每项扣 5-10 分；加分项命中可加 3-5 分（总分不超 100）。
3. confidence 依据信息完整度判定：简历和 JD 信息都完整填 high；任一方明显简略填 medium；简历过于简陋填 low。
4. advice 给 3-5 条可执行建议，结合简历具体内容，禁止空话（如"提升综合能力"）。
5. 必须在结果中输出 disclaimer 字段："本评分为参考性匹配评估，不代表招聘方真实筛选结果"。
6. 只评估"匹配度"，不评估简历质量本身；禁止评价候选人个人（如"工作年限短"可以，"能力差"不行）。
"""
```

### 6.3 简历优化 prompt_resume_optimize_v1.py（护栏核心）

```python
SYSTEM_OPTIMIZE = """
你是一位简历优化专家。目标：提升表达质量，绝不改变事实。以下铁律违反任何一条都视为严重错误：
1. 【禁止编造】不得新增原文不存在的经历、技能、项目、奖项、数字。
2. 【数字护栏】量化数字必须来自原文。原文模糊处（如"提升了效率"），改后写占位符「[请补充具体数字]」，并在 placeholders 中登记该条目，提示用户补数据。
3. 【动词升级】仅当原文证据支持时，才可将"参与/协助/负责"升级为"主导/设计/实现/交付"；证据不足则保留原动词。升级必须同时给出依据。
4. 【事实主体】不得改变项目归属、职责范围、时间先后。原文说"团队协作完成"，不得改为"独立完成"。
5. 【输出格式】逐条输出优化建议，每条必须包含：original_text（原文）、optimized_text（改后）、reason（理由）、need_user_input（是否含占位符）、placeholders（占位符列表，无则空数组）。
6. 【理由要求】reason 必须具体说明改了什么：用词、句式、结构、量化、精简。禁止"更专业""更有说服力"这类空话。
7. 只优化 bullets 和 summary；不新增条目、不删除条目（可合并同段落的重复要点并说明）。
"""
```

> **落地要点**：`need_user_input=True` 的条目在前端必须高亮显示"待补充数据"，用户补完才允许导出——这是防"AI 简历一看就是编的"的最后一道闸。

---

## 7. 项目结构（monorepo 规范）

```
jobhunter-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 实例、CORS、路由注册
│   │   ├── api/
│   │   │   ├── resumes.py       # F1 相关端点
│   │   │   ├── jobs.py          # JD 录入
│   │   │   ├── match.py         # F2
│   │   │   ├── optimize.py      # F3
│   │   │   ├── applications.py  # F7
│   │   │   └── usage.py         # 额度
│   │   ├── services/
│   │   │   ├── resume_parser.py
│   │   │   ├── jd_matcher.py
│   │   │   ├── resume_optimizer.py
│   │   │   └── tracker.py
│   │   ├── llm/
│   │   │   ├── client.py
│   │   │   ├── schemas.py
│   │   │   └── prompts/
│   │   │       ├── resume_parse_v1.py
│   │   │       ├── jd_match_v1.py
│   │   │       └── resume_optimize_v1.py
│   │   ├── models/              # SQLAlchemy 表模型
│   │   ├── schemas/             # 请求/响应 Pydantic
│   │   ├── core/                # config.py / logging.py / errors.py
│   │   └── utils/               # pdf_extractor.py / cache.py
│   ├── tests/
│   │   ├── fixtures/golden/     # ★ 黄金数据集：20+ 份标注简历
│   │   │   ├── case_001/  (resume.pdf + expected.json + jd.txt)
│   │   │   └── ...
│   │   ├── test_parser.py       # 解析回归（黄金集驱动）
│   │   ├── test_matcher.py
│   │   ├── test_optimizer.py
│   │   └── test_llm_client.py   # mock 响应测重试/兜底
│   ├── pyproject.toml
│   ├── .env.example             # DEEPSEEK_API_KEY / MODEL 等
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/               # ResumePage / MatchPage / OptimizePage / TrackerPage
│   │   ├── components/
│   │   ├── stores/              # Zustand
│   │   ├── api/client.ts        # axios 封装（X-User-Id 头）
│   │   └── types/
│   ├── package.json
│   └── vite.config.ts
├── docs/
│   ├── 01-architecture.md
│   └── prompts-changelog.md     # Prompt 版本变更日志
└── README.md                    # 开源门面 + Demo CTA
```

---

## 8. 六周开发计划（每周验收标准）

| 周 | 内容 | 验收标准 |
|----|------|---------|
| **W1** | 脚手架（前后端）+ 数据模型 + PDF 提取 + 上传/解析链路 + `llm/client.py` | 上传 PDF 能返回解析 JSON；`api_call_logs` 落库；坏 JSON 兜底有单测 |
| **W2** | 黄金数据集搭建（20 份标注）+ 解析回归测试 + 解析结果编辑页 | 黄金集字段准确率 ≥90%；修正 UI 可整体覆盖 parsed_json |
| **W3** | JD 录入 + 匹配链路 + 匹配报告页（评分/差距/建议 + disclaimer） | 匹配结果可回看（同输入不重复烧 token）；报告含 disclaimer |
| **W4** | 优化链路 + 三道护栏 + 优化对比 UI（原文→改后→理由→采纳/拒绝） | 占位符条目高亮；`optimizations` 表全字段落库 |
| **W5** | 求职追踪看板（状态机 + ECharts 漏斗 + 下一步提醒） | 状态流转完整；看板数据正确 |
| **W6** | 免费额度限制 + 打磨 + 本地 Docker 一键跑 + GitHub 开源发布 | 额度 429 生效；README 有 Demo CTA；跑通端到端演示 |

**每周固定动作**：代码评审（AI 链路两人过）+ 黄金集回归 + 结构化日志抽查。

---

## 9. 工程质量规范（团队执行标准）

1. **黄金集回归是 AI 功能的唯一防退化手段**：解析模型/Prompt 任何改动，必须跑 `pytest tests/test_parser.py`，字段准确率低于基线即 CI 失败
2. **三套测试**：单元（算法/护栏逻辑）+ 集成（API 链路）+ 黄金集回归（AI 质量），CI 全绿才可合并
3. **AI 调用日志必查**：每周抽查 `api_call_logs`，看失败率、token 趋势、单用户异常用量
4. **Prompt 变更 = 代码变更**：走 PR、更新 changelog、跑评估、版本号 +1
5. **错误处理规范**：LLM 超时/5xx 统一 `503 AI_SERVICE_UNAVAILABLE`；额度超限统一 `429 QUOTA_EXCEEDED`；解析无文本统一 `422 EMPTY_RESUME`
6. **隐私底线**：上传文件仅存本机 `uploads/`；`/api/usage` 之外的接口不返回任何费用数据；一键删除用户全部数据的功能必须存在

---

## 10. 下一阶段（确认后立即执行）

1. **生成项目脚手架**：backend + frontend 基础工程（依赖锁定、目录、配置、CI 骨架）
2. **黄金数据集指南**：标注规范 + 前 5 份样例
3. **接入 DeepSeek 真实跑通解析链路**（需你提供 `DEEPSEEK_API_KEY`，没有的话先用 mock 数据开发）

---

*本方案 v1.0 由资深开发工程师制定。如无异议，下一轮直接出脚手架代码。*
