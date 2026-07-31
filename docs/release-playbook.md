# JobHunter Agent · GitHub 开源发布手册

> **定位**：开源版 = 开发者口碑阵地（本地/自托管）；SaaS Demo 站 = 求职者付费入口。**开源 Star 不会自动变成付费用户**，本手册的每个步骤都在设计"Star → 试用 → 付费"的转化链。
> **前置**：所有发布物料已就绪（README / LICENSE / Docker 一键跑 / 测试全绿），本手册是操作清单。

---

## 1. 发布前检查清单（✅ = 已完成）

- [x] `.env`（含 API Key）已排除入库（`.gitignore` 规则 `.env`）
- [x] 测试数据库 / 上传文件排除（`*.db` / `test_uploads/`）
- [x] 代码内无 Key 残留（扫描确认仅 `.env` 中存在）
- [x] README 开源门面（Badge / 功能表 / 快速开始 / 双入口 CTA / 免责声明）
- [x] MIT LICENSE
- [x] Docker 一键启动（`docker compose up -d`）
- [x] 21 项测试全绿 + 真实模型验证通过

## 2. 创建远程仓库并推送（5 分钟）

```bash
cd jobhunter-agent

# ① 本地初始化并提交
git init -b main
git add .
git commit -m "feat: JobHunter Agent MVP v0.3（F1/F2/F3/F5/F6/F7 全流程）"

# ② GitHub 建仓（网页操作，2 分钟）
#   github.com → New repository → 名称 jobhunter-agent
#   → Public → 不要勾选任何初始化文件（README/License 已有）

# ③ 关联并推送
git remote add origin git@github.com:<你的用户名>/jobhunter-agent.git
git push -u origin main

# ④ 校验（关键！）
git ls-files | grep -E "\.env$|\.db$|test_uploads"   # 必须无输出
```

**推送前自查三连**：
1. `git status` 干净
2. `git ls-files` 无 `.env` / `*.db`
3. 浏览器打开仓库页 → 确认 README 渲染、无敏感文件

## 3. 发布后当天动作

| 动作 | 说明 |
|------|------|
| Topics 打标签 | 仓库页 Settings → Topics：`ai` `resume` `job-hunting` `llm` `fastapi` `react` `deepseek` |
| 打 Release v0.1.0 | Releases → 写 changelog（功能 + 截图 + 一句"在线体验"CTA） |
| Demo 站可用 | README 顶部的 Demo 链接必须是**真实可访问**的地址（否则是最大信任减分项） |
| 默认分支保护 | Settings → Branches → main 要求 PR 才能合入（团队红线落地） |
| 启用 Discussions | 收集使用反馈与 feature 需求 |

## 4. Demo 站落地（双入口的关键，1-2 天）

> 开源用户在 README 点 Demo 链接 → 30 秒内体验到"上传简历→AI 解析→匹配→优化"，这是 Star → 付费的唯一转化路径。

**最小可行方案**（无服务器也能跑）：
- 前端 `npm run build` 产物 → Cloudflare Pages / Vercel 静态托管
- 后端 → 一台最低配云主机（2C2G）跑 Docker，`LLM_MODE=real`
- 免费额度按 `usage` 表每日限制（已是代码内建功能），防薅羊毛
- 域名：`jobhunter-demo.xxx.com`（README 中替换示例地址）

**Demo 站必须有的三样东西**：示例简历一键填入、每日免费额度提示、"想解锁更多？Pro 版"占位入口（先收集意向，暂不做支付）。

## 5. 30 天运营计划（每周 2-3 小时）

| 周 | 动作 | 目标 |
|----|------|------|
| W1 | 发布 + 发帖（V2EX / 掘金 / 即刻 / 小红书，标题主打"简历优化会被 AI 编造事实"痛点） | Star 50+ |
| W2 | 视频/图文教程（"5 分钟本地跑一个 AI 简历助手"），录屏演示三道护栏 | Star 150+ · Demo 日 UV 100+ |
| W3 | 根据 Issues/Discussions 修 3-5 个真实问题并 Release v0.1.1；发"更新日志"帖 | Star 300+ · 转化问卷：Demo 站加"是否愿意付费"按钮 |
| W4 | 整理用户真实简历进黄金集（脱敏后），扩充至 20+；发布 v0.2 | Star 500 · 付费意向 ≥ 30 条再上支付 |

**内容三板斧**（每篇帖子固定三件套）：痛点故事（简历被 AI 写假了）/ 技术亮点（护栏+黄金集回归）/ 行动 CTA（Demo 链接）。

## 6. 维护节奏（长期）

- **每周**：看 Issues/Discussions → 挑 1-2 个修 → 跑回归（`pytest` + `verify_real.py`）→ Release
- **每月**：黄金集 +5 份（脱敏）、成本报表（`api_call_logs` 聚合）、Roadmap 更新
- **社区红线**：任何"简历造假"类功能请求一律拒绝并说明原因（这是产品立身之本）

## 7. 常见问题

- **个人账户还是组织？** 个人账户起步即可，Star 破 500 再迁组织
- **要不要英文 README？** 中文社区起步（你的目标用户是中文求职者），Star 破 1000 补英文
- **有人把 Key 提交进 PR 怎么办？** 加 pre-commit hook：`grep -rn "sk-"` 扫描（仓库根 `.pre-commit-config.yaml` 可后补）
- **被 fork 后商业逻辑怎么办？** 当前全开源；商业版功能（如模拟面试语音）走"独立私有仓库 + 插件机制"，README 已写明双入口

---

*本手册与代码仓库同步交付。发布后把仓库链接发我，我可以帮你过一遍首屏体验与转化路径。*
