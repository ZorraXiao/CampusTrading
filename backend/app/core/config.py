from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="forbid",
    )

    # 应用基本配置
    app_name: str = "CampusTrading API"
    app_version: str = "0.1.0"
    app_env: Literal["development", "testing", "production"] = "development"
    debug: bool = False

    # API 版本
    api_v1_prefix: str = "/api/v1"

    # 服务配置
    host: str = "127.0.0.1"
    port: int = 8000

    # 日志配置
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # 跨域配置
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # 数据库配置
    database_url: SecretStr | None = None
    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_pool_recycle: int = 1800
    database_pool_timeout: int = 30
    database_echo: bool = False

    # JWT 认证配置
    jwt_secret_key: SecretStr | None = None
    jwt_access_token_expire_minutes: int = 120


@lru_cache
def get_settings() -> Settings:
    return Settings()
