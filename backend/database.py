"""
Database engine and session management.
Supports both PostgreSQL (production/staging) and SQLite (testing/local fallback).
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Configurable Database URL: defaults to PostgreSQL, falls back to local SQLite if not configured
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./academic_timetable.db"
)

# SQLite-specific arguments for multithreading
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency for obtaining a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

