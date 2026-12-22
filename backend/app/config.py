from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# <repo>/.env, whatever directory the process starts in. Absent inside Docker.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Read from environment variables (and .env when running outside Docker)."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str = "sqlite:///./dev.db"
    redis_url: str = "redis://localhost:6379/0"
    upload_dir: Path = Path("./data/uploads")
    artifact_dir: Path = Path("./data/artifacts")
    max_upload_mb: int = 10
    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:8080"]

    @property
    def checkpoint_url(self) -> str:
        """psycopg wants a plain postgresql:// URL, without SQLAlchemy's +driver suffix."""
        return self.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
