from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    database_url: str = 'postgresql+psycopg://investigator:local-only@localhost:5432/investigator'
    storage_dir: str = './data/evidence'
    provider: str = 'openai'
    app_instance: str = 'local'
    enable_fake_provider: bool = False
    openai_api_key: str = ''
    openai_model: str = 'gpt-4.1-mini'
    model_timeout_seconds: int = Field(45, ge=1, le=120)
    model_output_tokens: int = Field(6000, ge=1000, le=16000)
    max_file_bytes: int = Field(5_242_880, ge=1)
    max_files: int = Field(20, ge=1)
    max_records: int = Field(20000, ge=1)
    retrieval_limit: int = Field(60, ge=1, le=200)
    context_chars: int = Field(60000, ge=1000, le=200000)
    run_timeout_seconds: int = Field(600, ge=30)
    evidence_wait_seconds: int = Field(180, ge=1)
    lease_seconds: int = Field(90, ge=6)
    max_job_attempts: int = Field(3, ge=1)
    cors_origins: str = 'http://localhost:5173,http://127.0.0.1:5173'
    default_timezone: str | None = None


@lru_cache
def settings():
    return Settings()
