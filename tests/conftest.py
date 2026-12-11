"""Disposable databases only: configure the app before any test imports it."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import tempfile

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import sessionmaker

if "backend.database" in sys.modules:
    raise pytest.UsageError("Import tests before the application so database isolation can be installed.")

_original_database_url = os.environ.get("DATABASE_URL")
_bootstrap_directory = tempfile.TemporaryDirectory(prefix="timetable_pytest_")
_bootstrap_root = Path(_bootstrap_directory.name).resolve()
os.environ["DATABASE_URL"] = URL.create(
    "sqlite", database=str(_bootstrap_root / "app.sqlite3")
).render_as_string(hide_password=False)
_allowed_roots = {_bootstrap_root}

from backend.database import Base, create_database_engine, engine, get_db
from backend.main import app
from backend.seed import seed_database
from fastapi.testclient import TestClient


def assert_disposable_database_path(path):
    resolved = Path(path).resolve()
    if not any(resolved.is_relative_to(root) for root in _allowed_roots):
        raise RuntimeError("Tests may access only their owned temporary SQLite databases.")
    return resolved


@event.listens_for(Engine, "before_cursor_execute")
def _guard_test_sqlite_target(connection, cursor, statement, parameters, context, executemany):
    url = connection.engine.url
    if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
        assert_disposable_database_path(url.database)


@pytest.fixture(scope="session", autouse=True)
def _allow_pytest_temporary_root(tmp_path_factory):
    root = tmp_path_factory.getbasetemp().resolve()
    _allowed_roots.add(root)
    yield
    _allowed_roots.discard(root)


@pytest.fixture(scope="session")
def database_factory(tmp_path_factory):
    @contextmanager
    def factory(*, seed=True):
        path = assert_disposable_database_path(tmp_path_factory.mktemp("database") / "test.sqlite3")
        test_engine = create_database_engine(URL.create("sqlite", database=str(path)))
        sessions = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
        try:
            Base.metadata.create_all(test_engine)
            if seed:
                with sessions() as db:
                    seed_database(db=db)
            yield test_engine, sessions
        finally:
            test_engine.dispose()
    return factory


@pytest.fixture(scope="session")
def api_client_factory():
    @contextmanager
    def factory(sessions):
        previous = app.dependency_overrides.copy()

        def override_get_db():
            with sessions() as db:
                try:
                    yield db
                except Exception:
                    db.rollback()
                    raise

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as client:
                yield client
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous)
    return factory


def pytest_unconfigure(config):
    engine.dispose()
    event.remove(Engine, "before_cursor_execute", _guard_test_sqlite_target)
    if _original_database_url is None:
        os.environ.pop("DATABASE_URL", None)
    else:
        os.environ["DATABASE_URL"] = _original_database_url
    _bootstrap_directory.cleanup()
