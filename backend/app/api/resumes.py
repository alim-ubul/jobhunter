"""F1 简历端点：上传/解析/列表/详情/用户修正/重解析。"""
from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_user_id, quota_guard
from app.core.errors import EmptyResumeError, NotFoundError
from app.db import get_db
from app.llm.client import LLMClient
from app.llm.schemas import ParsedResume
from app.models import Resume
from app.services.resume_parser import ResumeParser
from app.utils.pdf_extractor import extract_pdf_text

router = APIRouter(prefix="/api/resumes", tags=["resumes"])

ALLOWED_EXT = {"pdf", "txt", "md"}
_client: LLMClient | None = None


def _get_client() -> LLMClient:
    global _client
    if _client is None:
        from app.core.config import get_settings

        _client = LLMClient(get_settings())
    return _client


def _resume_out(r: Resume) -> dict:
    return {
        "id": r.id,
        "file_type": r.file_type,
        "raw_text_preview": r.raw_text[:200],
        "parsed": r.parsed_json,
        "parse_model": r.parse_model,
        "prompt_version": r.prompt_version,
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
    }


@router.post("", status_code=201, dependencies=[Depends(quota_guard("parse"))])
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXT:
        from fastapi import HTTPException

        raise HTTPException(422, detail={"code": "UNSUPPORTED_TYPE", "message": "仅支持 pdf/txt/md"})

    content = await file.read()
    if ext == "pdf":
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name
        raw_text = extract_pdf_text(tmp_path) or ""
    else:
        raw_text = content.decode("utf-8", errors="ignore")
    if not raw_text.strip():
        raise EmptyResumeError("未能从文件中提取到文本，请直接粘贴文本内容")

    parser = ResumeParser(_get_client(), db)
    parsed: ParsedResume
    parsed, stat = await parser.parse(user_id, raw_text)

    resume = Resume(
        user_id=user_id,
        file_path="",
        file_type=ext,
        raw_text=raw_text,
        parsed_json=parsed.model_dump(),
        parse_model=stat.model,
        prompt_version=stat.prompt_version,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return {"resume_id": resume.id, "resume": _resume_out(resume), "warnings": stat.warnings}


@router.get("")
def list_resumes(user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    rows = db.query(Resume).filter_by(user_id=user_id).order_by(Resume.created_at.desc()).all()
    return {"resumes": [_resume_out(r) for r in rows]}


@router.get("/{resume_id}")
def get_resume(resume_id: int, user_id: str = Depends(get_user_id), db: Session = Depends(get_db)):
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user_id:
        raise NotFoundError("简历不存在")
    return {"resume": _resume_out(r)}


class UpdateBody(BaseModel):
    parsed: dict  # 用户修正后的整体结构，对应 ParsedResume schema


@router.put("/{resume_id}")
def update_resume(
    resume_id: int, body: UpdateBody,
    user_id: str = Depends(get_user_id), db: Session = Depends(get_db),
):
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user_id:
        raise NotFoundError("简历不存在")
    # 服务端再次过契约校验，防止脏数据入库
    cleaned = ParsedResume(**body.parsed).model_dump()
    r.parsed_json = cleaned
    db.commit()
    db.refresh(r)
    return {"resume": _resume_out(r)}


@router.post("/{resume_id}/reparse", dependencies=[Depends(quota_guard("parse"))])
async def reparse_resume(
    resume_id: int,
    user_id: str = Depends(get_user_id),
    db: Session = Depends(get_db),
):
    r = db.get(Resume, resume_id)
    if not r or r.user_id != user_id:
        raise NotFoundError("简历不存在")
    parser = ResumeParser(_get_client(), db)
    parsed, stat = await parser.parse(user_id, r.raw_text)
    r.parsed_json = parsed.model_dump()
    r.parse_model = stat.model
    r.prompt_version = stat.prompt_version
    db.commit()
    db.refresh(r)
    return {"resume": _resume_out(r), "warnings": stat.warnings}
