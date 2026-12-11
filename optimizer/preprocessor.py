"""
Preprocesses academic entities into atomic schedulable units and verifies input validity.
"""
from typing import Dict, List, Optional, Set, Tuple
from optimizer.models import (
    Batch,
    CourseAssignment,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    SchedulableSession,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)


class DataPreprocessor:
    def __init__(
        self,
        time_config: TimeGridConfig,
        sections: List[Section],
        laboratories: List[Laboratory],
        subjects: List[Subject],
        assignments: List[CourseAssignment],
        faculty_eligibility: Dict[str, FacultyEligibility],
        faculty_availability: Dict[str, FacultyAvailability],
        batches: Optional[List[Batch]] = None,
        faculty: Optional[List[Faculty]] = None,
        external_lab_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
        allocate_lab_rooms: bool = True,
        external_faculty_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
    ):
        self.time_config = time_config
        self.sections = {s.id: s for s in sections}
        self.batches = {b.id: b for b in (batches or [])}
        self.laboratories = {l.id: l for l in laboratories}
        self.subjects = {s.id: s for s in subjects}
        self.assignments = assignments
        self.faculty_eligibility = faculty_eligibility
        self.faculty_availability = faculty_availability
        self.faculty = {f.id: f for f in (faculty or [])}
        self.external_lab_blocks = external_lab_blocks or {}
        self.allocate_lab_rooms = allocate_lab_rooms
        self.external_faculty_blocks = external_faculty_blocks or {}

    def get_eligible_faculty_ids(self, subject_id: str, pinned_faculty_id: Optional[str] = None) -> List[str]:
        """Returns eligible faculty IDs for a subject (or pinned faculty if legacy assignment)."""
        if pinned_faculty_id is not None:
            return [pinned_faculty_id]
        eligible = [
            fac_id
            for fac_id, elig in self.faculty_eligibility.items()
            if subject_id in elig.eligible_subject_ids
            and (not self.faculty or fac_id in self.faculty)
        ]
        return sorted(eligible)

    def validate_inputs(self) -> List[str]:
        """
        Validates input integrity before CP-SAT modeling.
        Returns a list of validation error messages, or an empty list if valid.
        """
        errors = []

        # 0. Check time-grid configuration validity (G)
        if not self.time_config.days or self.time_config.periods_per_day <= 0:
            errors.append(
                "Invalid time configuration: working days and periods_per_day must be positive."
            )
            return errors
        non_break = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]
        if not non_break:
            errors.append(
                "Invalid time configuration: all periods are marked as break periods; 0 teaching periods remain."
            )
            return errors

        # 1. Check subject eligibility (H3 prerequisite check)
        for asg in self.assignments:
            if not asg.requires_faculty:
                continue
            if asg.co_faculty_ids:
                team = list(dict.fromkeys(([asg.faculty_id] if asg.faculty_id else []) + list(asg.co_faculty_ids)))
                for fac_id in team:
                    elig = self.faculty_eligibility.get(fac_id)
                    if not elig or asg.subject_id not in elig.eligible_subject_ids:
                        errors.append(
                            f"Co-teaching faculty {fac_id} is not eligible to teach subject {asg.subject_id} in assignment {asg.id} (Constraint H3)."
                        )
            elif asg.faculty_id is not None:
                elig = self.faculty_eligibility.get(asg.faculty_id)
                if not elig or asg.subject_id not in elig.eligible_subject_ids:
                    errors.append(
                        f"Faculty {asg.faculty_id} is not eligible to teach subject {asg.subject_id} in assignment {asg.id} (Constraint H3)."
                    )
            else:
                eligible_facs = self.get_eligible_faculty_ids(asg.subject_id)
                if not eligible_facs:
                    errors.append(
                        f"Subject {asg.subject_id} in assignment {asg.id} has no eligible faculty members configured (Constraint H3)."
                    )

        # 1b. Check faculty workload limits validity
        for fac in self.faculty.values():
            if fac.max_daily_periods is not None and fac.max_daily_periods < 0:
                errors.append(f"Faculty {fac.id} has invalid max_daily_periods={fac.max_daily_periods}.")
            if fac.max_weekly_periods is not None and fac.max_weekly_periods < 0:
                errors.append(f"Faculty {fac.id} has invalid max_weekly_periods={fac.max_weekly_periods}.")
            if fac.min_daily_free_periods < 0:
                errors.append(f"Faculty {fac.id} has invalid min_daily_free_periods={fac.min_daily_free_periods}.")

        # 2. Check lab suitability & capacity (H7, H8 prerequisite check)
        for asg in self.assignments:
            sub = self.subjects.get(asg.subject_id)
            if not sub:
                errors.append(f"Subject {asg.subject_id} not found in assignment {asg.id}.")
                continue

            if self.allocate_lab_rooms and sub.subject_type == SubjectType.PRACTICAL:
                sec = self.sections.get(asg.section_id)
                if asg.batch_id:
                    batch = self.batches.get(asg.batch_id)
                    if not batch or batch.section_id != asg.section_id:
                        errors.append(
                            f"Batch {asg.batch_id} not found or does not belong to section {asg.section_id} in assignment {asg.id}."
                        )
                        continue
                    student_count = batch.student_count
                else:
                    student_count = sec.student_count if sec else 50
                # Find if at least one compatible lab exists
                compatible_labs = [
                    lab for lab in self.laboratories.values()
                    if lab.lab_type == sub.required_lab_type
                    and (lab.capacity is None or student_count is None or lab.capacity >= student_count)
                ]
                if not compatible_labs:
                    errors.append(
                        f"Practical subject {sub.name} (type: {sub.required_lab_type}, students: {student_count}) "
                        f"has no compatible laboratory meeting capacity (Constraints H7, H8)."
                    )

        # 3. Check section classroom mapping
        for sec in self.sections.values():
            if not sec.fixed_classroom_id:
                errors.append(f"Section {sec.name} does not have a designated fixed classroom (Constraint H10).")

        # 4. Check block size validity
        for asg in self.assignments:
            if asg.weekly_periods % asg.block_size != 0:
                errors.append(
                    f"Assignment {asg.id} weekly periods ({asg.weekly_periods}) is not divisible by block size ({asg.block_size})."
                )

        return errors

    def generate_sessions(self) -> List[SchedulableSession]:
        """
        Decomposes CourseAssignments into atomic SchedulableSessions.
        - Theory with 4 weekly periods (block=1) -> four 1-period sessions.
        - Practical with 2 weekly periods (block=2) -> one 2-period session.
        """
        sessions = []
        for asg in self.assignments:
            sub = self.subjects[asg.subject_id]
            sec = self.sections[asg.section_id]
            if asg.batch_id and asg.batch_id in self.batches:
                student_count = self.batches[asg.batch_id].student_count
            else:
                student_count = sec.student_count
            num_blocks = asg.weekly_periods // asg.block_size

            for i in range(num_blocks):
                session_id = f"{asg.id}_S{i+1}"
                session = SchedulableSession(
                    id=session_id,
                    assignment_id=asg.id,
                    subject_id=asg.subject_id,
                    section_id=asg.section_id,
                    batch_id=asg.batch_id,
                    faculty_id=asg.faculty_id,
                    duration=asg.block_size,
                    subject_type=sub.subject_type,
                    required_lab_type=sub.required_lab_type,
                    student_count=student_count,
                    fixed_classroom_id=sec.fixed_classroom_id,
                    co_faculty_ids=asg.co_faculty_ids,
                    requires_faculty=asg.requires_faculty,
                )
                sessions.append(session)
        return sessions

    def get_valid_start_periods(self, duration: int) -> List[int]:
        """
        Returns all valid period indices where a session of given duration can start
        without crossing into breaks (H12) or past the end of the day (H11).
        """
        valid_starts = []
        for p in range(self.time_config.periods_per_day):
            end_period = p + duration - 1
            if end_period >= self.time_config.periods_per_day:
                continue
            # Check if any period in [p, end_period] is a break
            spans_break = any(period in self.time_config.break_periods for period in range(p, end_period + 1))
            if not spans_break:
                valid_starts.append(p)
        return valid_starts

