"""F6 版本服务：快照/切换/结构化 diff/优化建议批量应用（改动可追溯）。"""
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import Optimization, Resume, ResumeVersion


def next_version_no(db: Session, resume_id: int) -> int:
    latest = (
        db.query(ResumeVersion)
        .filter_by(resume_id=resume_id)
        .order_by(ResumeVersion.version_no.desc())
        .first()
    )
    return (latest.version_no + 1) if latest else 1


def _get_resume(db: Session, user_id: str, resume_id: int) -> Resume:
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user_id:
        raise NotFoundError("简历不存在")
    return r


def create_snapshot(
    db: Session, user_id: str, resume_id: int,
    label: str = "", note: str = "", source: str = "manual",
) -> ResumeVersion:
    r = _get_resume(db, user_id, resume_id)
    ver = ResumeVersion(
        resume_id=resume_id,
        version_no=next_version_no(db, resume_id),
        label=label or f"版本 {next_version_no(db, resume_id)}",
        source=source,
        parsed_json=dict(r.parsed_json or {}),
        note=note,
    )
    db.add(ver)
    db.commit()
    db.refresh(ver)
    return ver


def apply_version(db: Session, user_id: str, resume_id: int, version_id: int) -> Resume:
    r = _get_resume(db, user_id, resume_id)
    ver = db.get(ResumeVersion, version_id)
    if not ver or ver.resume_id != resume_id:
        raise NotFoundError("版本不存在")
    r.parsed_json = dict(ver.parsed_json or {})
    db.commit()
    db.refresh(r)
    return r


def diff_versions(current: dict, target: dict) -> list[dict]:
    """target 相对 current 的差异清单（结构化，供前端展示）。"""
    changes: list[dict] = []
    for key in ("name", "phone", "email", "city", "position_intent", "years_experience"):
        if current.get(key) != target.get(key):
            changes.append({
                "field": key, "type": "field",
                "old": current.get(key, ""), "new": target.get(key, ""),
            })
    cs, ts = set(current.get("skills", [])), set(target.get("skills", []))
    for s in ts - cs:
        changes.append({"field": "skills", "type": "add", "value": s})
    for s in cs - ts:
        changes.append({"field": "skills", "type": "remove", "value": s})
    for key in ("work_experience", "projects", "education"):
        c, t = current.get(key, []), target.get(key, [])
        if len(c) != len(t):
            changes.append({"field": key, "type": "count", "old": len(c), "new": len(t)})
    if current.get("summary") != target.get("summary"):
        changes.append({
            "field": "summary", "type": "text",
            "old": (current.get("summary") or "")[:150],
            "new": (target.get("summary") or "")[:150],
        })
    return changes


def _apply_one(parsed: dict, opt: Optimization) -> tuple[bool, str]:
    """把单条优化建议应用进 parsed_json。匹配失败必须跳过（护栏：宁缺勿滥）。"""
    if opt.item_type == "summary":
        parsed["summary"] = opt.optimized_text
        return True, ""
    if opt.item_type == "bullet":
        title, idx = opt.item_ref, ""
        if ":" in opt.item_ref:
            title, _, idx = opt.item_ref.partition(":")
        for key in ("work_experience", "projects", "education"):
            for exp in parsed.get(key, []):
                if title and (title in exp.get("title", "") or title in exp.get("org", "")):
                    bullets: list = exp.get("bullets", [])
                    if idx.isdigit() and int(idx) < len(bullets) and bullets[int(idx)] == opt.original_text:
                        bullets[int(idx)] = opt.optimized_text
                        return True, ""
                    for bi, b in enumerate(bullets):
                        if b == opt.original_text:
                            bullets[bi] = opt.optimized_text
                            return True, ""
        return False, "未找到匹配的经历条目"
    return False, "不支持的条目类型"


def apply_optimizations(
    db: Session, user_id: str, resume_id: int, optimization_ids: list[int],
    label: str = "", note: str = "",
) -> tuple[ResumeVersion, list[dict], list[dict]]:
    """批量应用优化建议 → 创建新版本（source=optimize）。返回 (版本, 应用成功, 跳过)。"""
    r = _get_resume(db, user_id, resume_id)
    parsed = dict(r.parsed_json or {})

    applied: list[dict] = []
    skipped: list[dict] = []
    for oid in optimization_ids:
        opt = db.get(Optimization, oid)
        if not opt or opt.resume_id != resume_id or opt.user_id != user_id:
            skipped.append({"id": oid, "reason": "建议不存在或无权限"})
            continue
        if opt.accepted is False:
            skipped.append({"id": oid, "reason": "该建议已被拒绝"})
            continue
        ok, reason = _apply_one(parsed, opt)
        if ok:
            applied.append({"id": oid, "item_ref": opt.item_ref, "text": opt.optimized_text[:80]})
            opt.accepted = True
        else:
            skipped.append({"id": oid, "item_ref": opt.item_ref, "reason": reason})

    if not applied:
        raise NotFoundError("没有可应用的优化建议（均已跳过）")

    r.parsed_json = parsed
    ver = create_snapshot(db, user_id, resume_id, label=label or "优化版", note=note, source="optimize")
    db.commit()
    db.refresh(ver)
    return ver, applied, skipped
