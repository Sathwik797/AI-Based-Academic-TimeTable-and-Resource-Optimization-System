"""
Data structures for the Academic Timetable Optimization Engine.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple


class SubjectType(str, Enum):
    THEORY = "THEORY"
    PRACTICAL = "PRACTICAL"


@dataclass(frozen=True)
class Department:
    id: str
    name: str
    code: str


@dataclass(frozen=True)
class Classroom:
    """Fixed classroom permanently associated with a section."""
    id: str
    name: str
    capacity: int


@dataclass(frozen=True)
class Section:
    """
    Academic section (e.g. CSE 3A).
    Note: fixed_classroom_id directly identifies the classroom permanently assigned to this section.
    Regular classrooms are NOT optimization variables.
    """
    id: str
    department_id: str
    name: str
    fixed_classroom_id: str
    student_count: Optional[int] = 50


@dataclass(frozen=True)
class Batch:
    """Student group within a section for practical/lab divisions."""
    id: str
    section_id: str
    name: str
    student_count: Optional[int] = 25


@dataclass(frozen=True)
class Laboratory:
    """
    Shared limited resource.
    Must be allocated by CP-SAT subject to non-overlap, capacity, and suitability.
    """
    id: str
    name: str
    lab_type: str
    capacity: Optional[int] = 60


@dataclass(frozen=True)
class Subject:
    id: str
    code: str
    name: str
    subject_type: SubjectType
    required_lab_type: Optional[str] = None


@dataclass(frozen=True)
class Faculty:
    id: str
    name: str
    department_id: str  # Home department; faculty can be scheduled cross-department
    max_daily_periods: Optional[int] = None
    max_weekly_periods: Optional[int] = None
    min_daily_free_periods: int = 1


@dataclass
class FacultyAvailability:
    faculty_id: str
    # Set of unavailable (day, period) coordinates (0-indexed)
    unavailable_slots: Set[Tuple[int, int]] = field(default_factory=set)


@dataclass
class FacultyEligibility:
    faculty_id: str
    eligible_subject_ids: Set[str] = field(default_factory=set)


@dataclass(frozen=True)
class CourseAssignment:
    """
    Associates a subject with a section (or batch) and weekly period requirements.
    faculty_id is optional: when None, the CP-SAT optimizer selects an eligible faculty member.
    """
    id: str
    subject_id: str
    section_id: str
    batch_id: Optional[str]  # None if the full section attends together
    faculty_id: Optional[str] = None
    weekly_periods: int = 1  # Total periods per week
    block_size: int = 1      # 1 for standard theory; 2 for 2-hour consecutive lab
    co_faculty_ids: Tuple[str, ...] = ()  # Non-empty for simultaneous multi-faculty co-teaching
    requires_faculty: bool = True         # False for no-faculty section reservations (e.g. DA, LIB)


@dataclass(frozen=True)
class TimeGridConfig:
    """Defines the working schedule structure."""
    days: List[int]          # e.g., [0, 1, 2, 3, 4] for Mon-Fri
    periods_per_day: int     # e.g., 7 periods (0 to 6)
    break_periods: Set[int]  # e.g., {3} for lunch break at period index 3


@dataclass(frozen=True)
class SoftConstraintWeights:
    """Weights for soft constraints (S1 to S8) in the objective function."""
    w_faculty_gaps: int = 8             # S1: avoid idle periods between faculty classes
    w_consecutive_workload: int = 6     # S2: avoid > 3 consecutive teaching periods
    w_daily_workload_balance: int = 5   # S3: avoid overload (> 4 periods/day)
    w_weekly_workload_balance: int = 3  # S4: balance faculty load across days
    w_subject_distribution: int = 7     # S5: spread subject sessions across different days
    w_undesirable_slots: int = 2        # S6: avoid designated undesirable slots
    w_lab_fragmentation: int = 4        # S7: avoid fragmented lab schedules
    w_section_gaps: int = 6             # S8: avoid idle gaps for student sections


@dataclass
class SchedulableSession:
    """
    An atomic schedulable unit in CP-SAT.
    A CourseAssignment with weekly_periods=4 and block_size=1 decomposes into four 1-period sessions.
    A CourseAssignment with weekly_periods=2 and block_size=2 decomposes into one 2-period session.
    """
    id: str
    assignment_id: str
    subject_id: str
    section_id: str
    batch_id: Optional[str]
    faculty_id: Optional[str]
    duration: int
    subject_type: SubjectType
    required_lab_type: Optional[str]
    student_count: Optional[int]
    fixed_classroom_id: str
    co_faculty_ids: Tuple[str, ...] = ()
    requires_faculty: bool = True

