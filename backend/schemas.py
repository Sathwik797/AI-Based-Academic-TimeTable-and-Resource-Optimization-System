"""
Pydantic schemas for the AI-Based Academic Timetable System.
Validates input requests and structures API responses.
"""
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Set
from pydantic import BaseModel, ConfigDict, Field


class SubjectTypeEnum(str, Enum):
    THEORY = "THEORY"
    PRACTICAL = "PRACTICAL"


# --- Department ---
class DepartmentBase(BaseModel):
    code: str = Field(..., max_length=16, description="Department code, e.g. CSE")
    name: str = Field(..., max_length=128, description="Department name")


class DepartmentCreate(DepartmentBase):
    id: str


class DepartmentRead(DepartmentBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class DepartmentUpdate(BaseModel):
    code: Optional[str] = Field(None, max_length=16)
    name: Optional[str] = Field(None, max_length=128)


# --- Academic Year ---
class AcademicYearBase(BaseModel):
    department_id: str
    year_number: int
    semester: int
    academic_term: str
    regulation: Optional[str] = None


class AcademicYearCreate(AcademicYearBase):
    id: str


class AcademicYearRead(AcademicYearBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class AcademicYearUpdate(BaseModel):
    department_id: Optional[str] = None
    year_number: Optional[int] = None
    semester: Optional[int] = None
    academic_term: Optional[str] = None
    regulation: Optional[str] = None


# --- Classroom ---
class ClassroomBase(BaseModel):
    name: str
    capacity: int


class ClassroomCreate(ClassroomBase):
    id: str


class ClassroomRead(ClassroomBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class ClassroomUpdate(BaseModel):
    name: Optional[str] = None
    capacity: Optional[int] = None


# --- Section ---
class SectionBase(BaseModel):
    department_id: str
    academic_year_id: str
    name: str
    student_count: int
    fixed_classroom_id: str


class SectionCreate(SectionBase):
    id: str


class SectionRead(SectionBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class SectionUpdate(BaseModel):
    department_id: Optional[str] = None
    academic_year_id: Optional[str] = None
    name: Optional[str] = None
    student_count: Optional[int] = None
    fixed_classroom_id: Optional[str] = None


# --- Batch ---
class BatchBase(BaseModel):
    section_id: str
    name: str
    student_count: int


class BatchCreate(BatchBase):
    id: str


class BatchRead(BatchBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


# --- Laboratory ---
class LaboratoryBase(BaseModel):
    name: str
    lab_type: str
    capacity: int


class LaboratoryCreate(LaboratoryBase):
    id: str


class LaboratoryRead(LaboratoryBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class LaboratoryUpdate(BaseModel):
    name: Optional[str] = None
    lab_type: Optional[str] = None
    capacity: Optional[int] = None


# --- Subject ---
class SubjectBase(BaseModel):
    code: str
    name: str
    subject_type: SubjectTypeEnum
    required_lab_type: Optional[str] = None


class SubjectCreate(SubjectBase):
    id: str


class SubjectRead(SubjectBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class SubjectUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    subject_type: Optional[SubjectTypeEnum] = None
    required_lab_type: Optional[str] = None


# --- Faculty ---
class FacultyBase(BaseModel):
    name: str
    email: str
    department_id: str
    max_daily_periods: Optional[int] = None
    max_weekly_periods: Optional[int] = None
    min_daily_free_periods: int = 1


class FacultyCreate(FacultyBase):
    id: str


class FacultyRead(FacultyBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class FacultyUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    department_id: Optional[str] = None
    max_daily_periods: Optional[int] = None
    max_weekly_periods: Optional[int] = None
    min_daily_free_periods: Optional[int] = None


# --- Faculty Eligibility ---
class FacultyEligibilityBase(BaseModel):
    faculty_id: str
    subject_id: str


class FacultyEligibilityCreate(FacultyEligibilityBase):
    id: str


class FacultyEligibilityRead(FacultyEligibilityBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


# --- Faculty Availability ---
class FacultyAvailabilityBase(BaseModel):
    faculty_id: str
    day: int
    period: int
    is_available: bool = False


class FacultyAvailabilityCreate(FacultyAvailabilityBase):
    id: str


class FacultyAvailabilityRead(FacultyAvailabilityBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


# --- Course Assignment ---
class CourseAssignmentBase(BaseModel):
    subject_id: str
    section_id: str
    batch_id: Optional[str] = None
    faculty_id: Optional[str] = None
    weekly_periods: int
    block_size: int = 1
    requires_faculty: bool = True
    co_faculty_ids: List[str] = []


class CourseAssignmentCreate(CourseAssignmentBase):
    id: str


class CourseAssignmentRead(BaseModel):
    id: str
    subject_id: str
    section_id: str
    batch_id: Optional[str] = None
    faculty_id: Optional[str] = None
    weekly_periods: int
    block_size: int = 1
    requires_faculty: bool = True
    co_faculty_ids_json: str = "[]"
    curriculum_subject_id: Optional[str] = None
    overridden_fields_json: str = "[]"
    applied_curriculum_revision: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class CourseAssignmentUpdate(BaseModel):
    subject_id: Optional[str] = None
    section_id: Optional[str] = None
    batch_id: Optional[str] = None
    faculty_id: Optional[str] = None
    weekly_periods: Optional[int] = None
    block_size: Optional[int] = None
    requires_faculty: Optional[bool] = None
    co_faculty_ids: Optional[List[str]] = None


# --- Curriculum Management (CP-1 / CP-2) ---
class CurriculumSubjectBase(BaseModel):
    subject_id: str
    default_weekly_periods: int
    default_block_size: int = 1
    applies_to_all_batches: bool = False
    default_requires_faculty: bool = True


class CurriculumSubjectCreate(CurriculumSubjectBase):
    id: str


class CurriculumSubjectUpdate(BaseModel):
    default_weekly_periods: Optional[int] = None
    default_block_size: Optional[int] = None
    applies_to_all_batches: Optional[bool] = None
    default_requires_faculty: Optional[bool] = None


class CurriculumSubjectRead(CurriculumSubjectBase):
    id: str
    curriculum_id: str
    model_config = ConfigDict(from_attributes=True)


class CurriculumBase(BaseModel):
    department_id: str
    regulation: str
    year_number: int
    semester: int
    name: str


class CurriculumCreate(CurriculumBase):
    id: str


class CurriculumUpdate(BaseModel):
    name: Optional[str] = None
    regulation: Optional[str] = None
    is_active: Optional[bool] = None


class CurriculumRead(CurriculumBase):
    id: str
    revision: int
    is_active: bool
    archived_at: Optional[datetime] = None
    subjects: List[CurriculumSubjectRead] = []
    model_config = ConfigDict(from_attributes=True)


class CurriculumApplyRequest(BaseModel):
    section_ids: List[str]
    dry_run: bool = True
    expected_curriculum_revision: Optional[int] = None
    assignment_state_hash: Optional[str] = None


class CurriculumApplySectionReport(BaseModel):
    section_id: str
    section_name: str
    to_create: List[str] = []
    to_update_default: List[str] = []
    skipped_overridden: List[str] = []
    skipped_published_locked: List[str] = []
    missing_batches: List[str] = []
    warnings: List[str] = []


class CurriculumApplyResponse(BaseModel):
    curriculum_id: str
    dry_run: bool
    curriculum_revision: int
    assignment_state_hash: str
    created_count: int = 0
    updated_count: int = 0
    sections: List[CurriculumApplySectionReport] = []


class ResetToCurriculumRequest(BaseModel):
    fields: List[str] = ["weekly_periods", "block_size"]


class SectionPeriodSummaryResponse(BaseModel):
    section_id: str
    teachable_capacity: int
    whole_section_periods: int
    per_batch_periods: Dict[str, int] = {}
    lower_bound_student_periods: int
    remaining_lower_bound: int
    is_lower_bound_exceeded: bool
    feasibility_warnings: List[str] = []


# --- Timetable & Optimization ---
class SoftWeightsSchema(BaseModel):
    w_faculty_gaps: int = 8
    w_consecutive_workload: int = 6
    w_daily_workload_balance: int = 5
    w_weekly_workload_balance: int = 3
    w_subject_distribution: int = 7
    w_undesirable_slots: int = 2
    w_lab_fragmentation: int = 4
    w_section_gaps: int = 6


class TimeGridSchema(BaseModel):
    days: List[int] = [0, 1, 2, 3, 4]
    periods_per_day: int = 7
    break_periods: List[int] = [3]


class OptimizationTriggerRequest(BaseModel):
    config_name: str = "Standard College Schedule Config"
    academic_term: Optional[str] = None
    academic_year_id: Optional[str] = None
    section_id: Optional[str] = None
    time_limit_seconds: float = 30.0
    random_seed: Optional[int] = 42
    allow_partial: bool = False
    allocate_lab_rooms: bool = True
    publish: bool = True
    confirm_regenerate: bool = False
    weights: SoftWeightsSchema = SoftWeightsSchema()
    time_grid: TimeGridSchema = TimeGridSchema()


class TimetableEntryUpdate(BaseModel):
    day: int = Field(..., ge=0, le=6, description="Day index (0=Monday, 4=Friday)")
    start_period: int = Field(..., ge=0, le=10, description="Starting period index")
    laboratory_id: Optional[str] = Field(None, description="Assigned lab ID for practicals")


class TimetableGridCell(BaseModel):
    entry_id: str
    session_id: str
    assignment_id: str
    subject_code: str
    subject_name: str
    subject_type: str
    faculty_id: Optional[str] = None
    faculty_name: str
    faculty_ids: List[str] = []
    faculty_names: List[str] = []
    section_id: str
    section_name: str
    batch_id: Optional[str] = None
    classroom_id: str
    classroom_name: str
    laboratory_id: Optional[str] = None
    laboratory_name: Optional[str] = None
    day: int
    start_period: int
    duration: int
    periods: List[int]


class TimetableViewResponse(BaseModel):
    view_type: str  # section, faculty, laboratory, department
    entity_id: str
    entity_name: str
    academic_term: str
    cells: List[TimetableGridCell]


class GenerationResponse(BaseModel):
    run_id: str
    timetable_id: Optional[str] = None
    academic_term: Optional[str] = None
    status: str
    solve_time_seconds: float
    objective_value: Optional[float] = None
    is_partial: bool = False
    scheduled_sessions_count: int = 0
    unscheduled_sessions_count: int = 0
    validation_report: Optional[Dict] = None
    diagnosis_report: Optional[Dict] = None
    error_message: Optional[str] = None


class AnalyticsItem(BaseModel):
    id: str
    name: str
    periods: int
    capacity: Optional[int] = None


class DashboardAnalyticsResponse(BaseModel):
    has_timetable: bool
    academic_term: Optional[str] = None
    timetable_id: Optional[str] = None
    latest_run_id: Optional[str] = None
    latest_status: Optional[str] = None
    is_valid: Optional[bool] = None
    hard_violations_count: Optional[int] = None
    solve_time_seconds: Optional[float] = None
    objective_value: Optional[float] = None
    is_partial: bool = False
    total_slots_scheduled: int = 0
    expected_slots: int = 0
    lab_utilization: List[AnalyticsItem] = []
    faculty_workload: List[AnalyticsItem] = []
    diagnosis_report: Optional[Dict] = None


class BenchmarkComponentMetric(BaseModel):
    constraint_id: str
    name: str
    weight: int
    cpsat_raw: int
    cpsat_weighted: int
    greedy_raw: int
    greedy_weighted: int


class BenchmarkAlgorithmSummary(BaseModel):
    status: str
    hard_violations: int
    scheduled_sessions: int
    total_sessions: int
    execution_time_ms: float
    total_weighted_penalty: int


class BenchmarkComparisonResponse(BaseModel):
    academic_term: str
    random_seed: Optional[int] = None
    cpsat: BenchmarkAlgorithmSummary
    greedy: BenchmarkAlgorithmSummary
    penalty_reduction_percent: Optional[float] = None
    components: List[BenchmarkComponentMetric] = []


class TimetableEntryRead(BaseModel):
    id: str
    assignment_id: str
    faculty_id: Optional[str] = None
    session_id: Optional[str] = None
    faculty_ids_json: str = "[]"
    session_index: int
    day: int
    start_period: int
    duration: int
    classroom_id: str
    laboratory_id: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


# --- Auth & RBAC (P6) ---
class UserCreate(BaseModel):
    id: str
    email: str
    full_name: str
    password: str
    role: str = "FACULTY"
    faculty_id: Optional[str] = None


class UserRead(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    faculty_id: Optional[str] = None
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class OptimizationRunRead(BaseModel):
    id: str
    config_id: str
    status: str
    solve_time_seconds: float
    objective_value: Optional[float]
    validation_report_json: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ManualEditResponse(BaseModel):
    success: bool
    message: str
    updated_entry: Optional[TimetableEntryRead] = None
    conflict_details: Optional[List[str]] = None


# --- Term-Level Academic Settings ---
class PeriodTimingSlot(BaseModel):
    kind: str  # "TEACHING" | "LUNCH"
    period_number: Optional[int] = None
    grid_index: int
    label: str
    start_time: str
    end_time: str


class AcademicTermSettingsUpdate(BaseModel):
    working_days: List[int]
    teaching_periods_per_day: int = Field(ge=1, le=12)
    period_duration_minutes: int = Field(ge=15, le=120)
    college_start_time: str
    college_end_time: str
    lunch_after_period: int = Field(ge=0, le=12)
    lunch_duration_minutes: int = Field(ge=0, le=180)
    reserved_activity_periods: int = Field(ge=0)


class AcademicTermSettingsRead(BaseModel):
    academic_term: str
    working_days: List[int]
    teaching_periods_per_day: int
    period_duration_minutes: int
    college_start_time: str
    college_end_time: str
    lunch_after_period: int
    lunch_duration_minutes: int
    reserved_activity_periods: int
    total_weekly_periods: int
    available_academic_periods: int
    required_minutes: int
    available_operating_minutes: int
    remaining_operating_minutes: int
    schedule_slots: List[PeriodTimingSlot]
    time_grid: TimeGridSchema
    has_confirmed_timetables: bool
    source: str  # "persisted" | "confirmed_timetable" | "default"
    timings_persisted: bool
    updated_at: Optional[datetime] = None


# --- Consolidated Dashboard Summary ---
class DepartmentProgressItem(BaseModel):
    department_id: str
    code: str
    name: str
    confirmed_sections: int
    total_sections: int
    progress_percent: int


class WorkloadBucketItem(BaseModel):
    label: str
    count: int


class RecentGenerationItem(BaseModel):
    run_id: str
    timetable_id: Optional[str] = None
    timetable_name: str
    generation_mode: str  # "Sequential" | "Combined" | "Unavailable"
    scheduled_periods: Optional[int] = None
    required_periods: Optional[int] = None
    completion_percent: Optional[int] = None
    status: str  # "Confirmed" | "Draft" | "Superseded" | "Failed"
    is_partial: bool = False
    generated_at: datetime
    primary_section_id: Optional[str] = None


class DashboardSummaryResponse(BaseModel):
    academic_term: Optional[str] = None
    departments_count: int
    sections_count: int
    faculty_count: int
    confirmed_sections_count: int
    pending_sections_count: int
    confirmed_section_ids: List[str] = []
    department_progress: List[DepartmentProgressItem]
    workload_buckets: List[WorkloadBucketItem]
    average_workload: float
    approaching_limit_count: int
    within_limit_count: int
    exceeding_limit_count: int
    total_faculty_evaluated: int
    recent_generations: List[RecentGenerationItem]


class ConflictingConfirmedSectionItem(BaseModel):
    section_id: str
    section_name: str
    existing_timetable_id: str


class SectionReviewItem(BaseModel):
    section_id: str
    section_name: str
    scheduled_periods: int
    required_periods: int
    assigned_faculty_count: int
    is_complete: bool
    has_existing_confirmed: bool


class TimetableReviewSummaryResponse(BaseModel):
    timetable_id: str
    run_id: str
    academic_term: str
    is_published: bool
    solver_status: str
    solve_time_seconds: float
    is_partial: bool
    total_scheduled_periods: int
    total_required_periods: int
    unscheduled_periods: int
    hard_violations_count: int
    conflicting_confirmed_sections: List[ConflictingConfirmedSectionItem]
    sections: List[SectionReviewItem]




