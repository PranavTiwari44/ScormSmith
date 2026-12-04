"""Settings, read from environment variables and an optional .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SCORMSMITH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_host: str = "http://localhost:11434"
    llm_model: str = "qwen3.5:9b"
    alt_llm_model: str | None = "qwen3:30b-a3b-instruct-2507-q4_K_M"  # non-thinking variant
    embed_model: str = "nomic-embed-text"
    num_ctx: int = Field(default=32768, ge=2048)
    llm_timeout: float = Field(default=300, gt=0)
    chunk_max_tokens: int = Field(default=600, ge=50)
    chunk_overlap_tokens: int = Field(default=60, ge=0)
    work_dir: Path = Path("work")
    out_dir: Path = Path("out")

    def course_dir(self, course: str) -> Path:
        """Folder that holds every stage's output for one course."""
        return self.work_dir / course


@lru_cache
def get_settings() -> Settings:
    return Settings()
