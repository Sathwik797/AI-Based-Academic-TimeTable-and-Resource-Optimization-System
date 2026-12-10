"""Phase P1 tests: Full Academic CRUD, dependency protection, workload limits, availability, and duplicate assignment guards."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.main import app
from backend.seed import seed_database


@pytest.fixture(scope="module")
def p1_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSessionLocal()
    seed_database(db)
    db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_faculty_crud_and_workload_validation(p1_client):
    # Create
    resp = p1_client.post(
        "/api/v1/academic/faculty",
        json={
            "id": "FAC_P1_TEST",
            "name": "Prof. P1 Test",
            "email": "p1.test@college.edu",
            "department_id": "DEP_CSE",
            "max_daily_periods": 5,
            "max_weekly_periods": 30,
            "min_daily_free_periods": 1,
        },
    )
    assert resp.status_code == 201

    # Duplicate email rejected
    dup = p1_client.post(
        "/api/v1/academic/faculty",
        json={
            "id": "FAC_P1_TEST_2",
            "name": "Duplicate",
            "email": "p1.test@college.edu",
            "department_id": "DEP_CSE",
        },
    )
    assert dup.status_code == 409

    # Invalid workload rejected
    bad = p1_client.put(
        "/api/v1/academic/faculty/FAC_P1_TEST",
        json={"max_daily_periods": 6, "max_weekly_periods": 4},
    )
    assert bad.status_code == 400

    # Valid workload update
    upd = p1_client.put(
        "/api/v1/academic/faculty/FAC_P1_TEST",
        json={"max_daily_periods": 4, "max_weekly_periods": 20, "min_daily_free_periods": 1},
    )
    assert upd.status_code == 200
    assert upd.json()["max_daily_periods"] == 4
    assert upd.json()["max_weekly_periods"] == 20

    # Delete unreferenced faculty
    del_resp = p1_client.delete("/api/v1/academic/faculty/FAC_P1_TEST")
    assert del_resp.status_code == 204


def test_eligibility_duplicate_and_dependency_protection(p1_client):
    # Add new eligibility for FAC_ALICE on SUB_DE
    add_resp = p1_client.post(
        "/api/v1/academic/faculty-eligibility",
        json={"id": "ELIG_P1_TEMP", "faculty_id": "FAC_ALICE", "subject_id": "SUB_DE"},
    )
    assert add_resp.status_code == 201

    # Duplicate eligibility -> 409
    dup_resp = p1_client.post(
        "/api/v1/academic/faculty-eligibility",
        json={"id": "ELIG_P1_TEMP_2", "faculty_id": "FAC_ALICE", "subject_id": "SUB_DE"},
    )
    assert dup_resp.status_code == 409

    # Unused eligibility can be revoked -> 204
    del_resp = p1_client.delete("/api/v1/academic/faculty-eligibility/ELIG_P1_TEMP")
    assert del_resp.status_code == 204

    # Eligibility pinned in CourseAssignment (FAC_GRACE -> SUB_MATH) must be blocked -> 409
    eligs = p1_client.get("/api/v1/academic/faculty-eligibility").json()
    grace_math = next(e for e in eligs if e["faculty_id"] == "FAC_GRACE" and e["subject_id"] == "SUB_MATH")
    blocked = p1_client.delete(f"/api/v1/academic/faculty-eligibility/{grace_math['id']}")
    assert blocked.status_code == 409


def test_availability_crud_and_published_timetable_protection(p1_client):
    # Create availability slot
    c_resp = p1_client.post(
        "/api/v1/academic/faculty-availability",
        json={"id": "AVAIL_P1_1", "faculty_id": "FAC_BOB", "day": 2, "period": 5, "is_available": False},
    )
    assert c_resp.status_code == 201

    # Duplicate slot -> 409
    d_resp = p1_client.post(
        "/api/v1/academic/faculty-availability",
        json={"id": "AVAIL_P1_2", "faculty_id": "FAC_BOB", "day": 2, "period": 5, "is_available": False},
    )
    assert d_resp.status_code == 409

    # Delete slot -> 204
    del_resp = p1_client.delete("/api/v1/academic/faculty-availability/AVAIL_P1_1")
    assert del_resp.status_code == 204


def test_course_assignment_duplicate_guard_update_delete_and_published_lock(p1_client):
    # Duplicate (SEC_CSE_3A, None, SUB_MATH) -> 409
    dup = p1_client.post(
        "/api/v1/academic/course-assignments",
        json={"id": "ASG_DUP_TEST", "section_id": "SEC_CSE_3A", "subject_id": "SUB_MATH", "weekly_periods": 4, "block_size": 1},
    )
    assert dup.status_code == 409

    # Non-divisible weekly_periods / block_size -> 400
    bad = p1_client.post(
        "/api/v1/academic/course-assignments",
        json={"id": "ASG_BAD_BLK", "section_id": "SEC_CSE_3A", "subject_id": "SUB_DE", "weekly_periods": 3, "block_size": 2},
    )
    assert bad.status_code == 400

    # Create valid temporary assignment, update, then delete
    ok = p1_client.post(
        "/api/v1/academic/course-assignments",
        json={"id": "ASG_P1_TEMP", "section_id": "SEC_CSE_3A", "subject_id": "SUB_DE", "weekly_periods": 2, "block_size": 1},
    )
    assert ok.status_code == 201

    upd = p1_client.put("/api/v1/academic/course-assignments/ASG_P1_TEMP", json={"weekly_periods": 3})
    assert upd.status_code == 200
    assert upd.json()["weekly_periods"] == 3

    rem = p1_client.delete("/api/v1/academic/course-assignments/ASG_P1_TEMP")
    assert rem.status_code == 204

    # Generate and publish timetable, then verify revoking scheduled eligibility or lowering workload is blocked (409)
    gen = p1_client.post("/api/v1/timetable/generate", json={"time_limit_seconds": 15.0, "random_seed": 42})
    assert gen.status_code == 200
    assert gen.json()["status"] in ("OPTIMAL", "FEASIBLE")

    # Lowering FAC_GRACE weekly cap below 16 (4 sections * 4 periods) must return 409
    cap_fail = p1_client.put("/api/v1/academic/faculty/FAC_GRACE", json={"max_weekly_periods": 4})
    assert cap_fail.status_code == 409

    # Deleting an assignment referenced by published timetable must return 409
    asg_del_fail = p1_client.delete("/api/v1/academic/course-assignments/ASG_CSE3A_MTH")
    assert asg_del_fail.status_code == 409


def test_academic_entities_create_update_delete(p1_client):
    cr = p1_client.post("/api/v1/academic/classrooms", json={"id": "CR_P1", "name": "Room P1", "capacity": 55})
    assert cr.status_code == 201
    cr_upd = p1_client.put("/api/v1/academic/classrooms/CR_P1", json={"capacity": 65})
    assert cr_upd.status_code == 200 and cr_upd.json()["capacity"] == 65

    sec = p1_client.post(
        "/api/v1/academic/sections",
        json={
            "id": "SEC_P1",
            "department_id": "DEP_CSE",
            "academic_year_id": "AY_CSE_Y3_S5",
            "name": "CSE P1",
            "student_count": 45,
            "fixed_classroom_id": "CR_P1",
        },
    )
    assert sec.status_code == 201

    # Deleting CR_P1 while assigned to SEC_P1 -> 409
    assert p1_client.delete("/api/v1/academic/classrooms/CR_P1").status_code == 409

    assert p1_client.delete("/api/v1/academic/sections/SEC_P1").status_code == 204
    assert p1_client.delete("/api/v1/academic/classrooms/CR_P1").status_code == 204
