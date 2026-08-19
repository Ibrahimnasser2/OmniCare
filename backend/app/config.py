"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def _project_root() -> Path:
    # backend/app/config.py -> parents[0]=app, [1]=backend, [2]=project
    return Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_project_root() / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    llm_provider: str = Field(default="mock")
    model_name: str = Field(default="gpt-4o-mini")
    openai_api_key: str = Field(default="")
    groq_api_key: str = Field(default="")
    openai_base_url: str = Field(default="")
    ollama_base_url: str = Field(default="http://localhost:11434/v1")

    backend_url: str = Field(default="http://localhost:8000")
    log_level: str = Field(default="INFO")

    data_dir: str = Field(default="")
    chroma_dir: str = Field(default="")

    @property
    def resolved_data_dir(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir)
        project_data = _project_root() / "data"
        if project_data.exists():
            return project_data
        docker_data = Path("/data")
        if docker_data.exists():
            return docker_data
        return project_data

    @property
    def policy_path(self) -> Path:
        return self.resolved_data_dir / "sample_policy.md"

    @property
    def claims_path(self) -> Path:
        return self.resolved_data_dir / "mock_claims.json"

    @property
    def resolved_chroma_dir(self) -> Path | None:
        if self.chroma_dir:
            return Path(self.chroma_dir)
        return None

    @property
    def provider(self) -> str:
        return (self.llm_provider or "mock").strip().lower()


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:
    """Clear cached settings (used by tests)."""
    get_settings.cache_clear()
