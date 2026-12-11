"""P0.2 database safety, connection policy, migration, and deletion regressions."""
from argparse import Namespace
from contextlib import ExitStack, closing
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest
from alembic import command, context
from alembic.config import Config
from sqlalchemy import event, inspect, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.config import PROJECT_ROOT, resolve_database_url
from backend.database import Base, create_database_engine
from backend.models import (
    DepartmentModel, FacultyModel, FacultyEligibilityModel, FacultyAvailabilityModel,
    CourseAssignmentModel, OptimizationRunModel, TimetableModel, TimetableEntryModel,
)
from backend.seed import seed_database
from conftest import assert_disposable_database_path


def sqlite_url(path):
    return URL.create("sqlite", database=str(assert_disposable_database_path(path)))


def snapshot(connection):
    """Compare all rows, not just counts, when checking rollback/preservation."""
    tables = inspect(connection).get_table_names()
    return {
        table: sorted(repr(tuple(row)) for row in connection.execute(text(f'SELECT * FROM "{table}"')))
        for table in tables
    }


def migration_config(monkeypatch, path, *, batch=False, output=None):
    monkeypatch.setenv("DATABASE_URL", sqlite_url(path).render_as_string(hide_password=False))
    config = Config(str(PROJECT_ROOT / "alembic.ini"), output_buffer=output)
    config.cmd_opts = Namespace(x=["sqlite_batch_rebuild=1"] if batch else [])
    return config


def test_sqlite_connections_enforce_foreign_keys_after_pool_recreation(tmp_path):
    engine = create_database_engine(sqlite_url(tmp_path / "pool.sqlite3"))
    try:
        for cycle in range(2):
            with ExitStack() as stack:
                connections = [stack.enter_context(engine.connect()) for _ in range(3)]
                assert len({id(c.connection.driver_connection) for c in connections}) == 3
                for connection in connections:
                    assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            engine.dispose()
    finally:
        engine.dispose()


def test_raw_and_orm_invalid_foreign_keys_roll_back(database_factory):
    with database_factory() as (engine, sessions):
        with engine.connect() as connection:
            before = snapshot(connection)
            with pytest.raises(IntegrityError):
                connection.execute(text("INSERT INTO faculty(id,name,email,department_id,min_daily_free_periods) VALUES ('BAD','Bad','bad@example.test','MISSING',1)"))
            connection.rollback()
            assert snapshot(connection) == before
        with sessions() as db:
            db.add(FacultyModel(id="BAD", name="Bad", email="bad@example.test", department_id="MISSING"))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
            assert db.query(FacultyModel).filter_by(id="BAD").first() is None
            db.add(DepartmentModel(id="NEW", code="NEW", name="Recovered transaction"))
            db.commit()
            assert db.query(DepartmentModel).filter_by(id="NEW").one()


def test_default_and_relative_database_paths_ignore_working_directory(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    assert Path(resolve_database_url().database) == PROJECT_ROOT / "academic_timetable.db"
    assert Path(resolve_database_url("sqlite:///relative.sqlite3").database) == PROJECT_ROOT / "relative.sqlite3"
    assert resolve_database_url("sqlite:///:memory:").database == ":memory:"
    with pytest.raises(ValueError, match="must not be empty"):
        resolve_database_url("")


def test_test_target_guard_rejects_live_and_non_owned_paths(tmp_path):
    assert assert_disposable_database_path(tmp_path / "allowed.sqlite3")
    with pytest.raises(RuntimeError, match="owned temporary"):
        assert_disposable_database_path(PROJECT_ROOT / "academic_timetable.db")
    with pytest.raises(RuntimeError, match="owned temporary"):
        assert_disposable_database_path(tmp_path / ".." / ".." / ".." / "unowned.sqlite3")


def test_application_default_is_redirected_before_test_imports():
    from backend.database import engine
    assert_disposable_database_path(engine.url.database)
    assert Path(engine.url.database) != PROJECT_ROOT / "academic_timetable.db"


def test_seed_refuses_nonempty_database_without_changing_rows(database_factory):
    with database_factory() as (engine, sessions):
        with engine.connect() as connection:
            before = snapshot(connection)
        with sessions() as db:
            with pytest.raises(RuntimeError, match="non-empty"):
                seed_database(db)
            assert db.query(DepartmentModel).count() == 2
        with engine.connect() as connection:
            assert snapshot(connection) == before


def test_ordinary_seed_entrypoint_cannot_reset_existing_database(database_factory, monkeypatch):
    import backend.seed as seed_module
    with database_factory() as (engine, sessions):
        monkeypatch.setattr(seed_module, "SessionLocal", sessions)
        with engine.connect() as connection:
            before = snapshot(connection)
        with pytest.raises(RuntimeError, match="non-empty"):
            seed_module.seed_database()
        with engine.connect() as connection:
            assert snapshot(connection) == before


def test_seed_requires_schema_and_does_not_create_or_reset_it(tmp_path):
    engine = create_database_engine(sqlite_url(tmp_path / "empty.sqlite3"))
    try:
        with Session(engine) as db:
            with pytest.raises(RuntimeError, match="schema is missing"):
                seed_database(db)
        assert inspect(engine).get_table_names() == []
    finally:
        engine.dispose()


def test_seed_failure_rolls_back_all_inserted_records(database_factory):
    def fail_insert(*args):
        raise RuntimeError("injected seed failure")
    with database_factory(seed=False) as (engine, sessions):
        event.listen(FacultyModel, "before_insert", fail_insert)
        try:
            with sessions() as db:
                with pytest.raises(RuntimeError, match="injected seed failure"):
                    seed_database(db)
        finally:
            event.remove(FacultyModel, "before_insert", fail_insert)
        with engine.connect() as connection:
            assert all(not rows for rows in snapshot(connection).values())
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []


def test_api_existing_dependency_deletion_guards(database_factory, api_client_factory):
    with database_factory() as (engine, sessions):
        with engine.connect() as connection:
            before = snapshot(connection)
        with api_client_factory(sessions) as client:
            for path in ["departments/DEP_CSE", "academic-years/AY_CSE_Y3_S5", "classrooms/CR_101", "sections/SEC_CSE_3A", "subjects/SUB_MATH", "faculty/FAC_GRACE"]:
                assert client.delete("/api/v1/academic/" + path).status_code == 409
        with engine.connect() as connection:
            assert snapshot(connection) == before


def test_orm_parent_delete_cannot_erase_linked_academic_records(database_factory):
    with database_factory() as (engine, sessions):
        with engine.connect() as connection:
            before = snapshot(connection)
        with sessions() as db:
            db.delete(db.get(DepartmentModel, "DEP_CSE"))
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
        with engine.connect() as connection:
            assert snapshot(connection) == before


def test_api_foreign_key_failure_returns_conflict_and_recovers(database_factory, api_client_factory):
    with database_factory() as (engine, sessions):
        with engine.connect() as connection:
            before = snapshot(connection)
        with api_client_factory(sessions) as client:
            response = client.put("/api/v1/academic/sections/SEC_CSE_3A", json={"department_id": "MISSING"})
            assert response.status_code == 409
            assert "Database constraint conflict" in response.json()["detail"]
            assert "INSERT" not in response.text and "UPDATE" not in response.text
            assert client.get("/api/v1/academic/sections").status_code == 200
        with engine.connect() as connection:
            assert snapshot(connection) == before


def test_unused_faculty_delete_keeps_intended_child_cleanup(database_factory, api_client_factory):
    with database_factory() as (engine, sessions):
        with sessions() as db:
            db.add(FacultyModel(id="TEMP", name="Temporary", email="temporary@example.test", department_id="DEP_CSE"))
            db.flush()
            db.add_all([
                FacultyEligibilityModel(id="TEMP_E", faculty_id="TEMP", subject_id="SUB_MATH"),
                FacultyAvailabilityModel(id="TEMP_A", faculty_id="TEMP", day=0, period=0, is_available=False),
            ])
            db.commit()
        with api_client_factory(sessions) as client:
            assert client.delete("/api/v1/academic/faculty/TEMP").status_code == 204
        with sessions() as db:
            assert db.get(FacultyModel, "TEMP") is None
            assert db.get(FacultyEligibilityModel, "TEMP_E") is None
            assert db.get(FacultyAvailabilityModel, "TEMP_A") is None


def test_published_entry_dependencies_survive_deletion_attempts(database_factory, api_client_factory):
    with database_factory() as (engine, sessions):
        with sessions() as db:
            assignment = db.get(CourseAssignmentModel, "ASG_CSE3A_MTH")
            db.add(OptimizationRunModel(id="RUN_TEST", config_id="CONFIG_DEFAULT", status="FEASIBLE", solve_time_seconds=0))
            db.flush()
            db.add(TimetableModel(id="TT_TEST", run_id="RUN_TEST", academic_term="2026-2027 ODD", is_published=True))
            db.flush()
            db.add(TimetableEntryModel(id="ENTRY_TEST", timetable_id="TT_TEST", assignment_id=assignment.id, faculty_id=assignment.faculty_id, session_index=1, day=0, start_period=0, duration=1, classroom_id="CR_101"))
            db.commit()
        with engine.connect() as connection:
            before = snapshot(connection)
        with api_client_factory(sessions) as client:
            assert client.delete("/api/v1/academic/course-assignments/ASG_CSE3A_MTH").status_code == 409
        with engine.connect() as connection:
            for query in ["DELETE FROM timetables WHERE id='TT_TEST'", "DELETE FROM optimization_runs WHERE id='RUN_TEST'", "DELETE FROM course_assignments WHERE id='ASG_CSE3A_MTH'"]:
                with pytest.raises(IntegrityError):
                    connection.execute(text(query))
                connection.rollback()
            assert snapshot(connection) == before


def test_alembic_and_application_target_agree_with_percent_path(monkeypatch, tmp_path):
    path = tmp_path / "target 100%.sqlite3"
    config = migration_config(monkeypatch, path)
    # A stale INI setting must never override the application's environment configuration.
    decoy = tmp_path / "wrong.sqlite3"
    config.set_main_option("sqlalchemy.url", sqlite_url(decoy).render_as_string(hide_password=False))
    monkeypatch.chdir(tmp_path)
    command.upgrade(config, "head")
    engine = create_database_engine(resolve_database_url())
    try:
        with engine.connect() as connection:
            assert Path(connection.exec_driver_sql("PRAGMA database_list").fetchone()[2]).resolve() == path
            assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "a1b2c3d4e5f6"
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            for table in Base.metadata.sorted_tables:
                assert {c.name for c in table.columns} == {c["name"] for c in inspect(connection).get_columns(table.name)}
        assert not decoy.exists()
        # A new application process, started outside the repo, must resolve the same target.
        env = {**os.environ, "PYTHONPATH": str(PROJECT_ROOT)}
        result = subprocess.run([sys.executable, "-B", "-c", "from backend.database import engine; print(engine.url.database)"], env=env, cwd=tmp_path, capture_output=True, text=True, check=True)
        assert Path(result.stdout.strip()).resolve() == path
    finally:
        engine.dispose()


@pytest.mark.parametrize("dialect", ["sqlite", "postgresql"])
def test_offline_alembic_uses_same_resolver_without_connecting(monkeypatch, tmp_path, dialect):
    output = io.StringIO()
    config = migration_config(monkeypatch, tmp_path / "offline.sqlite3", output=output)
    if dialect == "postgresql":
        monkeypatch.setenv("DATABASE_URL", "postgresql://example:encoded%25password@localhost/disposable")
    expected = resolve_database_url()
    original = context.configure
    seen = []
    def capture(**kwargs):
        seen.append(kwargs["url"])
        return original(**kwargs)
    with patch.object(context, "configure", side_effect=capture):
        command.upgrade(config, "570d3d51b938", sql=True)
    assert seen == [expected]
    assert "CREATE TABLE" in output.getvalue()
    assert not (tmp_path / "offline.sqlite3").exists()


def populate_legacy_rows(path):
    # Old schema fixture populated through enforced SQL; no application/live connection.
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.executescript("""
        INSERT INTO departments VALUES ('D','D','Department');
        INSERT INTO classrooms VALUES ('R','Room',50);
        INSERT INTO academic_years VALUES ('Y','D',1,1,'TERM');
        INSERT INTO sections VALUES ('S','D','Y','Section',40,'R');
        INSERT INTO subjects VALUES ('SUB','SUB','Subject','THEORY',NULL);
        INSERT INTO faculty VALUES ('F','Faculty','f@example.test','D');
        INSERT INTO course_assignments VALUES ('A','SUB','S',NULL,'F',1,1);
        INSERT INTO constraint_configurations VALUES ('C','Config','{}','{}','2026-01-01');
        INSERT INTO optimization_runs VALUES ('RUN','C','FEASIBLE',0,NULL,NULL,'2026-01-01');
        INSERT INTO timetables VALUES ('TT','RUN','TERM',1,'2026-01-01');
        INSERT INTO timetable_entries VALUES ('E','TT','A',1,0,0,1,'R',NULL);
        """)


def test_populated_legacy_batch_migration_requires_opt_in_and_preserves_data(monkeypatch, tmp_path):
    path = tmp_path / "legacy.sqlite3"
    config = migration_config(monkeypatch, path)
    command.upgrade(config, "570d3d51b938")
    populate_legacy_rows(path)
    engine = create_database_engine(sqlite_url(path))
    try:
        with engine.connect() as connection:
            before = snapshot(connection)
        with pytest.raises(IntegrityError):
            command.upgrade(config, "head")
        with engine.connect() as connection:
            assert snapshot(connection) == before
        config.cmd_opts = Namespace(x=["sqlite_batch_rebuild=1"])
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.execute(text("SELECT faculty_id FROM timetable_entries WHERE id='E'")).scalar_one() == "F"
            assert connection.execute(text("SELECT is_published FROM timetables WHERE id='TT'")).scalar_one() == 1
            assert connection.execute(text("SELECT assignment_id,day,start_period,duration,classroom_id FROM timetable_entries")).one() == ("A", 0, 0, 1, "R")
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert connection.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
    finally:
        engine.dispose()


def test_migration_refuses_preexisting_orphans_without_changing_database(monkeypatch, tmp_path):
    path = tmp_path / "orphan.sqlite3"
    config = migration_config(monkeypatch, path, batch=True)
    command.upgrade(config, "570d3d51b938")
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("INSERT INTO faculty VALUES ('BAD','Bad','bad@example.test','MISSING')")
    engine = create_database_engine(sqlite_url(path))
    try:
        with engine.connect() as connection:
            before = snapshot(connection)
        with pytest.raises(RuntimeError, match="Foreign-key violations"):
            command.upgrade(config, "head")
        with engine.connect() as connection:
            assert snapshot(connection) == before
    finally:
        engine.dispose()


def test_sqlite_backup_restore_preserves_all_records(database_factory, tmp_path):
    with database_factory() as (engine, sessions):
        source_path = Path(engine.url.database)
        backup_path = tmp_path / "backup.sqlite3"
        restored_path = tmp_path / "restored.sqlite3"
        with closing(sqlite3.connect(source_path.as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(backup_path)) as backup:
                source.backup(backup)
        with closing(sqlite3.connect(backup_path.as_uri() + "?mode=ro", uri=True)) as backup:
            with closing(sqlite3.connect(restored_path)) as restored:
                backup.backup(restored)
        restored_engine = create_database_engine(sqlite_url(restored_path))
        try:
            with engine.connect() as original, restored_engine.connect() as restored:
                assert snapshot(restored) == snapshot(original)
                assert restored.exec_driver_sql("PRAGMA integrity_check").scalar_one() == "ok"
                assert restored.exec_driver_sql("PRAGMA foreign_key_check").fetchall() == []
        finally:
            restored_engine.dispose()


@pytest.mark.skipif(not os.environ.get("P0_TEST_POSTGRES_URL"), reason="No disposable PostgreSQL database configured (P0_TEST_POSTGRES_URL).")
def test_postgresql_migrations_and_fk_enforcement(monkeypatch):
    url = resolve_database_url(os.environ["P0_TEST_POSTGRES_URL"])
    assert url.get_backend_name() == "postgresql"
    engine = create_database_engine(url)
    try:
        assert inspect(engine).get_table_names() == [], "PostgreSQL test target must be an empty disposable database."
        monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
        command.upgrade(Config(str(PROJECT_ROOT / "alembic.ini")), "head")
        with engine.connect() as connection:
            with pytest.raises(IntegrityError):
                connection.execute(text("INSERT INTO faculty(id,name,email,department_id,min_daily_free_periods) VALUES ('BAD','Bad','bad@example.test','MISSING',1)"))
            connection.rollback()
    finally:
        engine.dispose()
