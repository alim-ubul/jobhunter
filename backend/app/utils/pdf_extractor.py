"""PDF 文本提取：PyMuPDF 优先；失败返回 None 由上层提示用户粘贴文本。"""
from pathlib import Path


def extract_pdf_text(path: str | Path) -> str | None:
    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        text = "\n".join(page.get_text() for page in doc)
        doc.close()
        return text.strip() or None
    except Exception:
        return None
