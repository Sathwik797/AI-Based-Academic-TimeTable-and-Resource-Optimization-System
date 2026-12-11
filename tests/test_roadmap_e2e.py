"""
End-to-End Integration & Safeguard Tests for Roadmap Phases:
P0, CP-1..CP-4, P2, P3, P4, P5, P6, P7.
Uses isolated temp SQLite databases via `database_factory` (never touches live DB).
"""
from __future__ import annotations

import json
import time
import uuid

import pytest
from fastapi.testclient import TestClient

from backend.auth import create_access_token, hash_password
from backend.config import settings
from backend.database import get_db
from backend.import_svce import import_svce_dataset
from backend.main import app
from backend.models import (
    AcademicYearModel,
    BatchModel,
    ClassroomModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyEligibilityModel,
    FacultyModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    UserModel,
)
from optimizer.models import (
    CourseAssignment,
    Department,
    Faculty,
    FacultyEligibility,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)
from optimizer.preprocessor import DataPreprocessor
from optimizer.validator import ScheduledSlot, TimetableValidator


@pytest.fixture
def isolated_client(database_factory, api_client_factory):
    with database_factory() as (_, SessionFactory):
        with api_client_factory(SessionFactory) as client:
            yield client, SessionFactory


def _seed_basic_dept_and_year(db, dept_id="DEP_CSE", code="CSE", ay_id="AY_CSE_Y2_S3", year=2, sem=3, term="2026-27 ODD"):
    if not db.query(DepartmentModel).filter_by(id=dept_id).first():
        db.add(DepartmentModel(id=dept_id, code=code, name=f"Department of {code}"))
    if not db.query(AcademicYearModel).filter_by(id=ay_id).first():
        db.add(
            AcademicYearModel(
                id=ay_id,
                department_id=dept_id,
                year_number=year,
                semester=sem,
                academic_term=term,
                regulation="R23",
            )
        )
    db.commit()


# ---------------------------------------------------------------------------
# P0.1: Strict Validator Integrity
# ---------------------------------------------------------------------------
def test_p0_validator_rejects_corrupted_slots_and_faculty():
    tg = TimeGridConfig(days=[0, 1, 2, 3, 4], periods_per_day=7, break_periods={3})
    sec = Section(id="S1", department_id="D1", name="CSE-A", fixed_classroom_id="CR1")
    sub = Subject(id="SUB1", code="CS101", name="Algorithms", subject_type=SubjectType.THEORY)
    fac1 = Faculty(id="F1", department_id="D1", name="Prof A", max_daily_periods=5, max_weekly_periods=20, min_daily_free_periods=1)
    fac2 = Faculty(id="F2", department_id="D1", name="Prof B", max_daily_periods=5, max_weekly_periods=20, min_daily_free_periods=1)
    ca = CourseAssignment(
        id="CA1",
        section_id="S1",
        batch_id=None,
        subject_id="SUB1",
        faculty_id="F1",
        weekly_periods=1,
        block_size=1,
    )
    pre = DataPreprocessor(
        time_config=tg,
        sections=[sec],
        laboratories=[],
        subjects=[sub],
        assignments=[ca],
        faculty_eligibility={
            "F1": FacultyEligibility(faculty_id="F1", eligible_subject_ids={"SUB1"}),
            "F2": FacultyEligibility(faculty_id="F2", eligible_subject_ids={"SUB1"}),
        },
        faculty_availability={},
        batches=[],
        faculty=[fac1, fac2],
        allocate_lab_rooms=False,
    )
    sessions = pre.generate_sessions()
    val = TimetableValidator(
        sessions=sessions,
        sections=[sec],
        subjects=[sub],
        laboratories=[],
        time_config=tg,
        faculty_availability={},
        faculty_eligibility={"F1": {"SUB1"}, "F2": {"SUB1"}},
        faculty=[fac1, fac2],
        allocate_lab_rooms=False,
    )

    # 1. Unknown session ID
    bad_sol = [
        ScheduledSlot(
            session_id="UNKNOWN_SID",
            assignment_id="CA1",
            subject_id="SUB1",
            section_id="S1",
            faculty_id="F1",
            subject_type=SubjectType.THEORY,
            classroom_id="CR1",
            lab_id=None,
            day=0,
            start_period=0,
            duration=1,
            periods=[0],
        )
    ]
    rep = val.validate(bad_sol)
    assert not rep.is_valid
    assert any("Unknown session_id" in v for v in rep.violation_details)

    # 2. Wrong pinned faculty
    bad_fac_sol = [
        ScheduledSlot(
            session_id=sessions[0].id,
            assignment_id="CA1",
            subject_id="SUB1",
            section_id="S1",
            faculty_id="F2",
            subject_type=SubjectType.THEORY,
            classroom_id="CR1",
            lab_id=None,
            day=0,
            start_period=0,
            duration=1,
            periods=[0],
        )
    ]
    rep2 = val.validate(bad_fac_sol)
    assert not rep2.is_valid
    assert any("pinned to" in v for v in rep2.violation_details)


# ---------------------------------------------------------------------------
# CP-1..CP-3: Curriculum Templates, Safeguards, Dry-Run, Stale Preview, Overrides
# ---------------------------------------------------------------------------
def test_cp_curriculum_safeguards_and_overrides(isolated_client):
    client, SessionFactory = isolated_client
    with SessionFactory() as db:
        _seed_basic_dept_and_year(db, "DEP_CSE", "CSE", "AY_CSE_Y2_S3", 2, 3)
        _seed_basic_dept_and_year(db, "DEP_ECE", "ECE", "AY_ECE_Y2_S3", 2, 3)
        db.add(ClassroomModel(id="CR_A", name="Room A", capacity=60))
        db.add(ClassroomModel(id="CR_E", name="Room E", capacity=60))
        db.add(SectionModel(id="SEC_A", department_id="DEP_CSE", academic_year_id="AY_CSE_Y2_S3", name="CSE-A-CP", student_count=60, fixed_classroom_id="CR_A"))
        db.add(SectionModel(id="SEC_E", department_id="DEP_ECE", academic_year_id="AY_ECE_Y2_S3", name="ECE-A-CP", student_count=60, fixed_classroom_id="CR_E"))
        db.add(SubjectModel(id="SUB_CP_OS", code="CS901", name="OS CP", subject_type="THEORY"))
        db.add(SubjectModel(id="SUB_CP_LAB", code="CS902", name="OS Lab CP", subject_type="PRACTICAL", required_lab_type="CP_LAB"))
        db.add(FacultyModel(id="FAC_1", name="Dr One", email="fac1@test.edu", department_id="DEP_CSE", max_daily_periods=5, max_weekly_periods=20, min_daily_free_periods=1))
        db.commit()

    # Create curriculum
    c_res = client.post(
        "/api/v1/academic/curricula",
        json={
            "id": "CUR_TEST_1",
            "department_id": "DEP_CSE",
            "regulation": "R23",
            "year_number": 2,
            "semester": 3,
            "name": "CSE R23 II-I",
        },
    )
    assert c_res.status_code == 201, c_res.text
    cur_id = c_res.json()["id"]

    # Block size / divisibility validation
    bad_div = client.post(
        f"/api/v1/academic/curricula/{cur_id}/subjects",
        json={"id": "CS_BAD", "subject_id": "SUB_CP_LAB", "default_weekly_periods": 5, "default_block_size": 2, "applies_to_all_batches": True, "default_requires_faculty": True},
    )
    assert bad_div.status_code == 400

    # Add valid theory & split-batch lab subjects
    s1 = client.post(
        f"/api/v1/academic/curricula/{cur_id}/subjects",
        json={"id": "CS_OS_1", "subject_id": "SUB_CP_OS", "default_weekly_periods": 4, "default_block_size": 1, "applies_to_all_batches": False, "default_requires_faculty": True},
    )
    assert s1.status_code == 201
    s2 = client.post(
        f"/api/v1/academic/curricula/{cur_id}/subjects",
        json={"id": "CS_LAB_1", "subject_id": "SUB_CP_LAB", "default_weekly_periods": 2, "default_block_size": 2, "applies_to_all_batches": True, "default_requires_faculty": True},
    )
    assert s2.status_code == 201

    # Cross-branch application rejection
    cross = client.post(
        f"/api/v1/academic/curricula/{cur_id}/apply",
        json={"section_ids": ["SEC_E"], "dry_run": True},
    )
    assert cross.status_code == 400

    # Dry-run on SEC_A reports missing batches (never silently converts split-batch!)
    dry_missing_batch = client.post(
        f"/api/v1/academic/curricula/{cur_id}/apply",
        json={"section_ids": ["SEC_A"], "dry_run": True},
    )
    assert dry_missing_batch.status_code == 200
    preview = dry_missing_batch.json()
    assert len(preview["sections"][0]["missing_batches"]) == 1

    # Add batches to SEC_A and run dry_run again
    with SessionFactory() as db:
        db.add(BatchModel(id="SEC_A_B1", section_id="SEC_A", name="Batch 1", student_count=30))
        db.add(BatchModel(id="SEC_A_B2", section_id="SEC_A", name="Batch 2", student_count=30))
        db.commit()

    dry_ok = client.post(
        f"/api/v1/academic/curricula/{cur_id}/apply",
        json={"section_ids": ["SEC_A"], "dry_run": True},
    )
    assert dry_ok.status_code == 200
    prev_data = dry_ok.json()
    assert prev_data["created_count"] == 0  # Dry-run never creates database records.
    assert len(prev_data["sections"][0]["to_create"]) == 3  # 1 theory + 2 batch practicals

    # Stale preview protection: wrong expected_curriculum_revision -> 409
    stale = client.post(
        f"/api/v1/academic/curricula/{cur_id}/apply",
        json={
            "section_ids": ["SEC_A"],
            "dry_run": False,
            "expected_curriculum_revision": 999,
            "assignment_state_hash": prev_data["assignment_state_hash"],
        },
    )
    assert stale.status_code == 409

    # Real apply with matching revision & hash
    applied = client.post(
        f"/api/v1/academic/curricula/{cur_id}/apply",
        json={
            "section_ids": ["SEC_A"],
            "dry_run": False,
            "expected_curriculum_revision": prev_data["curriculum_revision"],
            "assignment_state_hash": prev_data["assignment_state_hash"],
        },
    )
    assert applied.status_code == 200
    assert applied.json()["created_count"] == 3

    # Archive instead of delete when applied
    del_res = client.delete(f"/api/v1/academic/curricula/{cur_id}")
    assert del_res.status_code == 200
    assert del_res.json() == {"action": "archived", "id": cur_id}
    curricula = client.get("/api/v1/academic/curricula", params={"include_archived": True}).json()
    assert next(c for c in curricula if c["id"] == cur_id)["is_active"] is False

    # Section period summary check
    sum_res = client.get("/api/v1/academic/sections/SEC_A/period-summary")
    assert sum_res.status_code == 200
    summary = sum_res.json()
    assert summary["whole_section_periods"] == 4
    assert summary["per_batch_periods"]["SEC_A_B1"] == 2
    assert summary["lower_bound_student_periods"] == 6

    # Field-level override & reset-to-curriculum
    cas = client.get("/api/v1/academic/course-assignments").json()
    os_ca = [c for c in cas if c["subject_id"] == "SUB_CP_OS"][0]
    upd = client.put(f"/api/v1/academic/course-assignments/{os_ca['id']}", json={"weekly_periods": 5})
    assert upd.status_code == 200
    assert upd.json()["weekly_periods"] == 5

    rst = client.post(
        f"/api/v1/academic/course-assignments/{os_ca['id']}/reset-to-curriculum",
        json={"fields": ["weekly_periods"]},
    )
    assert rst.status_code == 200
    assert rst.json()["weekly_periods"] == 4


# ---------------------------------------------------------------------------
# P2, P3, P4, P5: SVCE Import + Sequential Generation + Co-Teaching + Exports
# ---------------------------------------------------------------------------
def test_p2_p3_p4_p5_svce_sequential_and_joint_generation_and_exports(isolated_client):
    client, SessionFactory = isolated_client
    with SessionFactory() as db:
        counts = import_svce_dataset(db)
        assert counts["sections"] == 7
        assert counts["faculty"] == 35
        assert counts["course_assignments"] == 84  # 7 sections * 12 items

        # Idempotent re-import creates 0 duplicates
        counts2 = import_svce_dataset(db)
        assert sum(counts2.values()) == 0

    # P3 Sequential: Generate and publish CSE-A first
    gen_a = client.post(
        "/api/v1/timetable/generate",
        json={
            "config_name": "Seq CSE-A",
            "academic_term": "I-II (W.E.F 19-2-2024)",
            "section_id": "SEC_CSE_A",
            "allocate_lab_rooms": False,
            "publish": True,
            "time_limit_seconds": 15.0,
            "time_grid": {"days": [0, 1, 2, 3, 4, 5], "periods_per_day": 7, "break_periods": [3]},
        },
    )
    assert gen_a.status_code == 200, gen_a.text
    res_a = gen_a.json()
    assert res_a["status"] in ("OPTIMAL", "FEASIBLE")
    assert res_a["validation_report"]["is_valid"] is True

    # Regenerating CSE-A without confirm_regenerate=True returns 409
    regen_blocked = client.post(
        "/api/v1/timetable/generate",
        json={
            "config_name": "Seq CSE-A Retry",
            "academic_term": "I-II (W.E.F 19-2-2024)",
            "section_id": "SEC_CSE_A",
            "allocate_lab_rooms": False,
            "publish": True,
            "confirm_regenerate": False,
            "time_limit_seconds": 10.0,
            "time_grid": {"days": [0, 1, 2, 3, 4, 5], "periods_per_day": 7, "break_periods": [3]},
        },
    )
    assert regen_blocked.status_code == 409

    # P3 Sequential: Generate CSE-B respecting CSE-A's published faculty commitments (e.g., M Bala Murali, Dr T Sujan Kumar)
    gen_b = client.post(
        "/api/v1/timetable/generate",
        json={
            "config_name": "Seq CSE-B",
            "academic_term": "I-II (W.E.F 19-2-2024)",
            "section_id": "SEC_CSE_B",
            "allocate_lab_rooms": False,
            "publish": True,
            "time_limit_seconds": 15.0,
            "time_grid": {"days": [0, 1, 2, 3, 4, 5], "periods_per_day": 7, "break_periods": [3]},
        },
    )
    assert gen_b.status_code == 200, gen_b.text
    res_b = gen_b.json()
    assert res_b["status"] in ("OPTIMAL", "FEASIBLE")
    assert res_b["validation_report"]["is_valid"] is True

    # Verify M Bala Murali (co-teacher in both CSE-A and CSE-B) has zero overlapping slots across A & B
    fac_view = client.get("/api/v1/timetable/faculty/FAC_M_BALA_MURALI", params={"academic_term": "I-II (W.E.F 19-2-2024)"})
    assert fac_view.status_code == 200
    cells = fac_view.json()["cells"]
    assert len(cells) > 0
    seen_slots = set()
    for cell in cells:
        for p in cell["periods"]:
            assert (cell["day"], p) not in seen_slots, "Cross-section co-teaching faculty clash!"
            seen_slots.add((cell["day"], p))

    # Verify immutable snapshot_json persisted on entries
    with SessionFactory() as db:
        sample_entry = db.query(TimetableEntryModel).first()
        assert sample_entry is not None
        assert sample_entry.snapshot_json is not None
        snap = json.loads(sample_entry.snapshot_json)
        assert "subject_id" in snap and "duration" in snap

    # P5 Exports: CSV, XLSX, PDF
    for fmt, prefix in [("csv", b"Timetable: CSE-A"), ("xlsx", b"PK"), ("pdf", b"%PDF-1.4")]:
        exp = client.get(
            "/api/v1/timetable/section/SEC_CSE_A/export",
            params={"format": fmt, "academic_term": "I-II (W.E.F 19-2-2024)"},
        )
        assert exp.status_code == 200
        assert exp.content.startswith(prefix), f"Export {fmt} did not start with {prefix!r}"


# ---------------------------------------------------------------------------
# P6: Auth & RBAC
# ---------------------------------------------------------------------------
def test_p6_rbac_authentication_and_roles(isolated_client, monkeypatch):
    client, SessionFactory = isolated_client
    with SessionFactory() as db:
        db.add(UserModel(id="U_ADMIN", email="admin1@test.edu", full_name="Admin One", hashed_password=hash_password("pass123"), role="ADMIN", is_active=True))
        db.add(UserModel(id="U_FAC", email="fac1@test.edu", full_name="Faculty One", hashed_password=hash_password("pass123"), role="FACULTY", is_active=True))
        db.commit()

    monkeypatch.setattr(settings, "AUTH_ENABLED", True)

    # Unauthenticated mutation -> 401
    unauth = client.post("/api/v1/timetable/generate", json={"config_name": "test"})
    assert unauth.status_code == 401

    # Login as FACULTY -> 403 on admin endpoint
    fac_login = client.post("/api/v1/auth/login", json={"email": "fac1@test.edu", "password": "pass123"})
    assert fac_login.status_code == 200
    fac_token = fac_login.json()["access_token"]

    forbid = client.post(
        "/api/v1/timetable/generate",
        json={"config_name": "test"},
        headers={"Authorization": f"Bearer {fac_token}"},
    )
    assert forbid.status_code == 403

    # /auth/me works for authenticated user
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {fac_token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "FACULTY"

    # Admin login succeeds
    adm_login = client.post("/api/v1/auth/login", json={"email": "admin1@test.edu", "password": "pass123"})
    assert adm_login.status_code == 200
    adm_token = adm_login.json()["access_token"]
    adm_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {adm_token}"})
    assert adm_me.status_code == 200
    assert adm_me.json()["role"] == "ADMIN"


# ---------------------------------------------------------------------------
# P7: Health & Large-Scale (20 Sections) Model Build Performance
# ---------------------------------------------------------------------------
def test_p7_health_and_large_model_build_speed(isolated_client):
    client, _ = isolated_client
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["database"] == "connected"

    # Benchmark CP-SAT model build speed for 20 sections (120+ sessions)
    from ortools.sat.python import cp_model
    from optimizer.hard_constraints import HardConstraintBuilder

    tg = TimeGridConfig(days=[0, 1, 2, 3, 4], periods_per_day=7, break_periods={3})
    sections = [Section(id=f"S{i}", department_id="D1", name=f"SEC-{i}", fixed_classroom_id=f"CR{i}") for i in range(20)]
    subjects = [Subject(id=f"SUB{j}", code=f"C{j}", name=f"Sub {j}", subject_type=SubjectType.THEORY) for j in range(6)]
    faculty = [Faculty(id=f"F{k}", department_id="D1", name=f"Fac {k}", max_daily_periods=5, max_weekly_periods=24, min_daily_free_periods=1) for k in range(30)]
    eligs = {f"F{j}": FacultyEligibility(faculty_id=f"F{j}", eligible_subject_ids={f"SUB{j % 6}"}) for j in range(30)}
    assigns = [
        CourseAssignment(
            id=f"CA_{i}_{j}",
            section_id=f"S{i}",
            batch_id=None,
            subject_id=f"SUB{j}",
            faculty_id=f"F{(i + j) % 30}",
            weekly_periods=3,
            block_size=1,
        )
        for i in range(20)
        for j in range(6)
    ]
    pre = DataPreprocessor(
        time_config=tg,
        sections=sections,
        laboratories=[],
        subjects=subjects,
        assignments=assigns,
        faculty_eligibility=eligs,
        faculty_availability={},
        batches=[],
        faculty=faculty,
        allocate_lab_rooms=False,
    )
    sessions = pre.generate_sessions()
    assert len(sessions) == 360

    t0 = time.perf_counter()
    model = cp_model.CpModel()
    hb = HardConstraintBuilder(model, sessions, [], tg, pre, faculty=faculty, allocate_lab_rooms=False)
    hb.build_all_hard_constraints()
    build_sec = time.perf_counter() - t0
    assert build_sec < 5.0, f"Model build took too long: {build_sec:.2f}s"
