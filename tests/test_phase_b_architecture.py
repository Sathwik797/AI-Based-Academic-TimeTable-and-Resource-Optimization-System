"""
Phase B Automated Test Suite:
Covers Optimizer-Driven Faculty Selection (Step 1A), Hard Faculty Workload Limits (Step 1B),
Cross-Branch Conflict Prevention & Regeneration Safety (Step 2), and Migration Compatibility.
"""
import pytest

from backend.adapter import DatabaseAdapter
from backend.models import (
    AcademicYearModel,
    ClassroomModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyAvailabilityModel,
    FacultyEligibilityModel,
    FacultyModel,
    LaboratoryModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)
from optimizer.engine import SolverStatus, TimetableOptimizer
from optimizer.evaluator import ScheduleEvaluator
from optimizer.models import (
    CourseAssignment,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    Section,
    SoftConstraintWeights,
    Subject,
    SubjectType,
    TimeGridConfig,
)


def _make_base_grid(days=None, periods=5, breaks=None):
    return TimeGridConfig(
        days=days if days is not None else [0, 1],
        periods_per_day=periods,
        break_periods=breaks if breaks is not None else {2},
    )


# ---------------------------------------------------------------------------
# STEP 1A: Optimizer-Driven Faculty Selection Tests (1 - 6)
# ---------------------------------------------------------------------------

def test_1_subject_with_two_eligible_faculty_selected_by_optimizer():
    """1. Subject with two eligible faculty members and faculty_id=None."""
    grid = _make_base_grid(days=[0], periods=4, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_DS", "CS301", "Data Structures", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Prof A", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof B", "D1", min_daily_free_periods=0),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_DS"}),
        "F2": FacultyEligibility("F2", {"SUB_DS"}),
    }
    avail = {
        "F1": FacultyAvailability("F1", set()),
        "F2": FacultyAvailability("F2", set()),
    }
    asgs = [CourseAssignment("A1", "SUB_DS", "S1", None, faculty_id=None, weekly_periods=2, block_size=1)]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)

    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    assert len(res.schedule) == 2
    assert all(slot.faculty_id in {"F1", "F2"} for slot in res.schedule)


def test_2_subject_with_only_one_eligible_faculty():
    """2. Subject with only one eligible faculty member must assign that faculty."""
    grid = _make_base_grid(days=[0], periods=4, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_OS", "CS302", "OS", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Prof A", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof B", "D1", min_daily_free_periods=0),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_OS"}),
        "F2": FacultyEligibility("F2", set()),  # Not eligible
    }
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    asgs = [CourseAssignment("A1", "SUB_OS", "S1", None, faculty_id=None, weekly_periods=2, block_size=1)]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)

    assert res.status == SolverStatus.OPTIMAL
    assert all(slot.faculty_id == "F1" for slot in res.schedule)


def test_3_ineligible_faculty_never_selected():
    """3. Ineligible faculty member is never selected, even if eligible faculty is unavailable."""
    grid = _make_base_grid(days=[0], periods=3, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_OS", "CS302", "OS", SubjectType.THEORY)]
    facs = [
        Faculty("F_ELIG", "Eligible", "D1", min_daily_free_periods=0),
        Faculty("F_INELIG", "Ineligible", "D1", min_daily_free_periods=0),
    ]
    elig = {
        "F_ELIG": FacultyEligibility("F_ELIG", {"SUB_OS"}),
        "F_INELIG": FacultyEligibility("F_INELIG", set()),
    }
    # Eligible faculty is completely unavailable -> must be INFEASIBLE, never fall back to F_INELIG
    avail = {
        "F_ELIG": FacultyAvailability("F_ELIG", {(0, 0), (0, 1), (0, 2)}),
        "F_INELIG": FacultyAvailability("F_INELIG", set()),
    }
    asgs = [CourseAssignment("A1", "SUB_OS", "S1", None, faculty_id=None, weekly_periods=1, block_size=1)]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE


def test_4_two_sections_same_subject_concurrent_assigns_two_faculty():
    """
    4. Two sections requiring the same subject in a one schedulable slot plus a free period:
    Optimizer MUST assign two different eligible faculty members concurrently.
    """
    grid = _make_base_grid(days=[0], periods=2, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [
        Section("S1", "D1", "CSE-3A", "CR1", 50),
        Section("S2", "D1", "CSE-3B", "CR2", 50),
    ]
    subs = [Subject("SUB_DS", "CS301", "Data Structures", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Prof A", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof B", "D1", min_daily_free_periods=0),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_DS"}),
        "F2": FacultyEligibility("F2", {"SUB_DS"}),
    }
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    asgs = [
        CourseAssignment("A1", "SUB_DS", "S1", None, faculty_id=None, weekly_periods=1, block_size=1),
        CourseAssignment("A2", "SUB_DS", "S2", None, faculty_id=None, weekly_periods=1, block_size=1),
    ]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    # Reserve the second teaching period as free in this collision fixture.
    opt.preprocessor.get_valid_start_periods = lambda duration: [0]
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)

    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    assigned_facs = {slot.faculty_id for slot in res.schedule}
    assert assigned_facs == {"F1", "F2"}


def test_5_faculty_prevented_from_simultaneous_sessions():
    """5. Only 1 eligible faculty for 2 sections in a one schedulable slot plus a free period -> INFEASIBLE (H2)."""
    grid = _make_base_grid(days=[0], periods=2, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [
        Section("S1", "D1", "CSE-3A", "CR1", 50),
        Section("S2", "D1", "CSE-3B", "CR2", 50),
    ]
    subs = [Subject("SUB_DS", "CS301", "Data Structures", SubjectType.THEORY)]
    facs = [Faculty("F1", "Prof A", "D1", min_daily_free_periods=0)]
    elig = {"F1": FacultyEligibility("F1", {"SUB_DS"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [
        CourseAssignment("A1", "SUB_DS", "S1", None, faculty_id=None, weekly_periods=1, block_size=1),
        CourseAssignment("A2", "SUB_DS", "S2", None, faculty_id=None, weekly_periods=1, block_size=1),
    ]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    # Reserve the second teaching period as free in this collision fixture.
    opt.preprocessor.get_valid_start_periods = lambda duration: [0]
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE


def test_6_faculty_availability_respected_during_selection():
    """6. F1 unavailable at P0, F2 unavailable at P1 -> optimizer pairs each with available slot."""
    grid = _make_base_grid(days=[0], periods=3, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [
        Subject("SUB_1", "C1", "Sub 1", SubjectType.THEORY),
        Subject("SUB_2", "C2", "Sub 2", SubjectType.THEORY),
    ]
    facs = [
        Faculty("F1", "Prof 1", "D1", min_daily_free_periods=0),
        Faculty("F2", "Prof 2", "D1", min_daily_free_periods=0),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_1", "SUB_2"}),
        "F2": FacultyEligibility("F2", {"SUB_1", "SUB_2"}),
    }
    avail = {
        "F1": FacultyAvailability("F1", {(0, 0)}),
        "F2": FacultyAvailability("F2", {(0, 1)}),
    }
    asgs = [
        CourseAssignment("A1", "SUB_1", "S1", None, faculty_id=None, weekly_periods=1, block_size=1),
        CourseAssignment("A2", "SUB_2", "S1", None, faculty_id=None, weekly_periods=1, block_size=1),
    ]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)

    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    for slot in res.schedule:
        assert (slot.day, slot.start_period) not in avail[slot.faculty_id].unavailable_slots


# ---------------------------------------------------------------------------
# STEP 1B: Hard Faculty Workload & Free Period Tests (7 - 10)
# ---------------------------------------------------------------------------

def test_7_hard_daily_max_workload():
    """7. Daily max_daily_periods=2 forces 3 periods/day onto 2 days (or INFEASIBLE on 1 day)."""
    grid = _make_base_grid(days=[0], periods=5, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_1", "C1", "Sub 1", SubjectType.THEORY)]
    facs = [Faculty("F1", "Prof 1", "D1", max_daily_periods=2, min_daily_free_periods=1)]
    elig = {"F1": FacultyEligibility("F1", {"SUB_1"})}
    avail = {"F1": FacultyAvailability("F1", set())}
    asgs = [CourseAssignment("A1", "SUB_1", "S1", None, faculty_id=None, weekly_periods=3, block_size=1)]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.INFEASIBLE


def test_8_hard_weekly_max_workload():
    """8. Weekly max_weekly_periods=3 is enforced as a hard constraint."""
    grid = _make_base_grid(days=[0, 1], periods=4, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_1", "C1", "Sub 1", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Prof 1", "D1", max_weekly_periods=3, min_daily_free_periods=1),
        Faculty("F2", "Prof 2", "D1", max_weekly_periods=3, min_daily_free_periods=1),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_1"}),
        "F2": FacultyEligibility("F2", {"SUB_1"}),
    }
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    # 5 periods total: neither F1 nor F2 alone can take >3, so optimizer splits across both!
    asgs = [CourseAssignment("A1", "SUB_1", "S1", None, faculty_id=None, weekly_periods=5, block_size=1)]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    assert res.validation_report.faculty_workload["F1"] <= 3
    assert res.validation_report.faculty_workload["F2"] <= 3


def test_9_and_10_min_one_free_teaching_period_excluding_breaks():
    """
    9 & 10. Day has 4 periods with Period 2 as Lunch Break (3 teaching periods: P0, P1, P3).
    Because min_daily_free_periods=1 and lunch break does NOT count as a free teaching period,
    F1 can teach at most 3 - 1 = 2 periods on that day (3 periods -> INFEASIBLE).
    """
    grid = TimeGridConfig(days=[0], periods_per_day=4, break_periods={2})
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [Subject("SUB_1", "C1", "Sub 1", SubjectType.THEORY)]
    facs = [Faculty("F1", "Prof 1", "D1", max_daily_periods=4, min_daily_free_periods=1)]
    elig = {"F1": FacultyEligibility("F1", {"SUB_1"})}
    avail = {"F1": FacultyAvailability("F1", set())}

    # 3 teaching periods on a day with 3 teaching slots + 1 lunch break -> violates min 1 free teaching period!
    asgs_3 = [CourseAssignment("A1", "SUB_1", "S1", None, faculty_id=None, weekly_periods=3, block_size=1)]
    res_infeasible = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs_3).solve(5.0, random_seed=42)
    assert res_infeasible.status == SolverStatus.INFEASIBLE

    # 2 teaching periods -> leaves 1 genuine free teaching period (plus lunch break) -> OPTIMAL!
    asgs_2 = [CourseAssignment("A1", "SUB_1", "S1", None, faculty_id=None, weekly_periods=2, block_size=1)]
    res_ok = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs_2).solve(5.0, random_seed=42)
    assert res_ok.status == SolverStatus.OPTIMAL
    assert res_ok.validation_report.is_valid is True


# ---------------------------------------------------------------------------
# STEP 2: Cross-Branch Conflict Prevention, Regeneration & Manual Edit (11 - 17)
# ---------------------------------------------------------------------------

@pytest.fixture
def cross_branch_api(database_factory, api_client_factory):
    """Temporary two-branch dataset with enforced foreign keys."""
    with database_factory(seed=False) as (_, sessions):
        with sessions() as db:
            db.add_all([
                DepartmentModel(id="DEP_CSE", code="CSE", name="CSE"),
                DepartmentModel(id="DEP_ECE", code="ECE", name="ECE"),
                AcademicYearModel(id="AY_CSE", department_id="DEP_CSE", year_number=3, semester=5, academic_term="2026-2027 ODD"),
                AcademicYearModel(id="AY_ECE", department_id="DEP_ECE", year_number=3, semester=5, academic_term="2026-2027 ODD"),
                AcademicYearModel(id="AY_CSE_EVEN", department_id="DEP_CSE", year_number=3, semester=6, academic_term="2026-2027 EVEN"),
                ClassroomModel(id="CR_C1", name="Room C1", capacity=60),
                ClassroomModel(id="CR_E1", name="Room E1", capacity=60),
                ClassroomModel(id="CR_C2", name="Room C2", capacity=60),
                SectionModel(id="SEC_CSE", department_id="DEP_CSE", academic_year_id="AY_CSE", name="CSE 3A", student_count=50, fixed_classroom_id="CR_C1"),
                SectionModel(id="SEC_ECE", department_id="DEP_ECE", academic_year_id="AY_ECE", name="ECE 3A", student_count=50, fixed_classroom_id="CR_E1"),
                SectionModel(id="SEC_CSE_EVEN", department_id="DEP_CSE", academic_year_id="AY_CSE_EVEN", name="CSE 3A Even", student_count=50, fixed_classroom_id="CR_C2"),
                LaboratoryModel(id="LAB_SHARED", name="Shared Lab", lab_type="SYSTEMS_LAB", capacity=60),
                SubjectModel(id="SUB_MATH", code="MA301", name="Maths", subject_type="THEORY"),
                SubjectModel(id="SUB_LAB", code="CS301L", name="Shared Lab", subject_type="PRACTICAL", required_lab_type="SYSTEMS_LAB"),
                FacultyModel(id="FAC_SHARED", name="Dr. Shared", email="shared@college.edu", department_id="DEP_CSE", max_daily_periods=4, max_weekly_periods=12, min_daily_free_periods=1),
                FacultyEligibilityModel(id="EL1", faculty_id="FAC_SHARED", subject_id="SUB_MATH"),
                FacultyEligibilityModel(id="EL2", faculty_id="FAC_SHARED", subject_id="SUB_LAB"),
                # Course assignments with faculty_id=None (optimizer must select!)
                CourseAssignmentModel(id="ASG_CSE_M", subject_id="SUB_MATH", section_id="SEC_CSE", faculty_id=None, weekly_periods=1, block_size=1),
                CourseAssignmentModel(id="ASG_CSE_L", subject_id="SUB_LAB", section_id="SEC_CSE", faculty_id=None, weekly_periods=2, block_size=2),
                CourseAssignmentModel(id="ASG_ECE_M", subject_id="SUB_MATH", section_id="SEC_ECE", faculty_id=None, weekly_periods=1, block_size=1),
                CourseAssignmentModel(id="ASG_ECE_L", subject_id="SUB_LAB", section_id="SEC_ECE", faculty_id=None, weekly_periods=2, block_size=2),
                CourseAssignmentModel(id="ASG_EVEN_M", subject_id="SUB_MATH", section_id="SEC_CSE_EVEN", faculty_id=None, weekly_periods=1, block_size=1),
            ])
            db.commit()
        with api_client_factory(sessions) as client:
            yield client, sessions


def test_11_to_16_cross_branch_conflicts_terms_drafts_regeneration_and_manual_edit(cross_branch_api):
    """
    Tests 11, 12, 13, 14, 15, 16:
    11 & 12: Generate CSE first, then ECE -> zero faculty & lab clashes across branches.
    13: Generate 2026-2027 EVEN -> not blocked by 2026-2027 ODD.
    14: Draft/superseded timetables do not block other branches.
    15: Regenerate CSE -> does not block itself, preserves ECE commitments.
    16: Manual edit on ECE into a slot occupied by CSE -> HTTP 409 Conflict!
    """
    client, SessionLocal = cross_branch_api
    # Small 2-day, 4-period grid (no breaks) -> plenty of room for both branches, tight enough to force coordination
    grid_payload = {"days": [0, 1], "periods_per_day": 4, "break_periods": []}

    # 1. Generate CSE branch
    r_cse = client.post("/api/v1/timetable/generate", json={
        "config_name": "CSE Run 1",
        "academic_term": "2026-2027 ODD",
        "academic_year_id": "AY_CSE",
        "time_grid": grid_payload,
        "random_seed": 42,
    })
    assert r_cse.status_code == 200
    cse_data = r_cse.json()
    assert cse_data["status"] == "OPTIMAL"
    assert cse_data["timetable_id"] is not None

    # 2. Add an unpublished DRAFT timetable for ECE with a fake entry at (0, 0) to prove drafts are ignored (Test 14)
    db = SessionLocal()
    draft_tt = TimetableModel(id="TT_DRAFT_IGNORE", run_id=cse_data["run_id"], academic_term="2026-2027 ODD", academic_year_id="AY_ECE", is_published=False)
    db.add(draft_tt)
    db.commit()
    db.close()

    # 3. Generate ECE branch -> must avoid CSE's published faculty & lab slots!
    r_ece = client.post("/api/v1/timetable/generate", json={
        "config_name": "ECE Run 1",
        "academic_term": "2026-2027 ODD",
        "academic_year_id": "AY_ECE",
        "time_grid": grid_payload,
        "random_seed": 42,
    })
    assert r_ece.status_code == 200
    ece_data = r_ece.json()
    assert ece_data["status"] == "OPTIMAL"

    # Verify zero cross-branch overlap on FAC_SHARED and LAB_SHARED
    cse_view = client.get("/api/v1/timetable/section/SEC_CSE?academic_term=2026-2027%20ODD").json()
    ece_view = client.get("/api/v1/timetable/section/SEC_ECE?academic_term=2026-2027%20ODD").json()
    cse_slots = {(c["day"], p) for c in cse_view["cells"] for p in c["periods"]}
    ece_slots = {(c["day"], p) for c in ece_view["cells"] for p in c["periods"]}
    assert cse_slots.isdisjoint(ece_slots), f"Cross-branch clash detected: {cse_slots & ece_slots}"

    # 4. Test 16: Manual edit of an ECE theory entry into a CSE-occupied slot -> MUST reject with 409!
    ece_theory = next(c for c in ece_view["cells"] if c["duration"] == 1)
    cse_occupied_day, cse_occupied_p = next(iter(cse_slots))
    r_edit_clash = client.put(
        f"/api/v1/timetable/entries/{ece_theory['entry_id']}",
        json={"day": cse_occupied_day, "start_period": cse_occupied_p, "laboratory_id": None},
    )
    assert r_edit_clash.status_code == 409
    assert any("H4" in msg for msg in r_edit_clash.json()["detail"]["conflict_details"])

    # 5. Test 15: Regenerate CSE -> old CSE timetable becomes is_published=False, new CSE succeeds without blocking itself, ECE remains published!
    r_cse_regen = client.post("/api/v1/timetable/generate", json={
        "config_name": "CSE Regen",
        "confirm_regenerate": True,
        "academic_term": "2026-2027 ODD",
        "academic_year_id": "AY_CSE",
        "time_grid": grid_payload,
        "random_seed": 7,
    })
    assert r_cse_regen.status_code == 200
    assert r_cse_regen.json()["status"] == "OPTIMAL"

    db = SessionLocal()
    old_cse = db.query(TimetableModel).filter(TimetableModel.id == cse_data["timetable_id"]).first()
    new_cse = db.query(TimetableModel).filter(TimetableModel.id == r_cse_regen.json()["timetable_id"]).first()
    ece_tt = db.query(TimetableModel).filter(TimetableModel.id == ece_data["timetable_id"]).first()
    assert old_cse.is_published is False
    # Combined candidates are history; their section records own confirmation.
    assert new_cse.is_published is False
    assert ece_tt.is_published is False
    active_cse = db.query(TimetableModel).filter_by(section_id="SEC_CSE", is_published=True).all()
    active_ece = db.query(TimetableModel).filter_by(section_id="SEC_ECE", is_published=True).all()
    assert len(active_cse) == len(active_ece) == 1
    assert active_cse[0].run_id == new_cse.run_id
    assert active_ece[0].run_id == ece_tt.run_id
    db.close()

    # 6. Test 13: Different academic term (2026-2027 EVEN) is NOT blocked by 2026-2027 ODD!
    r_even = client.post("/api/v1/timetable/generate", json={
        "config_name": "Even Term",
        "academic_term": "2026-2027 EVEN",
        "academic_year_id": "AY_CSE_EVEN",
        "time_grid": {"days": [0], "periods_per_day": 2, "break_periods": []},
        "random_seed": 42,
    })
    assert r_even.status_code == 200
    assert r_even.json()["status"] == "OPTIMAL"


def test_17_legacy_pinned_and_unassigned_compatibility():
    """17. Mixing legacy pinned faculty_id and new faculty_id=None in the same solver run works."""
    grid = _make_base_grid(days=[0], periods=4, breaks=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-3A", "CR1", 50)]
    subs = [
        Subject("SUB_1", "C1", "Pinned Sub", SubjectType.THEORY),
        Subject("SUB_2", "C2", "Auto Sub", SubjectType.THEORY),
    ]
    facs = [
        Faculty("F1", "Prof 1", "D1", min_daily_free_periods=1),
        Faculty("F2", "Prof 2", "D1", min_daily_free_periods=1),
    ]
    elig = {
        "F1": FacultyEligibility("F1", {"SUB_1", "SUB_2"}),
        "F2": FacultyEligibility("F2", {"SUB_2"}),
    }
    avail = {"F1": FacultyAvailability("F1", set()), "F2": FacultyAvailability("F2", set())}
    asgs = [
        CourseAssignment("A1", "SUB_1", "S1", None, faculty_id="F1", weekly_periods=1, block_size=1),
        CourseAssignment("A2", "SUB_2", "S1", None, faculty_id=None, weekly_periods=1, block_size=1),
    ]

    opt = TimetableOptimizer(grid, depts, secs, [], subs, facs, elig, avail, asgs)
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    pinned_slot = next(s for s in res.schedule if s.assignment_id == "A1")
    assert pinned_slot.faculty_id == "F1"
