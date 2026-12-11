"""
Database engine and session management.
Supports both PostgreSQL (production/staging) and SQLite (testing/local fallback).
"""
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.config import resolve_database_url, settings

DATABASE_URL = settings.DATABASE_URL


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    """PRAGMA must run outside a transaction, including Python 3.12+ sqlite drivers."""
    has_autocommit = hasattr(dbapi_connection, "autocommit")
    if has_autocommit:
        previous = dbapi_connection.autocommit
        dbapi_connection.autocommit = True
    try:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute("PRAGMA foreign_keys=ON")
            if cursor.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
                raise RuntimeError("SQLite foreign-key enforcement could not be enabled.")
        finally:
            cursor.close()
    finally:
        if has_autocommit:
            dbapi_connection.autocommit = previous


def create_database_engine(url: str | URL | None = None, **kwargs):
    """Create every application/tool/test engine with the same integrity policy."""
    resolved = resolve_database_url(DATABASE_URL if url is None else url)
    if resolved.get_backend_name() == "sqlite":
        kwargs["connect_args"] = {"check_same_thread": False, **kwargs.get("connect_args", {})}
    result = create_engine(resolved, **kwargs)
    if resolved.get_backend_name() == "sqlite":
        event.listen(result, "connect", _enable_sqlite_foreign_keys)
    return result


engine = create_database_engine(echo=False)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """Dependency for obtaining a database session."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
