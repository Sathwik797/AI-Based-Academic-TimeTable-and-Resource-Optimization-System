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
    - On SQLite: acquire the write reservation even after SQLAlchemy autobegin.
    - On PostgreSQL: acquires an advisory transaction lock.
    """
    bind = db.get_bind()
    dialect = bind.dialect.name if bind is not None else "sqlite"

    if dialect == "sqlite":
        connection = db.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            # Acquire a write reservation without changing any rows. A competing
            # stale snapshot fails here instead of allowing stale validation.
            connection.exec_driver_sql("UPDATE constraint_configurations SET id = id WHERE 0")
    elif dialect == "postgresql":
        if not db.in_transaction():
            db.begin()
        db.execute(text("SELECT pg_advisory_xact_lock(918273645)"))

    if not db.new and not db.dirty and not db.deleted:
        db.expire_all()

    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
