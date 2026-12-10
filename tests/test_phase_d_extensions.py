"""Phase D regression tests: co-teaching, no-faculty reservations, 5/day & 30/week limits, lunch & 3h lab blocks."""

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


def _grid_6day():
    return TimeGridConfig(days=[0, 1, 2, 3, 4, 5], periods_per_day=7, break_periods={3})


def test_1_single_faculty_session_backward_compatible():
    tc = TimeGridConfig(days=[0, 1], periods_per_day=4, break_periods=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR1", student_count=50)]
    subs = [Subject("SUB1", "CS1", "DS", SubjectType.THEORY)]
    facs = [Faculty("F1", "Dr M Vikram", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"SUB1"})}
    asgs = [CourseAssignment("A1", "SUB1", "S1", None, faculty_id=None, weekly_periods=2, block_size=1)]

    res = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert len(res.schedule) == 2
    assert all(slot.faculty_id == "F1" and slot.faculty_ids == ("F1",) for slot in res.schedule)


def test_2_two_faculty_coteaching_assigned_simultaneously():
    tc = TimeGridConfig(days=[0, 1], periods_per_day=4, break_periods=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR1", student_count=50)]
    subs = [Subject("BEEE", "EE23AES101", "BEEE", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Dr P Suresh", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1),
        Faculty("F2", "M Bala Murali", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1),
    ]
    eligs = {
        "F1": FacultyEligibility("F1", {"BEEE"}),
        "F2": FacultyEligibility("F2", {"BEEE"}),
    }
    asgs = [
        CourseAssignment("A_BEEE", "BEEE", "S1", None, weekly_periods=2, block_size=1, co_faculty_ids=("F1", "F2"))
    ]

    res = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert len(res.schedule) == 2
    for slot in res.schedule:
        assert set(slot.faculty_ids) == {"F1", "F2"}
    assert res.validation_report.faculty_workload["F1"] == 2
    assert res.validation_report.faculty_workload["F2"] == 2


def test_3_coteaching_faculty_clash_prevented_and_detected():
    # F2 is shared between CSE-A (co-taught with F1) and CSE-B (co-taught with F3) on a 1-day 2-period grid.
    # Both sections must be scheduled at different periods because F2 cannot be in two places at once.
    tc = TimeGridConfig(days=[0], periods_per_day=3, break_periods=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [
        Section("S1", "D1", "CSE-A", "CR1", student_count=50),
        Section("S2", "D1", "CSE-B", "CR2", student_count=50),
    ]
    subs = [Subject("BEEE", "EE23AES101", "BEEE", SubjectType.THEORY)]
    facs = [
        Faculty("F1", "Dr P Suresh", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1),
        Faculty("F2", "M Bala Murali", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1),
        Faculty("F3", "N M Girish Kumar", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1),
    ]
    eligs = {
        "F1": FacultyEligibility("F1", {"BEEE"}),
        "F2": FacultyEligibility("F2", {"BEEE"}),
        "F3": FacultyEligibility("F3", {"BEEE"}),
    }
    asgs = [
        CourseAssignment("A1", "BEEE", "S1", None, weekly_periods=1, block_size=1, co_faculty_ids=("F1", "F2")),
        CourseAssignment("A2", "BEEE", "S2", None, weekly_periods=1, block_size=1, co_faculty_ids=("F2", "F3")),
    ]

    res = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert res.schedule[0].start_period != res.schedule[1].start_period

    # Now make F2 unavailable at period 0 and 1, leaving only period 2 -> impossible for 2 sessions sharing F2
    avails = {"F2": FacultyAvailability("F2", {(0, 0), (0, 1)})}
    res_inf = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, avails, asgs).solve(time_limit_seconds=10.0)
    assert res_inf.status == SolverStatus.INFEASIBLE


def test_4_da_lib_reservations_without_faculty():
    tc = TimeGridConfig(days=[0], periods_per_day=3, break_periods=set())
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR1", student_count=None)]
    subs = [
        Subject("DS", "CS23AES201", "DS", SubjectType.THEORY),
        Subject("DA", "DA", "DA", SubjectType.THEORY),
        Subject("LIB", "LIB", "LIB", SubjectType.THEORY),
    ]
    facs = [Faculty("F1", "Dr M Vikram", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"DS"})}
    asgs = [
        CourseAssignment("A_DS", "DS", "S1", None, faculty_id="F1", weekly_periods=1, block_size=1),
        CourseAssignment("A_DA", "DA", "S1", None, weekly_periods=1, block_size=1, requires_faculty=False),
        CourseAssignment("A_LIB", "LIB", "S1", None, weekly_periods=1, block_size=1, requires_faculty=False),
    ]

    res = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert len(res.schedule) == 3
    # Distinct periods (no section overlap)
    assert len({s.start_period for s in res.schedule}) == 3
    da_lib = [s for s in res.schedule if s.subject_id in ("DA", "LIB")]
    assert all(s.faculty_id is None and s.faculty_ids == () for s in da_lib)
    # Faculty workload counts only DS (1), NOT DA/LIB
    assert res.validation_report.faculty_workload.get("F1", 0) == 1


def test_5_daily_5_period_faculty_limit():
    # 1 day with 6 teachable periods + 1 faculty with max_daily_periods=5, min_daily_free_periods=1:
    # 5 sessions fit; 6 sessions on 1 day must be INFEASIBLE.
    tc = TimeGridConfig(days=[0], periods_per_day=7, break_periods={3})
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR1", student_count=50)]
    subs = [Subject("DEVC", "MA23ABS201", "DEVC", SubjectType.THEORY)]
    facs = [Faculty("F1", "Mr K Siva Kumar", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"DEVC"})}

    asgs_5 = [CourseAssignment("A5", "DEVC", "S1", None, faculty_id="F1", weekly_periods=5, block_size=1)]
    res_ok = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs_5).solve(time_limit_seconds=10.0)
    assert res_ok.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res_ok.validation_report and res_ok.validation_report.is_valid

    asgs_6 = [CourseAssignment("A6", "DEVC", "S1", None, faculty_id="F1", weekly_periods=6, block_size=1)]
    res_fail = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs_6).solve(time_limit_seconds=10.0)
    assert res_fail.status == SolverStatus.INFEASIBLE


def test_6_weekly_30_period_faculty_limit():
    # 6 days * 6 teachable = 36 slots. Faculty with max_weekly_periods=30 across 2 sections:
    # 30 periods -> FEASIBLE/OPTIMAL; 31 periods -> INFEASIBLE.
    tc = _grid_6day()
    depts = [Department("D1", "CSE", "CSE")]
    secs = [
        Section("S1", "D1", "CSE-A", "CR1", student_count=50),
        Section("S2", "D1", "CSE-B", "CR2", student_count=50),
    ]
    subs = [Subject("DEVC", "MA23ABS201", "DEVC", SubjectType.THEORY)]
    facs = [Faculty("F1", "Faculty", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"DEVC"})}

    asgs_30 = [
        CourseAssignment("A1", "DEVC", "S1", None, faculty_id="F1", weekly_periods=15, block_size=1),
        CourseAssignment("A2", "DEVC", "S2", None, faculty_id="F1", weekly_periods=15, block_size=1),
    ]
    res_ok = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs_30).solve(time_limit_seconds=15.0)
    assert res_ok.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res_ok.validation_report and res_ok.validation_report.is_valid
    assert res_ok.validation_report.faculty_workload["F1"] == 30

    asgs_31 = [
        CourseAssignment("A1", "DEVC", "S1", None, faculty_id="F1", weekly_periods=16, block_size=1),
        CourseAssignment("A2", "DEVC", "S2", None, faculty_id="F1", weekly_periods=15, block_size=1),
    ]
    res_fail = TimetableOptimizer(tc, depts, secs, [], subs, facs, eligs, {}, asgs_31).solve(time_limit_seconds=10.0)
    assert res_fail.status == SolverStatus.INFEASIBLE


def test_7_lunch_break_consecutive_3h_labs_and_pending_capacity():
    tc = _grid_6day()
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR7201", student_count=None)]
    labs = [Laboratory("LAB_CP", "CP LAB", "CP_LAB", capacity=None)]
    subs = [Subject("DS_LAB", "CS23AES202", "Data Structures lab/Core Lab", SubjectType.PRACTICAL, required_lab_type="CP_LAB")]
    facs = [Faculty("F1", "Dr M Vikram", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"DS_LAB"})}
    asgs = [CourseAssignment("A_LAB", "DS_LAB", "S1", None, faculty_id="F1", weekly_periods=3, block_size=3)]

    res = TimetableOptimizer(tc, depts, secs, labs, subs, facs, eligs, {}, asgs).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert res.validation_report.capacity_validation_status == "PENDING"
    slot = res.schedule[0]
    assert slot.periods in ([0, 1, 2], [4, 5, 6])
    assert 3 not in slot.periods


def test_8_practical_sessions_without_physical_lab_room_allocation():
    tc = _grid_6day()
    depts = [Department("D1", "CSE", "CSE")]
    secs = [Section("S1", "D1", "CSE-A", "CR7201", student_count=None)]
    subs = [Subject("DS_LAB", "CS23AES202", "Data Structures lab/Core Lab", SubjectType.PRACTICAL, required_lab_type="CP_LAB")]
    facs = [Faculty("F1", "Dr M Vikram", "D1", max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1)]
    eligs = {"F1": FacultyEligibility("F1", {"DS_LAB"})}
    asgs = [CourseAssignment("A_LAB", "DS_LAB", "S1", None, faculty_id="F1", weekly_periods=3, block_size=3)]

    res = TimetableOptimizer(
        tc, depts, secs, [], subs, facs, eligs, {}, asgs, allocate_lab_rooms=False
    ).solve(time_limit_seconds=10.0)
    assert res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE)
    assert res.validation_report and res.validation_report.is_valid
    assert res.validation_report.capacity_validation_status == "NOT_APPLICABLE"
    slot = res.schedule[0]
    assert slot.lab_id is None
    assert slot.periods in ([0, 1, 2], [4, 5, 6])
