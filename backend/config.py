"""
Application configuration using environment variables.
"""
import os
from pathlib import Path
from pydantic import BaseModel, Field
from sqlalchemy.engine import URL, make_url


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_database_url(value: str | URL | None = None) -> URL:
    """One URL policy for the app, tools, and Alembic; relative files use the project root."""
    if value is None:
        value = os.environ.get("DATABASE_URL")
    if value is None:
        return URL.create("sqlite", database=str(PROJECT_ROOT / "academic_timetable.db"))
    if isinstance(value, str) and not value.strip():
        raise ValueError("DATABASE_URL must not be empty.")
    url = make_url(value)
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        # Explicit SQLite URI filenames have their own query/path semantics.
        if not url.database.startswith("file:"):
            path = Path(url.database).expanduser()
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            url = url.set(database=str(path.resolve()))
    return url


class Settings(BaseModel):
    APP_NAME: str = "AI-Based Academic Timetable System"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = Field(default_factory=lambda: resolve_database_url().render_as_string(hide_password=False))
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-timetable-secret-key-change-in-production")
    AUTH_ENABLED: bool = os.getenv("AUTH_ENABLED", "False").lower() in ("true", "1")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))


settings = Settings()
