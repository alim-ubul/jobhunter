"""统一异常与错误码：所有 API 错误必须走这里，响应格式统一为 {code, message, detail}。"""
from fastapi import Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """业务异常基类。"""

    status_code = 400
    code = "ERR_UNKNOWN"

    def __init__(self, message: str = "", detail: dict | None = None):
        self.message = message or self.code
        self.detail = detail or {}


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"


class QuotaExceededError(AppError):
    status_code = 429
    code = "QUOTA_EXCEEDED"


class AIUnavailableError(AppError):
    status_code = 503
    code = "AI_SERVICE_UNAVAILABLE"


class EmptyResumeError(AppError):
    status_code = 422
    code = "EMPTY_RESUME"


class ValidationFailedError(AppError):
    status_code = 422
    code = "VALIDATION_FAILED"


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message, "detail": exc.detail},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    import structlog

    structlog.get_logger().exception("unhandled_error", path=str(request.url.path))
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "message": "服务器内部错误", "detail": {}},
    )
