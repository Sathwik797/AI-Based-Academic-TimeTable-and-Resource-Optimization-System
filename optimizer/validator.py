"""
Extracts solver results into structured Timetable entries and provides
an independent, ground-truth verification engine that checks H1 to H13.
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from optimizer.models import (
    Faculty,
    Laboratory,
    SchedulableSession,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)


@dataclass
class ScheduledSlot:
    session_id: str
    assignment_id: str
    subject_id: str
    section_id: str
    faculty_id: Optional[str]
    day: int
    start_period: int
    duration: int
    periods: List[int]
    subject_type: SubjectType
    classroom_id: str
    lab_id: Optional[str]
    batch_id: Optional[str] = None
    faculty_ids: Tuple[str, ...] = ()


@dataclass
class ValidationReport:
    is_valid: bool
    hard_violations_count: int
    violation_details: List[str]
    total_slots_scheduled: int
    lab_utilization: Dict[str, int]
    faculty_workload: Dict[str, int]
    capacity_validation_status: str = "PASSED"


class TimetableValidator:
    """
    Independent verification engine.
    Does NOT depend on solver internal state.
    Inspects the extracted schedule matrix to verify compliance with H1-H13.
    """
    def __init__(
        self,
        time_config: TimeGridConfig,
        sessions: List[SchedulableSession],
        sections: List[Section],
        laboratories: List[Laboratory],
        subjects: List[Subject],
        faculty_availability: Dict[str, Set[Tuple[int, int]]],
        faculty_eligibility: Dict[str, Set[str]],
        faculty: Optional[List[Faculty]] = None,
        external_lab_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
        allocate_lab_rooms: bool = True,
    ):
        self.time_config = time_config
        self.sessions = {s.id: s for s in sessions}
        self.sections = {sec.id: sec for sec in sections}
        self.laboratories = {lab.id: lab for lab in laboratories}
        self.subjects = {sub.id: sub for sub in subjects}
        self.faculty_availability = faculty_availability
        self.faculty_eligibility = faculty_eligibility
        self.faculty_map: Dict[str, Faculty] = {f.id: f for f in (faculty or [])}
        self.external_lab_blocks = external_lab_blocks or {}
        self.allocate_lab_rooms = allocate_lab_rooms

    def validate(self, schedule: List[ScheduledSlot], allow_partial: bool = False) -> ValidationReport:
        violations = []

        # 1. Check Completeness & Session Identity (H5, H13)
        scheduled_session_ids = [slot.session_id for slot in schedule]
        scheduled_id_set = set(scheduled_session_ids)
        expected_id_set = set(self.sessions.keys())
        if len(scheduled_session_ids) != len(scheduled_id_set):
            violations.append("[H5] Duplicate session_id found in schedule.")
        unknown_ids = sorted(scheduled_id_set - expected_id_set)
        if unknown_ids:
            violations.append(f"[H5-UNKNOWN] Unknown session_id(s) in schedule: {unknown_ids}")
        if not allow_partial:
            missing_ids = sorted(expected_id_set - scheduled_id_set)
            if missing_ids or len(scheduled_session_ids) != len(self.sessions):
                violations.append(
                    f"[H13] Incomplete schedule: {len(scheduled_session_ids)} sessions scheduled out of {len(self.sessions)} expected (missing: {missing_ids[:5]})."
                )

        # 1b. Check Session Metadata Integrity
        for slot in schedule:
            sess_obj = self.sessions.get(slot.session_id)
            if sess_obj:
                if slot.subject_id != sess_obj.subject_id:
                    violations.append(f"[H5-META] Session {slot.session_id} subject_id {slot.subject_id} != expected {sess_obj.subject_id}.")
                if slot.section_id != sess_obj.section_id:
                    violations.append(f"[H5-META] Session {slot.session_id} section_id {slot.section_id} != expected {sess_obj.section_id}.")
                if slot.duration != sess_obj.duration:
                    violations.append(f"[H5-META] Session {slot.session_id} duration {slot.duration} != expected {sess_obj.duration}.")

        # 2. Check Working Days, Working Hours, Periods Consistency & Breaks (H11, H12)
        configured_days = set(self.time_config.days)
        for slot in schedule:
            if slot.day not in configured_days:
                violations.append(f"[H11-DAY] Session {slot.session_id} scheduled on non-working day {slot.day}.")
            if slot.duration <= 0 or slot.start_period < 0:
                violations.append(f"[H11] Session {slot.session_id} has invalid start_period={slot.start_period} or duration={slot.duration}.")
            else:
                expected_periods = list(range(slot.start_period, slot.start_period + slot.duration))
                if slot.periods != expected_periods:
                    violations.append(
                        f"[H9] Session {slot.session_id} periods {slot.periods} != expected contiguous {expected_periods}."
                    )
            for p in slot.periods:
                if p < 0 or p >= self.time_config.periods_per_day:
                    violations.append(f"[H11] Session {slot.session_id} scheduled outside working periods: period {p}.")
                if p in self.time_config.break_periods:
                    violations.append(f"[H12] Session {slot.session_id} scheduled during break period {p} on day {slot.day}.")

        # 3. Check Section & Batch Non-Overlap (H1)
        # Whole-section sessions (batch_id is None) conflict with any other session in the section.
        # Batch-specific sessions conflict with whole-section sessions and same-batch sessions,
        # but distinct batches of the same section may run in parallel.
        whole_section_grid: Dict[Tuple[str, int, int], List[str]] = {}
        batch_grid: Dict[Tuple[str, str, int, int], List[str]] = {}
        any_batch_at_slot: Dict[Tuple[str, int, int], List[str]] = {}

        for slot in schedule:
            sess_obj = self.sessions.get(slot.session_id)
            effective_batch_id = slot.batch_id if slot.batch_id is not None else (sess_obj.batch_id if sess_obj else None)
            for p in slot.periods:
                if effective_batch_id is None:
                    key = (slot.section_id, slot.day, p)
                    whole_section_grid.setdefault(key, []).append(slot.session_id)
                else:
                    b_key = (slot.section_id, effective_batch_id, slot.day, p)
                    batch_grid.setdefault(b_key, []).append(slot.session_id)
                    any_batch_at_slot.setdefault((slot.section_id, slot.day, p), []).append(slot.session_id)

        for (sec_id, d, p), sess_list in whole_section_grid.items():
            if len(sess_list) > 1:
                violations.append(
                    f"[H1] Section clash: Section {sec_id} has {len(sess_list)} simultaneous classes on day {d}, period {p}: {sess_list}"
                )
            if (sec_id, d, p) in any_batch_at_slot:
                violations.append(
                    f"[H1] Section/Batch clash: Section {sec_id} has whole-section {sess_list} overlapping batch sessions {any_batch_at_slot[(sec_id, d, p)]} on day {d}, period {p}"
                )

        for (sec_id, b_id, d, p), sess_list in batch_grid.items():
            if len(sess_list) > 1:
                violations.append(
                    f"[H1] Batch clash: Section {sec_id} batch {b_id} has {len(sess_list)} simultaneous classes on day {d}, period {p}: {sess_list}"
                )

        # 4. Check Global Faculty Non-Overlap (H2) & Assignment Integrity (H5 / Co-Teaching / No-Faculty)
        def _slot_faculty_ids(slot: ScheduledSlot) -> Tuple[str, ...]:
            if slot.faculty_ids:
                return tuple(slot.faculty_ids)
            return (slot.faculty_id,) if slot.faculty_id else ()

        faculty_grid: Dict[Tuple[str, int, int], List[str]] = {}
        for slot in schedule:
            fac_ids = _slot_faculty_ids(slot)
            sess_obj = self.sessions.get(slot.session_id)
            if sess_obj and not sess_obj.requires_faculty:
                if fac_ids:
                    violations.append(
                        f"[H5-NOFAC] Reservation {slot.session_id} has requires_faculty=False but was assigned faculty {fac_ids}."
                    )
                continue
            if sess_obj and sess_obj.co_faculty_ids:
                expected_team = set(([sess_obj.faculty_id] if sess_obj.faculty_id else []) + list(sess_obj.co_faculty_ids))
                if set(fac_ids) != expected_team:
                    violations.append(
                        f"[H3-CO] Co-teaching session {slot.session_id} faculty mismatch: expected {sorted(expected_team)}, got {sorted(set(fac_ids))}."
                    )
            elif sess_obj and sess_obj.faculty_id is not None:
                if tuple(fac_ids) != (sess_obj.faculty_id,):
                    violations.append(
                        f"[H3-PIN] Session {slot.session_id} pinned to {sess_obj.faculty_id}, got {fac_ids}."
                    )
            elif not fac_ids:
                violations.append(f"[H5] Session {slot.session_id} has no assigned faculty.")

            for fac_id in fac_ids:
                for p in slot.periods:
                    key = (fac_id, slot.day, p)
                    faculty_grid.setdefault(key, []).append(slot.session_id)

        for (fac_id, d, p), sess_list in faculty_grid.items():
            if len(sess_list) > 1:
                violations.append(
                    f"[H2] Global faculty clash: Faculty {fac_id} has {len(sess_list)} simultaneous classes on day {d}, period {p}: {sess_list}"
                )

        # 5. Check Faculty Availability (H4)
        for slot in schedule:
            for fac_id in _slot_faculty_ids(slot):
                unavail = self.faculty_availability.get(fac_id, set())
                for p in slot.periods:
                    if (slot.day, p) in unavail:
                        violations.append(
                            f"[H4] Faculty availability violated: Faculty {fac_id} is scheduled on day {slot.day}, period {p} when unavailable."
                        )

        # 6. Check Faculty Eligibility (H3)
        for slot in schedule:
            for fac_id in _slot_faculty_ids(slot):
                eligible_subs = self.faculty_eligibility.get(fac_id, set())
                if slot.subject_id not in eligible_subs:
                    violations.append(
                        f"[H3] Faculty eligibility violated: Faculty {fac_id} is not qualified for subject {slot.subject_id}."
                    )

        # 7. Check Shared Lab Non-Overlap & Suitability (H6, H7, H8)
        capacity_validation_status = "PASSED" if self.allocate_lab_rooms else "NOT_APPLICABLE"
        lab_grid: Dict[Tuple[str, int, int], List[str]] = {}
        for slot in schedule:
            if self.allocate_lab_rooms and slot.subject_type == SubjectType.PRACTICAL:
                if not slot.lab_id:
                    violations.append(f"[H7] Practical session {slot.session_id} has no assigned laboratory.")
                    continue
                lab = self.laboratories.get(slot.lab_id)
                sub = self.subjects.get(slot.subject_id)
                sec = self.sections.get(slot.section_id)

                if not lab:
                    violations.append(f"[H7] Assigned lab {slot.lab_id} does not exist.")
                    continue

                # Suitability (H7)
                if sub and lab.lab_type != sub.required_lab_type:
                    violations.append(
                        f"[H7] Lab type mismatch: Lab {lab.id} (type {lab.lab_type}) does not match required {sub.required_lab_type}."
                    )

                # Capacity (H8)
                sess_obj = self.sessions.get(slot.session_id)
                required_cap = sess_obj.student_count if sess_obj else (sec.student_count if sec else None)
                if lab.capacity is None or required_cap is None:
                    capacity_validation_status = "PENDING"
                elif lab.capacity < required_cap:
                    violations.append(
                        f"[H8] Lab capacity exceeded: Lab {lab.id} capacity {lab.capacity} < students {required_cap}."
                    )

                ext_lab_unavail = self.external_lab_blocks.get(slot.lab_id, set())
                for p in slot.periods:
                    if (slot.day, p) in ext_lab_unavail:
                        violations.append(
                            f"[H6-CROSS] Shared laboratory {slot.lab_id} is already committed to another branch on day {slot.day}, period {p}."
                        )
                    key = (slot.lab_id, slot.day, p)
                    lab_grid.setdefault(key, []).append(slot.session_id)

        for (lab_id, d, p), sess_list in lab_grid.items():
            if len(sess_list) > 1:
                violations.append(
                    f"[H6] Shared laboratory clash: Lab {lab_id} double-booked on day {d}, period {p}: {sess_list}"
                )

        # 8. Check Consecutive Practicals (H9)
        for slot in schedule:
            if slot.duration > 1:
                expected_periods = list(range(slot.start_period, slot.start_period + slot.duration))
                if slot.periods != expected_periods:
                    violations.append(
                        f"[H9] Practical session {slot.session_id} is not consecutive: {slot.periods} vs expected {expected_periods}"
                    )

        # 9. Fixed Classroom Integrity (H10)
        for slot in schedule:
            sec = self.sections.get(slot.section_id)
            if sec and slot.classroom_id != sec.fixed_classroom_id:
                violations.append(
                    f"[H10] Classroom changed: Session {slot.session_id} used {slot.classroom_id} instead of section fixed {sec.fixed_classroom_id}."
                )

        # Metrics computation & Hard Faculty Workload Limits (Step 1B)
        lab_utilization = {lab.id: 0 for lab in self.laboratories.values()}
        for slot in schedule:
            if slot.lab_id and slot.lab_id in lab_utilization:
                lab_utilization[slot.lab_id] += slot.duration

        faculty_workload: Dict[str, int] = {}
        faculty_day_periods: Dict[Tuple[str, int], Set[int]] = {}
        for slot in schedule:
            for fac_id in _slot_faculty_ids(slot):
                faculty_workload[fac_id] = faculty_workload.get(fac_id, 0) + slot.duration
                for p in slot.periods:
                    faculty_day_periods.setdefault((fac_id, slot.day), set()).add(p)

        non_break_periods = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]
        for fac_id, fac_obj in self.faculty_map.items():
            weekly_load = faculty_workload.get(fac_id, 0)
            if fac_obj.max_weekly_periods is not None and weekly_load > fac_obj.max_weekly_periods:
                violations.append(
                    f"[H-WORKLOAD-WEEK] Faculty {fac_id} weekly load {weekly_load} exceeds max_weekly_periods {fac_obj.max_weekly_periods}."
                )
            unavail = self.faculty_availability.get(fac_id, set())
            for d in self.time_config.days:
                taught_periods = faculty_day_periods.get((fac_id, d), set())
                # Exclude break periods (breaks never count as teaching periods)
                day_load = sum(1 for p in taught_periods if p not in self.time_config.break_periods)
                if fac_obj.max_daily_periods is not None and day_load > fac_obj.max_daily_periods:
                    violations.append(
                        f"[H-WORKLOAD-DAY] Faculty {fac_id} day {d} load {day_load} exceeds max_daily_periods {fac_obj.max_daily_periods}."
                    )
                if fac_obj.min_daily_free_periods > 0 and day_load > 0:
                    genuine_free = sum(
                        1 for p in non_break_periods
                        if p not in taught_periods and (d, p) not in unavail
                    )
                    if genuine_free < fac_obj.min_daily_free_periods:
                        violations.append(
                            f"[H-FREE-PERIOD] Faculty {fac_id} on day {d} has {genuine_free} free teaching periods (< required {fac_obj.min_daily_free_periods})."
                        )

        return ValidationReport(
            is_valid=(len(violations) == 0),
            hard_violations_count=len(violations),
            violation_details=violations,
            total_slots_scheduled=len(schedule),
            lab_utilization=lab_utilization,
            faculty_workload=faculty_workload,
            capacity_validation_status=capacity_validation_status,
        )

