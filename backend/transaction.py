"""
Shared database transaction coordinator (P0.4).
Provides serialized write transactions for publication, manual edits,
curriculum bulk application, and scheduling-relevant academic mutations.
"""
from contextlib import contextmanager
from sqlalchemy import text
from sqlalchemy.orm import Session


@contextmanager
def serialized_write_transaction(db: Session):
    """
    Acquires a write lock for the current SQLAlchemy Session.
    - On SQLite: upgrades to BEGIN IMMEDIATE if not already inside a transaction.
    - On PostgreSQL: acquires an advisory transaction lock.
    """
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else "sqlite"

    if dialect == "sqlite":
        if not db.in_transaction():
            db.execute(text("BEGIN IMMEDIATE"))
    elif dialect == "postgresql":
        if not db.in_transaction():
            db.begin()
        db.execute(text("SELECT pg_advisory_xact_lock(918273645)"))

    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
