"""全局配置：所有环境变量集中于此，禁止在业务代码中散落读取 os.environ。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # LLM
    llm_mode: str = "mock"  # mock | real
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"

    # 服务
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173"

    # 存储
    database_url: str = "sqlite:///./jobhunter.db"
    upload_dir: str = "./uploads"

    # 免费额度（每日，按功能）
    free_quota_parse: int = 5
    free_quota_match: int = 10
    free_quota_optimize: int = 3
    free_quota_interview: int = 5

    # 推理参数
    llm_timeout: float = 60.0
    llm_max_retries: int = 2
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def quota_for(self, feature: str) -> int:
        return getattr(self, f"free_quota_{feature}", 0)


@lru_cache
def get_settings() -> Settings:
    return Settings()
