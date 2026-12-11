"""Use the application's database URL and connection policy for migrations."""
from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import pool

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.config import resolve_database_url
from backend.database import Base, create_database_engine
from backend import models  # noqa: F401 -- register all tables

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=resolve_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _check_sqlite_integrity(connection):
    if connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("Foreign-key violations found; migration aborted. Restore/review the database.")


def run_migrations_online() -> None:
    connectable = create_database_engine(resolve_database_url(), poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            is_sqlite = connection.dialect.name == "sqlite"
            batch_rebuild = context.get_x_argument(as_dictionary=True).get("sqlite_batch_rebuild") == "1"
            try:
                if is_sqlite:
                    _check_sqlite_integrity(connection)
                    connection.commit()
                    # Existing SQLite batch migrations rebuild referenced tables. Opt in only
                    # on a backed-up, exclusively maintained target; never relax app connections.
                    if batch_rebuild:
                        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                        connection.commit()
                    # Explicit BEGIN makes SQLite DDL and version updates roll back together.
                    connection.exec_driver_sql("BEGIN")
                context.configure(connection=connection, target_metadata=target_metadata)
                with context.begin_transaction():
                    context.run_migrations()
                    if is_sqlite:
                        _check_sqlite_integrity(connection)
                if is_sqlite:
                    connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                if is_sqlite and batch_rebuild:
                    connection.rollback()
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    if connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() != 1:
                        raise RuntimeError("Could not restore migration connection foreign-key enforcement.")
                    connection.commit()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
