"""FastAPI 应用入口：uvicorn app.main:app --reload 启动。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import applications, interview, jobs, match, optimize, resumes, usage, versions
from app.core.config import get_settings
from app.core.errors import AppError, app_error_handler, unhandled_error_handler
from app.core.logging import setup_logging
from app.db import init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    init_db()
    yield


app = FastAPI(
    title="JobHunter Agent API",
    version="0.1.0",
    description="AI 求职全流程智能体（MVP：简历解析 / JD 匹配 / 简历优化 / 求职追踪）",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)

for r in (resumes.router, jobs.router, match.router, optimize.router, applications.router, usage.router, interview.router, versions.router):
    app.include_router(r)


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_mode": settings.llm_mode, "model": settings.deepseek_model}
