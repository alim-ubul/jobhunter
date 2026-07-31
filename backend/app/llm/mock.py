"""mock 模式规则生成器：无 API Key 时全链路可跑，用于开发与演示。

注意：mock 只做"结构示意"，不追求真实 LLM 的质量。接入真实 Key 后（LLM_MODE=real）自动切换。
"""
import re
from datetime import date

from app.llm.schemas import Experience, MatchResult, OptimizationItem, OptimizationResult, ParsedResume

# 常用技能词表（中英文混排场景）
SKILLS = [
    "React", "Vue", "TypeScript", "JavaScript", "Node.js", "Python", "Java", "Go", "C++", "Rust",
    "Flask", "Django", "FastAPI", "Spring", "MySQL", "PostgreSQL", "Redis", "MongoDB", "Kafka",
    "Docker", "Kubernetes", "AWS", "阿里云", "Git", "Linux", "Nginx", "CI/CD", "TensorFlow",
    "PyTorch", "Pandas", "NumPy", "机器学习", "深度学习", "NLP", "LLM", "RAG", "Agent",
    "HTML", "CSS", "Tailwind", "Webpack", "Vite", "ECharts", "Three.js", "Canvas", "Cocos",
    "Photoshop", "Figma", "Blender", "C4D", "AE", "PR", "ComfyUI", "n8n",
]

SECTION_PATTERNS = [
    ("education", r"教育(背景|经历)"),
    ("work", r"(工作|实习)(经历|经验)"),
    ("project", r"项目(经历|经验)"),
    ("skill", r"(专业技能|技能清单|技能)"),
    ("award", r"(获奖|荣誉|证书|资质)"),
    ("summary", r"(自我评价|个人总结|个人简介|关于我)"),
]

WEAK_VERBS = {"参与": "主导", "协助": "负责", "帮忙": "支持", "辅助": "承担"}


def _extract_sections(text: str) -> dict[str, str]:
    """按常见简历节标题粗切分文本。"""
    lines = text.splitlines()
    order: list[tuple[int, str, list[str]]] = []
    for idx, line in enumerate(lines):
        for key, pat in SECTION_PATTERNS:
            if re.search(pat, line):
                order.append((idx, key, []))
                break
    order.sort(key=lambda x: x[0])
    sections: dict[str, str] = {}
    for i, (idx, key, buf) in enumerate(order):
        end = order[i + 1][0] if i + 1 < len(order) else len(lines)
        sections[key] = "\n".join(l for l in lines[idx:end] if l.strip())
    return sections


def _extract_experiences(block: str, typ: str) -> list[Experience]:
    """经历块 → 条目列表（标题/组织/时间/要点）。"""
    items: list[Experience] = []
    blocks = re.split(r"\n\s*\n", block.strip())
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        if not lines:
            continue
        title, org, period = "", "", ""
        for l in lines[:3]:
            # 格式：名称 | 组织/职位 | 时间（分隔符前允许空格）
            m = re.match(r"(.{1,40}?)[\s]*[|｜/][\s]*(.{1,40}?)[\s]*[|｜/][\s]*([\d]{4}[.\-/年][\d]{0,2}.*?)$", l)
            if m and len(lines) > 1:
                a, b, period = m.group(1), m.group(2), m.group(3)
                # 语义映射：work 行是「公司 | 职位 | 时间」，其余是「名称 | 组织/角色 | 时间」
                if typ == "work":
                    title, org = b, a
                else:
                    title, org = a, b
                break
        if not title:
            title = lines[0]
        bullets = [l for l in lines[1:] if l.startswith(("·", "-", "•", "*", "1.", "2.", "3."))] or lines[1:]
        items.append(Experience(type=typ, title=title, org=org, period=period, bullets=bullets))
    return items[:6]


def mock_parse(resume_text: str) -> ParsedResume:
    """规则解析：结构化输出 + 缺失字段留空（遵循契约）。"""
    sections = _extract_sections(resume_text)
    name_match = re.search(r"^([\u4e00-\u9fa5]{2,4})\s*$", resume_text, re.M)
    phone = re.search(r"1[3-9]\d{9}", resume_text)
    email = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", resume_text)
    skills = [s for s in SKILLS if re.search(rf"(?i){re.escape(s)}", resume_text)]

    result = ParsedResume(
        name=name_match.group(1) if name_match else "",
        phone=phone.group(0) if phone else "",
        email=email.group(0) if email else "",
        city=re.search(r"城市[:：]\s*(\S+)", resume_text).group(1)
        if re.search(r"城市[:：]\s*(\S+)", resume_text) else "",
        position_intent=re.search(r"求职意向[:：]\s*(\S+)", resume_text).group(1)
        if re.search(r"求职意向[:：]\s*(\S+)", resume_text) else "",
        years_experience=re.search(r"(\d+)\s*年(以上)?(工作经验|经验)", resume_text).group(1) + " 年"
        if re.search(r"(\d+)\s*年(以上)?(工作经验|经验)", resume_text) else "",
        education=_extract_experiences(sections.get("education", ""), "education"),
        work_experience=_extract_experiences(sections.get("work", ""), "work"),
        projects=_extract_experiences(sections.get("project", ""), "project"),
        skills=skills,
        certifications=[l.strip() for l in sections.get("award", "").splitlines() if l.strip()][:5],
        summary=sections.get("summary", "").strip(),
        language="zh" if re.search(r"[\u4e00-\u9fa5]", resume_text) else "en",
    )
    return result


def mock_match(resume: ParsedResume, jd_text: str) -> MatchResult:
    """规则打分：技能重叠 + 硬性要求命中。"""
    jd_skills = [s for s in SKILLS if re.search(rf"(?i){re.escape(s)}", jd_text)]
    resume_skills = set(resume.skills)
    hit = [s for s in jd_skills if s in resume_skills]
    miss = [s for s in jd_skills if s not in resume_skills]

    score = 50 + len(hit) * 6 - len(miss) * 3
    # 硬性要求：学历 / 年限
    hard_matches, hard_misses = [], []
    if re.search(r"(本科|硕士|大专)", resume.text_of_edu()) and re.search(r"(本科|硕士|大专)", jd_text):
        hard_matches.append("学历要求命中")
    elif re.search(r"(本科|硕士|大专)", jd_text):
        hard_misses.append("学历要求待核对")
    if resume.years_experience and jd_text:
        hard_misses.append("工作年限口径需人工确认（以简历原文为准）")

    if resume.projects:
        hard_matches.append("项目经历与岗位方向相关")
    score = max(0, min(100, score))
    advice = [
        f"技能区补充：{', '.join(miss[:3])}" if miss else "硬性技能全部命中，可突出项目产出",
        "补充可量化的项目成果（如性能提升百分比）",
        "将简历中与 JD 重复的关键词前置到技能区首行",
    ]
    return MatchResult(
        score=score,
        confidence="high" if len(jd_skills) <= 6 and hit else ("medium" if hit else "low"),
        hard_matches=hard_matches,
        hard_misses=hard_misses,
        strengths=["技能重叠：" + ", ".join(hit[:5])] if hit else ["简历技能信息有限"],
        gaps=[f"JD 要求但简历未提及：{', '.join(miss[:5])}"] if miss else ["无明显技能缺口"],
        advice=advice,
        disclaimer="本评分为参考性匹配评估，不代表招聘方真实筛选结果",
    )


def mock_optimize(resume: ParsedResume, jd_text: str) -> OptimizationResult:
    """模板优化：演示三道护栏（弱动词升级 + 量化占位符 + 理由）。"""
    items: list[OptimizationItem] = []
    if resume.summary:
        items.append(
            OptimizationItem(
                item_type="summary",
                item_ref="summary",
                original_text=resume.summary[:200],
                optimized_text=f"{resume.summary[:120].rstrip('。')}，在{[', '.join(resume.skills[:3]) or '相关技术']}方向具备实战经验，主导交付多个[请补充项目数量]项目。",
                reason="结构上补充了技能锚点与量化占位符，让 HR 30 秒内看到核心标签；数字需用户本人补充，未编造。",
                need_user_input=True,
                placeholders=["请补充项目数量"],
            )
        )
    for exp in resume.work_experience:
        for i, b in enumerate(exp.bullets):
            replaced, need, ph = False, False, []
            for weak, strong in WEAK_VERBS.items():
                if weak in b:
                    b_new = b.replace(weak, strong)
                    items.append(
                        OptimizationItem(
                            item_type="bullet",
                            item_ref=f"{exp.title}:{i}",
                            original_text=b,
                            optimized_text=b_new,
                            reason=f"将弱动词「{weak}」升级为「{strong}」：原文描述的责任范围足以支撑该升级；若实际并非主导，请改回。",
                            need_user_input=False,
                            placeholders=[],
                        )
                    )
                    replaced, need = True, False
                    break
            if not replaced:
                ph = [m.group(0) for m in re.finditer(r"提升了?[^，。]*?(效率|性能|转化|成本)", b)]
                if ph:
                    items.append(
                        OptimizationItem(
                            item_type="bullet",
                            item_ref=f"{exp.title}:{i}",
                            original_text=b,
                            optimized_text=re.sub(
                                r"提升了?[^，。]*?(效率|性能|转化|成本)",
                                r"提升\1 [请补充具体数字]",
                                b,
                            ),
                            reason="为模糊的改进描述补充量化占位符；数字必须由本人填写，未编造。",
                            need_user_input=True,
                            placeholders=["请补充具体数字"],
                        )
                    )
                    need = True
                elif len(b) > 30:
                    items.append(
                        OptimizationItem(
                            item_type="bullet",
                            item_ref=f"{exp.title}:{i}",
                            original_text=b,
                            optimized_text=b,
                            reason="该条目结构完整，仅建议在面试中准备 STAR 细节（当前版本不主动改动，避免失真）。",
                            need_user_input=False,
                            placeholders=[],
                        )
                    )
    return OptimizationResult(items=items[:12], summary=f"共生成 {len(items)} 条优化建议（{date.today().isoformat()} mock 模式）")


def text_of_edu(self: ParsedResume) -> str:
    return " ".join(f"{e.title} {e.org}" for e in self.education)


ParsedResume.text_of_edu = text_of_edu  # 挂载辅助方法（mock_match 使用）


# ---------- F5 面试预测 ----------

def mock_interview(resume: ParsedResume, jd_text: str = "") -> dict:
    """规则生成面试问题：问题锚点全部来自简历真实内容（技能/项目/经历）。"""
    from app.llm.schemas import InterviewPrediction, InterviewQuestionItem

    items: list[InterviewQuestionItem] = []
    skills = resume.skills[:4]
    top_skills = ", ".join(skills) or "你的核心技能"

    # tech：基于技能与工作经历
    for s in skills[:3]:
        items.append(InterviewQuestionItem(
            category="tech",
            question=f"你在简历中提到使用 {s}，请讲一个你用它解决实际问题的具体场景？",
            intent=f"考察 {s} 的实战深度而非背概念",
            difficulty="medium",
            follow_ups=["当时为什么选择这个方案？", "如果重来一次会怎么改进？"],
            answer_hint=f"从简历中的项目经历出发，按『背景-职责-方案-结果』结构回答；结果部分尽量给出可量化的描述，缺失的数字不要编造。",
        ))
    if resume.work_experience:
        items.append(InterviewQuestionItem(
            category="tech",
            question=f"结合你在 {resume.work_experience[0].org} 的工作，谈谈你对技术选型的理解？",
            intent="考察工程判断力与取舍能力",
            difficulty="high",
            follow_ups=["遇到过选型失误吗？如何补救？"],
            answer_hint="围绕简历中实际用到的技术栈说明选型依据；如果没有真实失误经历，坦诚说明即可，不要虚构。",
        ))

    # project：基于项目经历深挖
    for p in resume.projects[:2]:
        anchor = p.bullets[0] if p.bullets else p.title
        items.append(InterviewQuestionItem(
            category="project",
            question=f"项目「{p.title}」中，{anchor[:40]} 这一步你具体是怎么做的？难点在哪？",
            intent="考察项目真实参与度与深度",
            difficulty="medium",
            follow_ups=["数据/性能指标具体是多少？", "这个方案有什么缺陷？"],
            answer_hint=f"紧扣简历原文的{anchor[:20]}展开；量化数字如原文没有，用「[请补充具体数字]」占位，面试前本人补齐。",
        ))
        items.append(InterviewQuestionItem(
            category="project",
            question=f"「{p.title}」如果现在让你重构，你会改哪些设计决策？",
            intent="考察复盘能力与架构意识",
            difficulty="high",
            follow_ups=["最想先改哪一处？为什么？"],
            answer_hint="基于简历项目技术栈提出 1-2 个具体改进点（如引入缓存、拆分服务），避免泛泛而谈。",
        ))

    # behavior：基于经历推断
    if resume.projects or resume.work_experience:
        items.append(InterviewQuestionItem(
            category="behavior",
            question="讲一次你在项目/工作中和同事意见不一致的经历，最后怎么处理的？",
            intent="考察沟通与冲突处理能力",
            difficulty="low",
            follow_ups=["如果对方坚持己见呢？"],
            answer_hint="用 STAR 结构讲真实经历；若简历中没有冲突经历，如实说没有并补充平时如何沟通对齐。",
        ))

    # fundamental
    items.append(InterviewQuestionItem(
        category="fundamental",
        question="请做一个 1 分钟自我介绍（结合你的求职意向）。",
        intent="考察表达结构与岗位匹配度",
        difficulty="low",
        follow_ups=["你为什么选择这个方向？"],
        answer_hint=f"结构：我是谁（{resume.name or '本人'}）- 核心技能（{top_skills}）- 代表经历 - 为什么匹配该岗位；时间控制在 60 秒。",
    ))
    items.append(InterviewQuestionItem(
        category="fundamental",
        question="未来 2-3 年的职业规划是什么？",
        intent="考察稳定性与成长性",
        difficulty="low",
        follow_ups=[],
        answer_hint=f"结合 {resume.position_intent or '求职意向'} 说明技术深耕与成长路径，避免空谈『成为管理者』。",
    ))

    return InterviewPrediction(
        items=items,
        summary=f"共生成 {len(items)} 道预测题（mock 模式，锚点均来自简历原文）",
    ).model_dump()
