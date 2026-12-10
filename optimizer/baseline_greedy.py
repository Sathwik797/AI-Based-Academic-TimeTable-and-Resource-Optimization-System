"""
Baseline Greedy Timetable Scheduler for comparative benchmarking against OR-Tools CP-SAT.
Iteratively schedules sessions into the earliest conflict-free slot.
"""
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from optimizer.models import (
    Batch,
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
from optimizer.preprocessor import DataPreprocessor
from optimizer.validator import ScheduledSlot, TimetableValidator, ValidationReport


@dataclass
class GreedyResult:
    is_feasible: bool
    solve_time_seconds: float
    total_requested_sessions: int
    scheduled_sessions_count: int
    unplaced_sessions: List[str]
    schedule: List[ScheduledSlot]
    validation_report: Optional[ValidationReport]


class GreedyBaselineScheduler:
    """
    Greedy heuristic scheduler:
    1. Sorts sessions (practicals first, then theory).
    2. Sequentially searches for the first available slot (day, period) that
       satisfies all hard constraints (Section, Faculty, Lab, Availability, Breaks, Hours).
    3. If any session cannot find a valid slot, it records an unplaced session
       and marks the timetable as incomplete (infeasible).
    """
    def __init__(
        self,
        time_config: TimeGridConfig,
        departments: List[Department],
        sections: List[Section],
        laboratories: List[Laboratory],
        subjects: List[Subject],
        faculty: List[Faculty],
        faculty_eligibility: Dict[str, FacultyEligibility],
        faculty_availability: Dict[str, FacultyAvailability],
        assignments: List[CourseAssignment],
        batches: Optional[List[Batch]] = None,
        external_lab_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
    ):
        self.time_config = time_config
        self.departments = departments
        self.sections = {s.id: s for s in sections}
        self.batches = batches or []
        self.laboratories = {l.id: l for l in laboratories}
        self.subjects = {s.id: s for s in subjects}
        self.faculty = {f.id: f for f in faculty}
        self.faculty_eligibility = {k: v.eligible_subject_ids for k, v in faculty_eligibility.items()}
        self.faculty_availability = {k: v.unavailable_slots for k, v in faculty_availability.items()}
        self.assignments = assignments
        self.external_lab_blocks = external_lab_blocks or {}

        self.preprocessor = DataPreprocessor(
            time_config=self.time_config,
            sections=list(self.sections.values()),
            laboratories=list(self.laboratories.values()),
            subjects=list(self.subjects.values()),
            assignments=self.assignments,
            faculty_eligibility=faculty_eligibility,
            faculty_availability=faculty_availability,
            batches=self.batches,
            faculty=list(self.faculty.values()),
            external_lab_blocks=self.external_lab_blocks,
        )

    def schedule(self) -> GreedyResult:
        start_time = time.time()
        sessions = self.preprocessor.generate_sessions()

        # Heuristic order: Practicals (duration=2) first, then theory
        sorted_sessions = sorted(
            sessions,
            key=lambda s: (0 if s.subject_type == SubjectType.PRACTICAL else 1, s.subject_id)
        )

        schedule: List[ScheduledSlot] = []
        unplaced_sessions = []

        # Occupancy tracking grids
        section_whole_busy: Set[Tuple[str, int, int]] = set()
        section_any_batch_busy: Set[Tuple[str, int, int]] = set()
        batch_busy: Set[Tuple[str, str, int, int]] = set()
        faculty_busy: Set[Tuple[str, int, int]] = set()
        lab_busy: Set[Tuple[str, int, int]] = set()
        faculty_day_load: Dict[Tuple[str, int], int] = {}
        faculty_weekly_load: Dict[str, int] = {}

        non_break_periods = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]

        for s in sorted_sessions:
            placed = False
            valid_starts = self.preprocessor.get_valid_start_periods(s.duration)
            candidate_facs = self.preprocessor.get_eligible_faculty_ids(s.subject_id, s.faculty_id)

            # Candidate labs if practical
            candidate_labs = []
            if s.subject_type == SubjectType.PRACTICAL:
                candidate_labs = [
                    lab for lab in self.laboratories.values()
                    if lab.lab_type == s.required_lab_type and lab.capacity >= s.student_count
                ]

            for d in self.time_config.days:
                if placed:
                    break
                for p in valid_starts:
                    # Check intervals: [p, p + duration - 1]
                    interval = list(range(p, p + s.duration))

                    # 1. Section / Batch availability (H1)
                    if s.batch_id is None:
                        if any((s.section_id, d, slot) in section_whole_busy or (s.section_id, d, slot) in section_any_batch_busy for slot in interval):
                            continue
                    else:
                        if any((s.section_id, d, slot) in section_whole_busy or (s.section_id, s.batch_id, d, slot) in batch_busy for slot in interval):
                            continue

                    # 2. Find an eligible, available faculty respecting workload caps
                    assigned_fac_id = None
                    for fac_id in candidate_facs:
                        unavail_slots = self.faculty_availability.get(fac_id, set())
                        if any((fac_id, d, slot) in faculty_busy for slot in interval):
                            continue
                        if any((d, slot) in unavail_slots for slot in interval):
                            continue
                        fac_obj = self.faculty.get(fac_id)
                        cur_w = faculty_weekly_load.get(fac_id, 0)
                        cur_d = faculty_day_load.get((fac_id, d), 0)
                        if fac_obj:
                            if fac_obj.max_weekly_periods is not None and cur_w + s.duration > fac_obj.max_weekly_periods:
                                continue
                            if fac_obj.max_daily_periods is not None and cur_d + s.duration > fac_obj.max_daily_periods:
                                continue
                            if fac_obj.min_daily_free_periods > 0:
                                avail_nb = sum(1 for nb in non_break_periods if (d, nb) not in unavail_slots)
                                if cur_d + s.duration > max(0, avail_nb - fac_obj.min_daily_free_periods):
                                    continue
                        assigned_fac_id = fac_id
                        break

                    if not assigned_fac_id:
                        continue

                    # 3. Lab availability (if practical)
                    assigned_lab_id = None
                    if s.subject_type == SubjectType.PRACTICAL:
                        for lab in candidate_labs:
                            ext_lab_unavail = self.external_lab_blocks.get(lab.id, set())
                            if not any((lab.id, d, slot) in lab_busy or (d, slot) in ext_lab_unavail for slot in interval):
                                assigned_lab_id = lab.id
                                break
                        if not assigned_lab_id:
                            # No lab free in this period
                            continue

                    # If all hard constraints pass, place session here!
                    for slot in interval:
                        if s.batch_id is None:
                            section_whole_busy.add((s.section_id, d, slot))
                        else:
                            section_any_batch_busy.add((s.section_id, d, slot))
                            batch_busy.add((s.section_id, s.batch_id, d, slot))
                        faculty_busy.add((assigned_fac_id, d, slot))
                        if assigned_lab_id:
                            lab_busy.add((assigned_lab_id, d, slot))

                    faculty_day_load[(assigned_fac_id, d)] = faculty_day_load.get((assigned_fac_id, d), 0) + s.duration
                    faculty_weekly_load[assigned_fac_id] = faculty_weekly_load.get(assigned_fac_id, 0) + s.duration

                    slot_obj = ScheduledSlot(
                        session_id=s.id,
                        assignment_id=s.assignment_id,
                        subject_id=s.subject_id,
                        section_id=s.section_id,
                        faculty_id=assigned_fac_id,
                        day=d,
                        start_period=p,
                        duration=s.duration,
                        periods=interval,
                        subject_type=s.subject_type,
                        classroom_id=s.fixed_classroom_id,
                        lab_id=assigned_lab_id,
                        batch_id=s.batch_id,
                    )
                    schedule.append(slot_obj)
                    placed = True
                    break

            if not placed:
                unplaced_sessions.append(s.id)

        elapsed = time.time() - start_time
        is_feasible = (len(unplaced_sessions) == 0)

        # Run independent validator
        validator = TimetableValidator(
            time_config=self.time_config,
            sessions=sessions,
            sections=list(self.sections.values()),
            laboratories=list(self.laboratories.values()),
            subjects=list(self.subjects.values()),
            faculty_availability=self.faculty_availability,
            faculty_eligibility=self.faculty_eligibility,
            faculty=list(self.faculty.values()),
            external_lab_blocks=self.external_lab_blocks,
        )
        validation_report = validator.validate(schedule)

        return GreedyResult(
            is_feasible=is_feasible,
            solve_time_seconds=elapsed,
            total_requested_sessions=len(sessions),
            scheduled_sessions_count=len(schedule),
            unplaced_sessions=unplaced_sessions,
            schedule=schedule,
            validation_report=validation_report,
        )
