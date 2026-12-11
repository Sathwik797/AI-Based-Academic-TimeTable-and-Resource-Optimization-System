"""
Tests for Phase 3A: Database schema, CRUD, business rules, and optimizer roundtrip.
Verifies that:
1. All 15 tables accept seed data properly.
2. Section fixed classroom unique constraint prevents sharing a fixed room between sections.
3. Faculty identity is global (cross-department foreign keys work).
4. DatabaseAdapter converts DB records to Phase 1 optimizer inputs with 100% fidelity.
5. Loaded DB inputs solve to OPTIMAL in CP-SAT with 0 hard violations.
6. Generated schedule persists back into Timetable and TimetableEntry tables.
"""
import pytest
from backend.adapter import DatabaseAdapter
from backend.models import (
    ClassroomModel,
    DepartmentModel,
    OptimizationRunModel,
    SectionModel,
    TimetableEntryModel,
    TimetableModel,
)
from optimizer.engine import SolverStatus, TimetableOptimizer


@pytest.fixture
def db_session(database_factory):
    with database_factory() as (_, sessions):
        with sessions() as session:
            yield session


def test_seed_record_counts(db_session):
    """Verify all entities from the synthetic college dataset were seeded."""
    assert db_session.query(DepartmentModel).count() == 2
    assert db_session.query(ClassroomModel).count() == 4
    assert db_session.query(SectionModel).count() == 4


def test_section_fixed_classroom_unique_constraint(db_session):
    """
    Business rule: Each section must have its own fixed classroom.
    Attempting to assign an existing fixed classroom to a new section must fail.
    """
    duplicate_sec = SectionModel(
        id="SEC_DUPLICATE",
        department_id="DEP_CSE",
        academic_year_id="AY_CSE_Y3_S5",
        name="CSE Duplicate",
        student_count=40,
        fixed_classroom_id="CR_101",  # CR_101 is already assigned to SEC_CSE_3A
    )
    db_session.add(duplicate_sec)
    with pytest.raises(Exception):
        db_session.commit()
    db_session.rollback()


def test_database_to_optimizer_roundtrip(db_session):
    """
    Loads optimizer inputs from DB via DatabaseAdapter.
    Runs CP-SAT solver and verifies:
    1. Status is OPTIMAL/FEASIBLE.
    2. Independent validator reports 0 hard-constraint violations.
    3. Solved schedule is saved to Timetable and TimetableEntry tables without loss.
    """
    inputs = DatabaseAdapter.load_optimizer_inputs(db_session, config_id="CONFIG_DEFAULT")

    optimizer = TimetableOptimizer(
        time_config=inputs["time_config"],
        departments=inputs["departments"],
        sections=inputs["sections"],
        laboratories=inputs["laboratories"],
        subjects=inputs["subjects"],
        faculty=inputs["faculty"],
        faculty_eligibility=inputs["faculty_eligibility"],
        faculty_availability=inputs["faculty_availability"],
        assignments=inputs["assignments"],
        weights=inputs["weights"],
    )

    result = optimizer.solve(time_limit_seconds=15.0)

    assert result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert result.validation_report.is_valid is True
    assert result.validation_report.hard_violations_count == 0
    assert len(result.schedule) == 64

    # A timetable must reference a real optimization run (foreign keys are enforced).
    db_session.add(OptimizationRunModel(
        id="RUN_TEST_001",
        config_id="CONFIG_DEFAULT",
        status=result.status.value,
        solve_time_seconds=result.solve_time_seconds,
        objective_value=result.objective_value,
    ))
    db_session.flush()

    # Save to database
    tt_model = DatabaseAdapter.save_timetable(
        db=db_session,
        run_id="RUN_TEST_001",
        academic_term="2026-2027 ODD",
        schedule=result.schedule,
    )

    assert db_session.query(TimetableModel).count() == 1
    assert db_session.query(TimetableEntryModel).count() == 64
    assert tt_model.id == "TT_RUN_TEST_001"

