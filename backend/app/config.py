"""Настройки сервера. Значения берутся из переменных окружения или файла .env (префикс NOTES_)."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NOTES_", env_file=".env", extra="ignore")

    storage_dir: Path = Path("storage")
    max_upload_mb: int = 15
    max_pages: int = 30
    ocr_engine: str = "stub"
    llm_provider: str = "stub"  # stub | gigachat
    # Секреты читаются из окружения/.env без префикса NOTES_ и не попадают в логи (SecretStr).
    gigachat_credentials: SecretStr | None = Field(default=None, validation_alias="GIGACHAT_CREDENTIALS")
    gigachat_scope: str = Field(default="GIGACHAT_API_PERS", validation_alias="GIGACHAT_SCOPE")
    gigachat_model: str = Field(default="GigaChat", validation_alias="NOTES_GIGACHAT_MODEL")


def get_settings() -> Settings:
    return Settings()
