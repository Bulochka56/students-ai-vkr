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
    subject_model_path: Path | None = None
    llm_provider: str = "stub"  # stub | llama_cpp | gigachat
    llama_cpp_port: int = Field(default=8080, ge=1, le=65535)
    llama_cpp_model: str = Field(default="qwen2.5-1.5b-instruct", min_length=1)
    llama_cpp_timeout_seconds: float = Field(default=30.0, gt=0, allow_inf_nan=False)
    # Секреты читаются из окружения/.env без префикса NOTES_ и не попадают в логи (SecretStr).
    gigachat_credentials: SecretStr | None = Field(default=None, validation_alias="GIGACHAT_CREDENTIALS")
    gigachat_scope: str = Field(default="GIGACHAT_API_PERS", validation_alias="GIGACHAT_SCOPE")
    gigachat_model: str = Field(default="GigaChat", validation_alias="NOTES_GIGACHAT_MODEL")


def get_settings() -> Settings:
    return Settings()
