from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str = f"sqlite:///{ROOT / 'faultlens.db'}"
    admin_token: str = ""
    viewer_token: str = ""
    agent_token: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    scheduler_enabled: bool = True
    failure_threshold: int = 2
    recovery_threshold: int = 1
    default_interval_seconds: int = 60
    default_timeout_seconds: float = 3
    default_retries: int = 1
    retention_days: int = 30
    log_level: str = "INFO"

    @field_validator("admin_token", "viewer_token", "agent_token")
    @classmethod
    def strong_token(cls, value: str) -> str:
        if value and len(value) < 16:
            raise ValueError("tokens must be at least 16 characters")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
