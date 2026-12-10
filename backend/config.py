"""
Application configuration using environment variables.
"""
import os
from pydantic import BaseModel


class Settings(BaseModel):
    APP_NAME: str = "AI-Based Academic Timetable System"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./academic_timetable.db")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1")


settings = Settings()

