"""pytest 全局配置：先设环境变量再导入 app（config 有 lru_cache，必须先行）。"""
import os
import shutil
import sys
from pathlib import Path

# ---- 必须在 import app 之前设置 ----
os.environ["LLM_MODE"] = "mock"
os.environ["DATABASE_URL"] = "sqlite:///./test_jobhunter.db"
os.environ["UPLOAD_DIR"] = "./test_uploads"
os.environ["FREE_QUOTA_PARSE"] = "100"
os.environ["FREE_QUOTA_MATCH"] = "100"
os.environ["FREE_QUOTA_OPTIMIZE"] = "100"

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def client():
    """一次性 TestClient（自动触发 lifespan 建表）。"""
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clean_db():
    """每个测试后清理数据表（先确保表存在，避免未走 lifespan 的测试报错）。"""
    yield
    from app.db import SessionLocal, init_db
    from app import models

    init_db()
    with SessionLocal() as db:
        for table in reversed(models.Base.metadata.sorted_tables):
            db.execute(table.delete())
        db.commit()


@pytest.fixture()
def sample_resume_text() -> str:
    return (FIXTURES / "sample_resume.txt").read_text(encoding="utf-8")


@pytest.fixture()
def sample_jd_text() -> str:
    return (FIXTURES / "sample_jd.txt").read_text(encoding="utf-8")


def cleanup_test_files() -> None:
    for p in (Path(BACKEND_DIR) / "test_jobhunter.db", Path(BACKEND_DIR) / "test_uploads"):
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)


cleanup_test_files()
