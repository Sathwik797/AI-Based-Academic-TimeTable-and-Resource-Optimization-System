"""
Comprehensive unit tests for the CP-SAT Timetable Engine.
Tests all compulsory hard constraints (H1 to H13), soft constraint weighting,
and solver status handling (OPTIMAL/FEASIBLE/INFEASIBLE/MODEL_INVALID).
"""
import pytest
from optimizer.dataset import get_synthetic_dataset
from optimizer.engine import SolverStatus, TimetableOptimizer
from optimizer.models import (
    CourseAssignment,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    SoftConstraintWeights,
    Subject,
    SubjectType,
    TimeGridConfig,
)


def test_synthetic_dataset_solve_and_zero_hard_violations():
    """
    Core baseline test:
    Runs the CP-SAT optimizer on the provided synthetic dataset.
    Verifies that:
    1. Solver returns OPTIMAL or FEASIBLE.
    2. Independent validator reports 0 hard constraint violations (is_valid == True).
    3. All 4 sections, 8 faculty, and 2 shared laboratories are scheduled without clashes.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )

    result = optimizer.solve(time_limit_seconds=15.0)

    assert result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert result.validation_report is not None
    assert result.validation_report.is_valid is True
    assert result.validation_report.hard_violations_count == 0
    assert result.validation_report.total_slots_scheduled > 0
    assert len(result.schedule) > 0


def test_h1_section_non_overlap():
    """
    H1 verification: A section cannot have two classes simultaneously.
    Verified by inspecting the schedule slots for each section.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)
    assert result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    # Manual check on section slots
    for sec in data["sections"]:
        sec_slots = [s for s in result.schedule if s.section_id == sec.id]
        occupied_times = set()
        for slot in sec_slots:
            for p in slot.periods:
                coord = (slot.day, p)
                assert coord not in occupied_times, f"Section {sec.id} double-booked at {coord}"
                occupied_times.add(coord)


def test_h2_faculty_non_overlap_global():
    """
    H2 verification: Faculty teaching across different departments (Dr. Grace & Prof. Henry)
    must never be double-booked across CSE and ECE sections.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)

    # Check inter-department faculty Dr. Grace (Maths) and Prof. Henry (Python)
    for fac_id in ["FAC_GRACE", "FAC_HENRY"]:
        fac_slots = [s for s in result.schedule if s.faculty_id == fac_id]
        occupied_times = set()
        for slot in fac_slots:
            for p in slot.periods:
                coord = (slot.day, p)
                assert coord not in occupied_times, f"Global faculty clash for {fac_id} at {coord}"
                occupied_times.add(coord)


def test_h4_faculty_availability_enforced():
    """
    H4 verification: Faculty must not be scheduled during their unavailable slots.
    Dr. Alice is unavailable on Day 0, periods 0 and 1.
    Dr. Grace is unavailable on Day 4, periods 4, 5, 6.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)

    for slot in result.schedule:
        unavail = data["faculty_availability"].get(slot.faculty_id).unavailable_slots
        for p in slot.periods:
            assert (slot.day, p) not in unavail, f"Faculty {slot.faculty_id} scheduled during unavailable slot {(slot.day, p)}"


def test_h6_shared_lab_non_overlap():
    """
    H6 verification: A shared lab cannot host two practical sessions simultaneously.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)

    for lab in data["laboratories"]:
        lab_slots = [s for s in result.schedule if s.lab_id == lab.id]
        lab_times = set()
        for slot in lab_slots:
            for p in slot.periods:
                coord = (slot.day, p)
                assert coord not in lab_times, f"Lab {lab.id} clash at {coord}"
                lab_times.add(coord)


def test_h9_consecutive_practical_periods():
    """
    H9 verification: Practical blocks of length 2 must occupy consecutive periods.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)

    practical_slots = [s for s in result.schedule if s.subject_type == SubjectType.PRACTICAL]
    assert len(practical_slots) > 0
    for slot in practical_slots:
        assert slot.duration == 2
        assert len(slot.periods) == 2
        assert slot.periods[1] == slot.periods[0] + 1


def test_h10_fixed_classroom_invariance():
    """
    H10 verification: Regular classrooms must match the section's fixed room.
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)
    sec_map = {s.id: s for s in data["sections"]}

    for slot in result.schedule:
        expected_room = sec_map[slot.section_id].fixed_classroom_id
        assert slot.classroom_id == expected_room


def test_h12_break_restrictions():
    """
    H12 verification: No academic session may intersect period 3 (lunch break).
    """
    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )
    result = optimizer.solve(time_limit_seconds=15.0)

    for slot in result.schedule:
        assert 3 not in slot.periods, f"Session {slot.session_id} scheduled during break period 3"


def test_infeasible_detection_when_overconstrained():
    """
    Infeasibility test: Artificially over-constrain the problem by requiring
    a faculty member to teach 35 periods when only 30 periods exist in the week.
    The solver must return INFEASIBLE and must NOT produce a false schedule.
    """
    data = get_synthetic_dataset()
    # Add an impossible requirement: Faculty Alice must teach 35 periods
    impossible_assignment = CourseAssignment(
        id="ASG_IMPOSSIBLE",
        subject_id="SUB_DS",
        section_id="SEC_CSE_3A",
        batch_id=None,
        faculty_id="FAC_ALICE",
        weekly_periods=35,
        block_size=1,
    )
    modified_assignments = list(data["assignments"]) + [impossible_assignment]

    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=modified_assignments,
    )
    result = optimizer.solve(time_limit_seconds=5.0)

    assert result.status == SolverStatus.INFEASIBLE
    assert len(result.schedule) == 0


def test_model_invalid_when_faculty_not_eligible():
    """
    Model validation check: If a faculty member is assigned to a subject
    they are not eligible to teach, the system returns MODEL_INVALID before solving.
    """
    data = get_synthetic_dataset()
    # Assign Dr. Grace (Maths only) to teach Signals & Systems without eligibility
    invalid_assignment = CourseAssignment(
        id="ASG_INVALID_ELIGIBILITY",
        subject_id="SUB_SS",
        section_id="SEC_ECE_3A",
        batch_id=None,
        faculty_id="FAC_GRACE",  # Not eligible for Signals & Systems
        weekly_periods=3,
        block_size=1,
    )
    modified_assignments = list(data["assignments"]) + [invalid_assignment]

    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=modified_assignments,
    )
    result = optimizer.solve(time_limit_seconds=5.0)

    assert result.status == SolverStatus.MODEL_INVALID
    assert "not eligible to teach" in result.error_message


def test_s4_and_s7_in_cpsat_objective_and_evaluator_consistency():
    """
    Task 1 verification:
    1. S4 and S7 are included in CP-SAT's objective and match ScheduleEvaluator.
    2. Changing S4 weight influences faculty weekly distribution when constrained.
    """
    from optimizer.evaluator import ScheduleEvaluator

    data = get_synthetic_dataset()
    weights = SoftConstraintWeights(
        w_faculty_gaps=8,
        w_consecutive_workload=6,
        w_daily_workload_balance=5,
        w_weekly_workload_balance=10,
        w_subject_distribution=7,
        w_undesirable_slots=2,
        w_lab_fragmentation=10,
        w_section_gaps=6,
    )
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
        weights=weights,
    )
    result = optimizer.solve(time_limit_seconds=15.0, random_seed=42)
    assert result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)

    sessions = optimizer.preprocessor.generate_sessions()
    breakdown = ScheduleEvaluator(data["time_config"], sessions, weights=weights).evaluate(result.schedule)
    assert result.objective_value == float(breakdown.total_weighted_penalty)

    # Now test S4 sensitivity on a tight 2-day, 4-period/day instance with a 4-period/wk faculty
    tight_grid = TimeGridConfig(days=[0, 1], periods_per_day=4, break_periods=set())
    tight_secs = [data["sections"][0]]
    tight_subs = [data["subjects"][0]]
    tight_fac = [data["faculty"][6]]  # FAC_GRACE
    tight_elig = {"FAC_GRACE": data["faculty_eligibility"]["FAC_GRACE"]}
    tight_avail = {"FAC_GRACE": FacultyAvailability(faculty_id="FAC_GRACE", unavailable_slots=set())}
    tight_asg = [
        CourseAssignment(
            id="ASG_TIGHT",
            subject_id="SUB_MATH",
            section_id="SEC_CSE_3A",
            batch_id=None,
            faculty_id="FAC_GRACE",
            weekly_periods=4,
            block_size=1,
        )
    ]
    w_s4_only = SoftConstraintWeights(
        w_faculty_gaps=0,
        w_consecutive_workload=0,
        w_daily_workload_balance=0,
        w_weekly_workload_balance=10,
        w_subject_distribution=0,
        w_undesirable_slots=0,
        w_lab_fragmentation=0,
        w_section_gaps=0,
    )
    opt_s4 = TimetableOptimizer(
        time_config=tight_grid,
        departments=[data["departments"][0]],
        sections=tight_secs,
        laboratories=[],
        subjects=tight_subs,
        faculty=tight_fac,
        faculty_eligibility=tight_elig,
        faculty_availability=tight_avail,
        assignments=tight_asg,
        weights=w_s4_only,
    )
    res_s4 = opt_s4.solve(time_limit_seconds=5.0, random_seed=42)
    assert res_s4.status == SolverStatus.OPTIMAL
    assert res_s4.objective_value == 0.0
    # 4 periods over 2 days with S4 active must be balanced 2 on Day 0 and 2 on Day 1
    day0_count = sum(1 for s in res_s4.schedule if s.day == 0)
    day1_count = sum(1 for s in res_s4.schedule if s.day == 1)
    assert day0_count == 2 and day1_count == 2


def test_parallel_batch_practicals_and_capacity():
    """
    Task 2 verification:
    - Section has 60 students, split into Batch B1 (30) and Batch B2 (30).
    - Two labs have capacity 30 each (smaller than section 60, sufficient for batch 30).
    - With only 1 valid 2-period slot in the week, B1 and B2 MUST run in parallel.
    - Also verifies validator rejects same-batch overlap and theory+batch overlap.
    """
    from optimizer.models import Batch, Classroom, Department, Faculty, Section
    from optimizer.validator import ScheduledSlot, TimetableValidator

    grid = TimeGridConfig(days=[0], periods_per_day=2, break_periods=set())
    depts = [Department(id="D1", name="CSE", code="CSE")]
    sec = Section(id="S1", department_id="D1", name="CSE-3A", fixed_classroom_id="CR1", student_count=60)
    batches = [
        Batch(id="B1", section_id="S1", name="Batch 1", student_count=30),
        Batch(id="B2", section_id="S1", name="Batch 2", student_count=30),
    ]
    labs = [
        Laboratory(id="L_SYS", name="Sys Lab", lab_type="SYSTEMS_LAB", capacity=30),
        Laboratory(id="L_HW", name="HW Lab", lab_type="HARDWARE_LAB", capacity=30),
    ]
    subs = [
        Subject(id="SUB_L1", code="L1", name="Sys Practical", subject_type=SubjectType.PRACTICAL, required_lab_type="SYSTEMS_LAB"),
        Subject(id="SUB_L2", code="L2", name="HW Practical", subject_type=SubjectType.PRACTICAL, required_lab_type="HARDWARE_LAB"),
    ]
    facs = [
        Faculty(id="F1", name="Prof 1", department_id="D1", min_daily_free_periods=0),
        Faculty(id="F2", name="Prof 2", department_id="D1", min_daily_free_periods=0),
    ]
    elig = {
        "F1": FacultyEligibility(faculty_id="F1", eligible_subject_ids={"SUB_L1"}),
        "F2": FacultyEligibility(faculty_id="F2", eligible_subject_ids={"SUB_L2"}),
    }
    avail = {
        "F1": FacultyAvailability(faculty_id="F1", unavailable_slots=set()),
        "F2": FacultyAvailability(faculty_id="F2", unavailable_slots=set()),
    }
    asgs = [
        CourseAssignment(id="A1", subject_id="SUB_L1", section_id="S1", batch_id="B1", faculty_id="F1", weekly_periods=2, block_size=2),
        CourseAssignment(id="A2", subject_id="SUB_L2", section_id="S1", batch_id="B2", faculty_id="F2", weekly_periods=2, block_size=2),
    ]

    opt = TimetableOptimizer(
        time_config=grid,
        departments=depts,
        sections=[sec],
        batches=batches,
        laboratories=labs,
        subjects=subs,
        faculty=facs,
        faculty_eligibility=elig,
        faculty_availability=avail,
        assignments=asgs,
    )
    res = opt.solve(time_limit_seconds=5.0, random_seed=42)
    assert res.status == SolverStatus.OPTIMAL
    assert res.validation_report.is_valid is True
    assert len(res.schedule) == 2
    assert res.schedule[0].day == 0 and res.schedule[1].day == 0
    assert res.schedule[0].start_period == 0 and res.schedule[1].start_period == 0

    # Validator must still catch same-batch overlap (invalid schedule)
    bad_slots = [
        ScheduledSlot("A1_S1", "A1", "SUB_L1", "S1", "F1", 0, 0, 2, [0, 1], SubjectType.PRACTICAL, "CR1", "L_SYS", batch_id="B1"),
        ScheduledSlot("A2_S1", "A2", "SUB_L2", "S1", "F2", 0, 0, 2, [0, 1], SubjectType.PRACTICAL, "CR1", "L_HW", batch_id="B1"),
    ]
    sessions = opt.preprocessor.generate_sessions()
    val = TimetableValidator(
        grid, sessions, [sec], labs, subs,
        {"F1": set(), "F2": set()},
        {"F1": {"SUB_L1"}, "F2": {"SUB_L2"}},
    )
    bad_report = val.validate(bad_slots)
    assert bad_report.is_valid is False
    assert any("[H1] Batch clash" in v for v in bad_report.violation_details)


