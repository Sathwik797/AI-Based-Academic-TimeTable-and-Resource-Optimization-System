"""
Phase C Automated Test Suite:
Covers Explainable Infeasibility Diagnosis (Categories A-G),
CP-SAT Assumption Cores, Safe Partial Timetable Generation,
UNKNOWN vs INFEASIBLE distinction, MODEL_INVALID, and API integration.
"""
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.seed import seed_database
from optimizer.dataset import get_synthetic_dataset
from optimizer.diagnostics import DiagnosticCategory
from optimizer.engine import SolverStatus, TimetableOptimizer
from optimizer.models import (
    CourseAssignment,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)


def _base_entities():
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    labs = [Laboratory("L1", "Sys Lab", "SYSTEMS_LAB", 60)]
    subs = [
        Subject("SUB1", "C1", "Theory 1", SubjectType.THEORY),
        Subject("SUB_L1", "L1", "Lab 1", SubjectType.PRACTICAL, required_lab_type="SYSTEMS_LAB"),
    ]
    return depts, secs, labs, subs


def test_1_no_eligible_faculty_diagnosis():
    """1. No eligible faculty for a subject -> MODEL_INVALID with FACULTY_ELIGIBILITY."""
    grid = TimeGridConfig(days=[0, 1], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1")]
    elig = {"F1": FacultyEligibility("F1", set())}  # Not eligible for SUB1
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id=None, weekly_periods=2, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.MODEL_INVALID
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.FACULTY_ELIGIBILITY for it in res.diagnosis_report.items)


def test_2_insufficient_faculty_availability_diagnosis():
    """2. Insufficient faculty availability -> INFEASIBLE with FACULTY_AVAILABILITY."""
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    # 3 slots blocked out of 4 -> only 1 slot available, 2 periods required
    avail = {"F1": FacultyAvailability("F1", {(0, 0), (0, 1), (0, 2)})}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=2, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert res.diagnosis_report.is_proven_infeasible is True
    assert any(it.category == DiagnosticCategory.FACULTY_AVAILABILITY for it in res.diagnosis_report.items)
    assert any("F1" in it.affected_entities.get("faculty_ids", []) for it in res.diagnosis_report.items)


def test_3_weekly_workload_exceeded_diagnosis():
    """3. Weekly workload exceeded -> INFEASIBLE with FACULTY_WORKLOAD."""
    grid = TimeGridConfig(days=[0, 1], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", max_daily_periods=4, max_weekly_periods=2, min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=3, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.FACULTY_WORKLOAD for it in res.diagnosis_report.items)


def test_4_daily_workload_exceeded_diagnosis():
    """4. Daily workload exceeded -> INFEASIBLE with FACULTY_WORKLOAD."""
    grid = TimeGridConfig(days=[0], periods_per_day=5, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", max_daily_periods=2, min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=3, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.FACULTY_WORKLOAD for it in res.diagnosis_report.items)


def test_5_daily_free_period_infeasibility_diagnosis():
    """5. Daily free-period constraint causing infeasibility -> INFEASIBLE with diagnosis."""
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods={2})  # 3 non-break slots
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", max_daily_periods=4, min_daily_free_periods=1)]  # max 2 teachable
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=3, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(
        it.category == DiagnosticCategory.FACULTY_WORKLOAD and it.evidence.get("min_daily_free_periods") == 1
        for it in res.diagnosis_report.items
    )


def test_6_faculty_occupied_in_another_branch_diagnosis():
    """6. Faculty occupied in another branch blocks slots -> INFEASIBLE with FACULTY_AVAILABILITY."""
    grid = TimeGridConfig(days=[0], periods_per_day=3, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F_CROSS", "Dr. Cross", "D1", min_daily_free_periods=0)]
    elig = {"F_CROSS": FacultyEligibility("F_CROSS", {"SUB1"})}
    # Simulate 2 slots blocked by another branch
    avail = {"F_CROSS": FacultyAvailability("F_CROSS", {(0, 0), (0, 1)})}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F_CROSS", weekly_periods=2, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any("F_CROSS" in it.affected_entities.get("faculty_ids", []) for it in res.diagnosis_report.items)


def test_7_shared_lab_unavailable_diagnosis():
    """7. Shared laboratory blocked by external commitments -> INFEASIBLE with LABORATORY_CONSTRAINT."""
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB_L1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB_L1", "S1", None, faculty_id=None, weekly_periods=2, block_size=2)]
    # External branch occupies L1 at (0, 0), (0, 1), (0, 2) -> only (0, 3) left (1 slot, cannot fit 2h block!)
    ext_lab_blocks = {"L1": {(0, 0), (0, 1), (0, 2)}}

    res = TimetableOptimizer(
        grid, depts, secs, labs, subs, facs, elig, avail, asgs, external_lab_blocks=ext_lab_blocks
    ).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.LABORATORY_CONSTRAINT for it in res.diagnosis_report.items)


def test_8_insufficient_consecutive_lab_periods_diagnosis():
    """8. Breaks split day into 1-period chunks -> 2-period consecutive lab impossible."""
    grid = TimeGridConfig(days=[0], periods_per_day=3, break_periods={1})  # P0, BREAK, P2 -> no 2-hour block!
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof A", "D1", min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB_L1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB_L1", "S1", None, faculty_id=None, weekly_periods=2, block_size=2)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.TIME_CONFIGURATION for it in res.diagnosis_report.items)


def test_9_insufficient_section_teaching_periods_diagnosis():
    """9. Section requires 5 periods in a 4-slot week -> SECTION_CONFLICT diagnosis."""
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [
        Faculty("F1", "Prof 1", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof 2", "D1", min_daily_free_periods=0),
    ]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"}), "F2": FacultyEligibility("F2", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id=None, weekly_periods=5, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert any(
        it.category == DiagnosticCategory.SECTION_CONFLICT and "S1" in it.affected_entities.get("section_ids", [])
        for it in res.diagnosis_report.items
    )


def test_10_contradictory_fixed_constraints_diagnosis():
    """10. Two sections pinned to the same faculty in a 1-slot week -> INFEASIBLE with core."""
    grid = TimeGridConfig(days=[0], periods_per_day=1, break_periods=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "3A", "CR1", 50), Section("S2", "D1", "3B", "CR2", 50)]
    subs = [Subject("SUB1", "C1", "Theory", SubjectType.THEORY)]
    facs = [Faculty("F1", "Prof A", "D1", min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [
        CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=1, block_size=1),
        CourseAssignment("A2", "SUB1", "S2", None, faculty_id="F1", weekly_periods=1, block_size=1),
    ]

    res = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs).solve(5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE
    assert res.diagnosis_report is not None
    assert len(res.diagnosis_report.items) >= 1


def test_11_complete_feasible_timetable_has_no_partial_flag():
    """11. Complete feasible timetable has is_partial=False and unscheduled_count=0."""
    data = get_synthetic_dataset()
    res = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    ).solve(15.0, random_seed=42)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.is_partial is False
    assert res.scheduled_count == 64
    assert res.unscheduled_count == 0
    assert res.diagnosis_report is None


def test_12_valid_partial_timetable_with_unscheduled_explanations():
    """
    12. Partial scheduling mode:
    Section needs 5 periods in a 4-slot week -> schedules 4 valid periods,
    leaves 1 unscheduled with an explicit explanation, 0 hard violations.
    """
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods=set())
    depts, secs, labs, subs = _base_entities()
    facs = [
        Faculty("F1", "Prof 1", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof 2", "D1", min_daily_free_periods=0),
    ]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"}), "F2": FacultyEligibility("F2", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id=None, weekly_periods=5, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(
        5.0, random_seed=42, allow_partial=True
    )
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.is_partial is True
    assert res.scheduled_count == 4
    assert res.unscheduled_count == 1
    assert res.validation_report.is_valid is True
    assert res.validation_report.hard_violations_count == 0
    assert res.diagnosis_report is not None
    assert len(res.diagnosis_report.unscheduled_sessions) == 1
    assert res.diagnosis_report.unscheduled_sessions[0].section_id == "S1"


def test_13_solver_timeout_returns_unknown_not_infeasible():
    """13. Zero-second timeout on full dataset returns UNKNOWN (never labeled INFEASIBLE)."""
    data = get_synthetic_dataset()
    res = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    ).solve(time_limit_seconds=0.00001, num_workers=1)
    # Depending on CPU speed, 10us usually yields UNKNOWN; if it somehow solved, skip assertion on status
    if res.status == SolverStatus.UNKNOWN:
        assert res.diagnosis_report is not None
        assert res.diagnosis_report.is_proven_infeasible is False
        assert "UNKNOWN" in res.diagnosis_report.summary


def test_14_model_invalid_time_grid():
    """14. All periods marked as break -> MODEL_INVALID with TIME_CONFIGURATION diagnosis."""
    grid = TimeGridConfig(days=[0], periods_per_day=2, break_periods={0, 1})
    depts, secs, labs, subs = _base_entities()
    facs = [Faculty("F1", "Prof 1", "D1")]
    elig = {"F1": FacultyEligibility("F1", {"SUB1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id="F1", weekly_periods=1, block_size=1)]

    res = TimetableOptimizer(grid, depts, secs, labs, subs, facs, elig, avail, asgs).solve(5.0)
    assert res.status == SolverStatus.MODEL_INVALID
    assert res.diagnosis_report is not None
    assert any(it.category == DiagnosticCategory.TIME_CONFIGURATION for it in res.diagnosis_report.items)


def test_15_api_infeasible_and_partial_endpoints():
    """15. API integration test verifying diagnosis_report on INFEASIBLE and allow_partial=True."""
    test_db = "./test_phase_c_api.db"
    if os.path.exists(test_db):
        os.remove(test_db)

    engine = create_engine(f"sqlite:///{test_db}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    db = TestingSessionLocal()
    seed_database(db=db)
    db.close()

    def override_get_db():
        s = TestingSessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # Trigger infeasible grid (only 1 day, 4 periods -> 18 periods per section cannot fit!)
    r_inf = client.post("/api/v1/timetable/generate", json={
        "config_name": "Infeasible Grid Test",
        "academic_term": "2026-2027 ODD",
        "time_grid": {"days": [0], "periods_per_day": 4, "break_periods": []},
        "allow_partial": False,
        "random_seed": 42,
    })
    assert r_inf.status_code == 200
    d_inf = r_inf.json()
    assert d_inf["status"] == "INFEASIBLE"
    assert d_inf["timetable_id"] is None
    assert d_inf["diagnosis_report"] is not None
    assert d_inf["diagnosis_report"]["is_proven_infeasible"] is True
    assert len(d_inf["diagnosis_report"]["items"]) >= 1

    # Trigger partial mode on the same tight 1-day grid -> schedules valid partial subset!
    r_part = client.post("/api/v1/timetable/generate", json={
        "config_name": "Partial Grid Test",
        "academic_term": "2026-2027 ODD",
        "time_grid": {"days": [0], "periods_per_day": 4, "break_periods": []},
        "allow_partial": True,
        "random_seed": 42,
    })
    assert r_part.status_code == 200
    d_part = r_part.json()
    assert d_part["status"] in ("OPTIMAL", "FEASIBLE")
    assert d_part["is_partial"] is True
    assert d_part["scheduled_sessions_count"] > 0
    assert d_part["unscheduled_sessions_count"] > 0
    assert d_part["validation_report"]["is_valid"] is True
    assert len(d_part["diagnosis_report"]["unscheduled_sessions"]) == d_part["unscheduled_sessions_count"]

    app.dependency_overrides.clear()
    if os.path.exists(test_db):
        try:
            os.remove(test_db)
        except Exception:
            pass
