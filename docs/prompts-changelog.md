# Prompt 版本变更日志

> 规范：改 Prompt = 改版本号 + 本日志 + 黄金集回归。当前所有注册版本见 `app/llm/prompts.py` 的 PROMPT_REGISTRY。

## 2026-07-31（首轮真实模型实战）

### resume_optimize v1.0 → v1.1
**背景**：真实 DeepSeek 端到端验证时发现，模型将 summary 中「对 AI 应用开发有浓厚兴趣」改写为「有 AI 应用开发实战经验」——把意向表达升级成了事实表述，违反真实性底线。
**变更**：
- 新增铁律 5【意向不得变事实】：原文「有兴趣/学习/了解/入门/接触」禁止升级为「有经验/实战/精通/负责」；确需表达须标记 `need_user_input=true` + 占位符「[请补充真实经历]」
- 原有铁律顺延编号
**评估**：黄金集 mock 回归通过（12 项测试全绿）；真实模型复测待下一轮（可跑 `scripts/verify_real.py`）

### resume_parse v1.0（首轮优化，未改版本号前缀逻辑）
真实解析暴露 3 个问题，本轮修复：
1. **schema 未传给模型**（根因）：`build_real_call` 现在接收 `schema` 参数，自动将 JSON Schema 附加到 user 消息 —— 结构化输出从"模型猜"变为"按契约"，解析全空问题消失
2. **字段映射未定义**：SYSTEM_PARSE 新增铁律 4（title=职位/项目/学校，org=公司/组织/专业）与铁律 5（求职意向 → position_intent）
3. **DeepSeek json_object 要求**：prompt 必须含 "json" 字样，已在 `llm/client.py` 统一兜底追加，业务 Prompt 无需各自维护
4. **黄金集标注修正**：work 条目语义应为 title=职位、org=公司（原标注把行首公司名当 title）；mock 解析同步修正

### 工程经验沉淀（真实环境才知道的坑）
- DeepSeek `response_format=json_object` 模式：prompt 不含 "json" 会直接 400
- 结构化输出不传 JSON Schema，模型输出字段名全靠猜，同一输入两次结果差异巨大（一次对一次全空）
- 真实 LLM 的"过度润色"倾向比预想强：需要规则引擎后置校验（扫描 兴趣→经验 等模式），列为 Phase 2 待办
- 端到端验证脚本客户端超时需 ≥60s（LLM 调用 2-4s，加上服务端排队）

## 待办（Phase 2）
- [ ] 优化结果后置规则引擎：检测「兴趣/学习/了解 → 经验/实战/精通」越界模式，命中即打回或强制标记 need_user_input
- [ ] 黄金集扩充至 20+ 份（含英文简历、排版复杂 PDF）
- [ ] Prompt 评估得分纳入 prompt_versions 表（eval_score 字段已预留）
