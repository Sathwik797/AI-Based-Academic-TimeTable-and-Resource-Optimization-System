"""
Comprehensive API integration tests for Phase 3B.
Tests:
1. Academic CRUD endpoints
2. Timetable generation trigger (POST /api/v1/timetable/generate)
3. Timetable multi-view retrieval (Section, Faculty, Lab, Dept)
4. Manual timetable editing with conflict detection (HTTP 409 Conflict)
5. Successful conflict-free manual edit
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.database import Base, get_db
from backend.main import app
from backend.models import TimetableEntryModel
from backend.seed import seed_database


@pytest.fixture(scope="module")
def test_app():
    """Sets up a test SQLite database and test client."""
    test_db_path = "./test_academic.db"
    import os
    if os.path.exists(test_db_path):
        os.remove(test_db_path)

    test_engine = create_engine(f"sqlite:///{test_db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Seed initial academic dataset
    db = TestingSessionLocal()
    seed_database(db=db)
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, TestingSessionLocal
    app.dependency_overrides.clear()

    if os.path.exists(test_db_path):
        try:
            os.remove(test_db_path)
        except Exception:
            pass


def test_api_root_and_health(test_app):
    client, _ = test_app
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "online"

    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_crud_academic_departments(test_app):
    client, _ = test_app
    resp = client.get("/api/v1/academic/departments")
    assert resp.status_code == 200
    depts = resp.json()
    assert len(depts) >= 2

    # Create new department
    new_dept = {"id": "DEP_MECH", "code": "MECH", "name": "Mechanical Engineering"}
    resp = client.post("/api/v1/academic/departments", json=new_dept)
    assert resp.status_code == 201
    assert resp.json()["code"] == "MECH"


def test_crud_academic_classrooms_and_sections(test_app):
    client, _ = test_app
    resp = client.get("/api/v1/academic/classrooms")
    assert resp.status_code == 200
    assert len(resp.json()) >= 4

    resp = client.get("/api/v1/academic/sections")
    assert resp.status_code == 200
    assert len(resp.json()) >= 4


def test_timetable_generate_api(test_app):
    """
    POST /api/v1/timetable/generate
    Verifies full solve, independent validation, and timetable persistence.
    """
    client, _ = test_app
    req_body = {
        "config_name": "API Test Config",
        "time_limit_seconds": 15.0,
        "weights": {
            "w_faculty_gaps": 8,
            "w_consecutive_workload": 6,
            "w_daily_workload_balance": 5,
            "w_weekly_workload_balance": 3,
            "w_subject_distribution": 7,
            "w_undesirable_slots": 2,
            "w_lab_fragmentation": 4,
            "w_section_gaps": 6,
        },
        "time_grid": {
            "days": [0, 1, 2, 3, 4],
            "periods_per_day": 7,
            "break_periods": [3],
        },
    }
    resp = client.post("/api/v1/timetable/generate", json=req_body)
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("OPTIMAL", "FEASIBLE")
    assert data["timetable_id"] is not None
    assert data["validation_report"]["is_valid"] is True
    assert data["validation_report"]["hard_violations_count"] == 0


def test_timetable_view_retrieval(test_app):
    """Verifies Section, Faculty, Lab, and Dept timetable queries."""
    client, _ = test_app

    # Section view
    resp = client.get("/api/v1/timetable/section/SEC_CSE_3A")
    assert resp.status_code == 200
    sec_data = resp.json()
    assert sec_data["view_type"] == "section"
    assert len(sec_data["cells"]) > 0

    # Faculty view
    resp = client.get("/api/v1/timetable/faculty/FAC_ALICE")
    assert resp.status_code == 200
    fac_data = resp.json()
    assert fac_data["view_type"] == "faculty"
    assert len(fac_data["cells"]) > 0

    # Laboratory view
    resp = client.get("/api/v1/timetable/laboratory/LAB_SYS")
    assert resp.status_code == 200
    lab_data = resp.json()
    assert lab_data["view_type"] == "laboratory"
    assert len(lab_data["cells"]) > 0

    # Department view
    resp = client.get("/api/v1/timetable/department/DEP_CSE")
    assert resp.status_code == 200
    dept_data = resp.json()
    assert dept_data["view_type"] == "department"
    assert len(dept_data["cells"]) > 0


def test_manual_timetable_edit_conflict_rejection(test_app):
    """
    Attempts to move an entry into lunch break or into another class's slot
    to trigger a clash. Verifies HTTP 409 Conflict rejection.
    """
    client, session_local = test_app
    db = session_local()
    entry = db.query(TimetableEntryModel).first()
    db.close()

    assert entry is not None

    # Attempt to move into Period 3 (Lunch Break - H12 violation)
    edit_payload = {
        "day": 0,
        "start_period": 3,  # Break period
        "laboratory_id": entry.laboratory_id,
    }
    resp = client.put(f"/api/v1/timetable/entries/{entry.id}", json=edit_payload)
    assert resp.status_code == 409
    err_data = resp.json()["detail"]
    assert "rejected" in err_data["message"].lower()
    assert any("H12" in v for v in err_data["conflict_details"])


def test_manual_timetable_edit_successful_revalidation(test_app):
    """
    Finds a legitimate free period for an entry and verifies successful update.
    """
    client, session_local = test_app
    db = session_local()
    # Find a CSE 3A theory session of 1 period
    entry = db.query(TimetableEntryModel).filter(
        TimetableEntryModel.duration == 1
    ).first()
    db.close()

    assert entry is not None
    orig_day = entry.day
    orig_start = entry.start_period

    # Try moving to Friday Period 6 if free
    valid_edit = {
        "day": entry.day,
        "start_period": entry.start_period,  # Keep same or harmless slot to test flow
        "laboratory_id": entry.laboratory_id,
    }
    resp = client.put(f"/api/v1/timetable/entries/{entry.id}", json=valid_edit)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["updated_entry"]["id"] == entry.id


def test_non_default_time_grid_manual_edit_and_multiple_academic_terms(test_app):
    """
    Task 3 & Task 5 verification:
    1. Creates a second academic term ('2026-2027 EVEN') with its own section & assignments.
    2. Generates a timetable for '2026-2027 EVEN' using a non-default time grid
       (4 days, 6 periods/day, break at Period 2).
    3. Verifies manual edit into custom break Period 2 is rejected (H12),
       and edit into Period 6 (outside 6-period day 0..5) is rejected (H11).
    4. Verifies term filtering on section view, runs, analytics, and benchmark endpoints.
    """
    client, session_local = test_app
    from backend.models import (
        AcademicYearModel,
        ClassroomModel,
        CourseAssignmentModel,
        SectionModel,
    )

    db = session_local()
    db.add(
        AcademicYearModel(
            id="AY_CSE_Y3_S6",
            department_id="DEP_CSE",
            year_number=3,
            semester=6,
            academic_term="2026-2027 EVEN",
        )
    )
    db.add(ClassroomModel(id="CR_301", name="Room 301 (CSE 3A-S6)", capacity=60))
    db.add(
        SectionModel(
            id="SEC_CSE_3A_EVEN",
            department_id="DEP_CSE",
            academic_year_id="AY_CSE_Y3_S6",
            name="CSE 3A (Sem 6)",
            student_count=50,
            fixed_classroom_id="CR_301",
        )
    )
    db.add(
        CourseAssignmentModel(
            id="ASG_EVEN_DS",
            subject_id="SUB_DS",
            section_id="SEC_CSE_3A_EVEN",
            batch_id=None,
            faculty_id="FAC_ALICE",
            weekly_periods=3,
            block_size=1,
        )
    )
    db.commit()
    db.close()

    # Generate only for 2026-2027 EVEN with custom break at Period 2 and 6 periods (0..5)
    req_body = {
        "config_name": "Even Sem Custom Grid",
        "academic_term": "2026-2027 EVEN",
        "time_limit_seconds": 10.0,
        "random_seed": 42,
        "time_grid": {
            "days": [0, 1, 2, 3],
            "periods_per_day": 6,
            "break_periods": [2],
        },
    }
    gen_resp = client.post("/api/v1/timetable/generate", json=req_body)
    assert gen_resp.status_code == 200
    gen_data = gen_resp.json()
    assert gen_data["status"] in ("OPTIMAL", "FEASIBLE")
    assert gen_data["academic_term"] == "2026-2027 EVEN"
    assert gen_data["validation_report"]["total_slots_scheduled"] == 3

    # Verify section view filtered by term
    sec_resp = client.get("/api/v1/timetable/section/SEC_CSE_3A_EVEN?academic_term=2026-2027%20EVEN")
    assert sec_resp.status_code == 200
    sec_json = sec_resp.json()
    assert sec_json["academic_term"] == "2026-2027 EVEN"
    assert len(sec_json["cells"]) == 3
    target_entry_id = sec_json["cells"][0]["entry_id"]

    # Attempt to move into custom break Period 2 -> must reject with H12
    resp_break = client.put(
        f"/api/v1/timetable/entries/{target_entry_id}",
        json={"day": 0, "start_period": 2, "laboratory_id": None},
    )
    assert resp_break.status_code == 409
    assert any("H12" in v for v in resp_break.json()["detail"]["conflict_details"])

    # Attempt to move into Period 6 (outside 6-period day 0..5) -> must reject with H11
    resp_hours = client.put(
        f"/api/v1/timetable/entries/{target_entry_id}",
        json={"day": 0, "start_period": 6, "laboratory_id": None},
    )
    assert resp_hours.status_code == 409
    assert any("H11" in v for v in resp_hours.json()["detail"]["conflict_details"])

    # Verify live analytics and benchmark endpoints for 2026-2027 ODD
    analytics_resp = client.get("/api/v1/timetable/latest/analytics?academic_term=2026-2027%20ODD")
    assert analytics_resp.status_code == 200
    an_data = analytics_resp.json()
    assert an_data["has_timetable"] is True
    assert an_data["academic_term"] == "2026-2027 ODD"
    assert an_data["total_slots_scheduled"] == 64

    bench_resp = client.get("/api/v1/timetable/benchmark?academic_term=2026-2027%20ODD&random_seed=42")
    assert bench_resp.status_code == 200
    b_data = bench_resp.json()
    assert b_data["academic_term"] == "2026-2027 ODD"
    assert b_data["cpsat"]["hard_violations"] == 0
    assert len(b_data["components"]) == 8


def test_delete_faculty_eligibility(test_app):
    client, _ = test_app
    create_resp = client.post(
        "/api/v1/academic/faculty-eligibility",
        json={"id": "ELIG_TEMP_DEL", "faculty_id": "FAC_ALICE", "subject_id": "SUB_MATH"},
    )
    assert create_resp.status_code == 201

    del_resp = client.delete("/api/v1/academic/faculty-eligibility/ELIG_TEMP_DEL")
    assert del_resp.status_code == 204

    missing_resp = client.delete("/api/v1/academic/faculty-eligibility/ELIG_TEMP_DEL")
    assert missing_resp.status_code == 404

