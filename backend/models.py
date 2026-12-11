"""
SQLAlchemy ORM models for the AI-Based Academic Timetable System.
Implements the 15 normalized tables adhering to business rules:
- Sections have 1 fixed classroom (1-to-1 unique mapping, not an optimization decision).
- Laboratories are shared scarce resources.
- Faculty is college-wide / global.
- Course assignments preserve weekly_periods and continuous block_size.
- Stores optimization runs, constraint configs, and generated timetable entries.
"""
from datetime import datetime
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from backend.database import Base


class DepartmentModel(Base):
    __tablename__ = "departments"

    id = Column(String(64), primary_key=True)
    code = Column(String(16), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False)

    # Relationships
    academic_years = relationship("AcademicYearModel", back_populates="department", cascade="all, delete-orphan")
    faculty_members = relationship("FacultyModel", back_populates="department")
    sections = relationship("SectionModel", back_populates="department")


class AcademicYearModel(Base):
    __tablename__ = "academic_years"

    id = Column(String(64), primary_key=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=False)
    year_number = Column(Integer, nullable=False)       # e.g., 3
    semester = Column(Integer, nullable=False)          # e.g., 5
    academic_term = Column(String(32), nullable=False)  # e.g., "2026-2027 ODD"
    regulation = Column(String(32), nullable=True)      # e.g., "R23"

    __table_args__ = (
        UniqueConstraint("department_id", "year_number", "semester", "academic_term", name="uq_academic_year_term"),
    )

    department = relationship("DepartmentModel", back_populates="academic_years")
    sections = relationship("SectionModel", back_populates="academic_year", cascade="all, delete-orphan")


class ClassroomModel(Base):
    """
    Fixed classroom. Statically allocated 1-to-1 to a Section.
    Regular classrooms are NOT optimization variables.
    """
    __tablename__ = "classrooms"

    id = Column(String(64), primary_key=True)
    name = Column(String(64), unique=True, nullable=False)
    capacity = Column(Integer, nullable=False)

    # 1-to-1 relationship with Section
    section = relationship("SectionModel", back_populates="fixed_classroom", uselist=False)


class SectionModel(Base):
    __tablename__ = "sections"

    id = Column(String(64), primary_key=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=False)
    academic_year_id = Column(String(64), ForeignKey("academic_years.id"), nullable=False)
    name = Column(String(64), nullable=False)           # e.g., "CSE 3A"
    student_count = Column(Integer, nullable=False)
    fixed_classroom_id = Column(String(64), ForeignKey("classrooms.id"), unique=True, nullable=False)

    # Relationships
    department = relationship("DepartmentModel", back_populates="sections")
    academic_year = relationship("AcademicYearModel", back_populates="sections")
    fixed_classroom = relationship("ClassroomModel", back_populates="section")
    batches = relationship("BatchModel", back_populates="section", cascade="all, delete-orphan")
    course_assignments = relationship("CourseAssignmentModel", back_populates="section")


class BatchModel(Base):
    """Student group within a section for practical/lab divisions."""
    __tablename__ = "batches"

    id = Column(String(64), primary_key=True)
    section_id = Column(String(64), ForeignKey("sections.id"), nullable=False)
    name = Column(String(64), nullable=False)           # e.g., "Batch 1"
    student_count = Column(Integer, nullable=False)

    section = relationship("SectionModel", back_populates="batches")
    course_assignments = relationship("CourseAssignmentModel", back_populates="batch")


class LaboratoryModel(Base):
    """
    Shared scarce resource across all departments.
    Allocated by CP-SAT subject to non-overlap, type suitability, and capacity.
    """
    __tablename__ = "laboratories"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    lab_type = Column(String(64), nullable=False, index=True)  # e.g., "SYSTEMS_LAB", "HARDWARE_LAB"
    capacity = Column(Integer, nullable=False)


class SubjectModel(Base):
    __tablename__ = "subjects"

    id = Column(String(64), primary_key=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(128), nullable=False)
    subject_type = Column(String(16), nullable=False)   # "THEORY" or "PRACTICAL"
    required_lab_type = Column(String(64), nullable=True)

    eligibilities = relationship("FacultyEligibilityModel", back_populates="subject", cascade="all, delete-orphan")
    assignments = relationship("CourseAssignmentModel", back_populates="subject")


class FacultyModel(Base):
    """
    Faculty entity is global (college-wide).
    Belongs to a base department, but can be assigned to teach across any department.
    """
    __tablename__ = "faculty"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    email = Column(String(128), unique=True, nullable=False, index=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=False)
    max_daily_periods = Column(Integer, nullable=True)
    max_weekly_periods = Column(Integer, nullable=True)
    min_daily_free_periods = Column(Integer, default=1, nullable=False)

    department = relationship("DepartmentModel", back_populates="faculty_members")
    eligibilities = relationship("FacultyEligibilityModel", back_populates="faculty", cascade="all, delete-orphan")
    availabilities = relationship("FacultyAvailabilityModel", back_populates="faculty", cascade="all, delete-orphan")
    assignments = relationship("CourseAssignmentModel", back_populates="faculty")


class FacultyEligibilityModel(Base):
    __tablename__ = "faculty_eligibilities"

    id = Column(String(64), primary_key=True)
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=False)
    subject_id = Column(String(64), ForeignKey("subjects.id"), nullable=False)

    __table_args__ = (
        UniqueConstraint("faculty_id", "subject_id", name="uq_faculty_subject_eligibility"),
    )

    faculty = relationship("FacultyModel", back_populates="eligibilities")
    subject = relationship("SubjectModel", back_populates="eligibilities")


class FacultyAvailabilityModel(Base):
    """
    Stores unavailable time slots for a faculty member.
    day: 0..4 (Mon-Fri)
    period: 0..6
    """
    __tablename__ = "faculty_availabilities"

    id = Column(String(64), primary_key=True)
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=False)
    day = Column(Integer, nullable=False)
    period = Column(Integer, nullable=False)
    is_available = Column(Boolean, default=False, nullable=False)  # False represents unavailable

    __table_args__ = (
        UniqueConstraint("faculty_id", "day", "period", name="uq_faculty_day_period_avail"),
    )

    faculty = relationship("FacultyModel", back_populates="availabilities")


class CourseAssignmentModel(Base):
    """
    Course assignment associating Subject, Section/Batch, and weekly requirements.
    faculty_id is optional: when NULL, the CP-SAT optimizer selects an eligible faculty member.
    block_size = 1 for theory, 2 for continuous 2-period lab blocks.
    """
    __tablename__ = "course_assignments"

    id = Column(String(64), primary_key=True)
    subject_id = Column(String(64), ForeignKey("subjects.id"), nullable=False)
    section_id = Column(String(64), ForeignKey("sections.id"), nullable=False)
    batch_id = Column(String(64), ForeignKey("batches.id"), nullable=True)
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=True)
    weekly_periods = Column(Integer, nullable=False)
    block_size = Column(Integer, default=1, nullable=False)
    curriculum_subject_id = Column(String(64), ForeignKey("curriculum_subjects.id", ondelete="SET NULL"), nullable=True)
    overridden_fields_json = Column(Text, default="[]", nullable=False)
    applied_curriculum_revision = Column(Integer, nullable=True)
    co_faculty_ids_json = Column(Text, default="[]", nullable=False)
    requires_faculty = Column(Boolean, default=True, nullable=False)

    subject = relationship("SubjectModel", back_populates="assignments")
    section = relationship("SectionModel", back_populates="course_assignments")
    batch = relationship("BatchModel", back_populates="course_assignments")
    faculty = relationship("FacultyModel", back_populates="assignments")
    curriculum_subject = relationship("CurriculumSubjectModel", back_populates="assignments")


class CurriculumModel(Base):
    __tablename__ = "curricula"

    id = Column(String(64), primary_key=True)
    department_id = Column(String(64), ForeignKey("departments.id"), nullable=False)
    regulation = Column(String(32), nullable=False)
    year_number = Column(Integer, nullable=False)
    semester = Column(Integer, nullable=False)
    name = Column(String(128), nullable=False)
    revision = Column(Integer, default=1, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    archived_at = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("department_id", "regulation", "year_number", "semester", name="uq_curriculum_dept_reg_yr_sem"),
    )

    department = relationship("DepartmentModel")
    subjects = relationship("CurriculumSubjectModel", back_populates="curriculum", cascade="all, delete-orphan")


class CurriculumSubjectModel(Base):
    __tablename__ = "curriculum_subjects"

    id = Column(String(64), primary_key=True)
    curriculum_id = Column(String(64), ForeignKey("curricula.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(String(64), ForeignKey("subjects.id"), nullable=False)
    default_weekly_periods = Column(Integer, nullable=False)
    default_block_size = Column(Integer, default=1, nullable=False)
    applies_to_all_batches = Column(Boolean, default=False, nullable=False)
    default_requires_faculty = Column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("curriculum_id", "subject_id", name="uq_curriculum_subject"),
    )

    curriculum = relationship("CurriculumModel", back_populates="subjects")
    subject = relationship("SubjectModel")
    assignments = relationship("CourseAssignmentModel", back_populates="curriculum_subject")


class ConstraintConfigurationModel(Base):
    __tablename__ = "constraint_configurations"

    id = Column(String(64), primary_key=True)
    name = Column(String(128), nullable=False)
    weights_json = Column(Text, nullable=False)      # JSON string of SoftConstraintWeights
    time_grid_json = Column(Text, nullable=False)    # JSON string of TimeGridConfig
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    runs = relationship("OptimizationRunModel", back_populates="config")


class OptimizationRunModel(Base):
    __tablename__ = "optimization_runs"

    id = Column(String(64), primary_key=True)
    config_id = Column(String(64), ForeignKey("constraint_configurations.id"), nullable=False)
    status = Column(String(32), nullable=False)       # OPTIMAL, FEASIBLE, INFEASIBLE, etc.
    solve_time_seconds = Column(Float, nullable=False)
    objective_value = Column(Float, nullable=True)
    validation_report_json = Column(Text, nullable=True)
    allocate_lab_rooms = Column(Boolean, default=True, nullable=False)
    generation_mode = Column(String(32), default="joint", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    config = relationship("ConstraintConfigurationModel", back_populates="runs")
    timetables = relationship("TimetableModel", back_populates="optimization_run", cascade="all, delete-orphan")


class TimetableModel(Base):
    __tablename__ = "timetables"

    id = Column(String(64), primary_key=True)
    run_id = Column(String(64), ForeignKey("optimization_runs.id"), nullable=False)
    academic_term = Column(String(64), nullable=False)
    academic_year_id = Column(String(64), ForeignKey("academic_years.id"), nullable=True)
    section_id = Column(String(64), ForeignKey("sections.id"), nullable=True)
    is_published = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    optimization_run = relationship("OptimizationRunModel", back_populates="timetables")
    academic_year = relationship("AcademicYearModel")
    section = relationship("SectionModel")
    entries = relationship("TimetableEntryModel", back_populates="timetable", cascade="all, delete-orphan")


class TimetableEntryModel(Base):
    __tablename__ = "timetable_entries"

    id = Column(String(64), primary_key=True)
    timetable_id = Column(String(64), ForeignKey("timetables.id"), nullable=False, index=True)
    assignment_id = Column(String(64), ForeignKey("course_assignments.id"), nullable=False)
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=True)
    session_id = Column(String(128), nullable=True)
    faculty_ids_json = Column(Text, default="[]", nullable=False)
    snapshot_json = Column(Text, nullable=True)
    session_index = Column(Integer, nullable=False)   # e.g., S1, S2
    day = Column(Integer, nullable=False)             # 0..4
    start_period = Column(Integer, nullable=False)    # 0..6
    duration = Column(Integer, nullable=False)        # 1 for theory, 2 for lab
    classroom_id = Column(String(64), ForeignKey("classrooms.id"), nullable=False)
    laboratory_id = Column(String(64), ForeignKey("laboratories.id"), nullable=True)

    timetable = relationship("TimetableModel", back_populates="entries")
    assignment = relationship("CourseAssignmentModel")
    faculty = relationship("FacultyModel")
    classroom = relationship("ClassroomModel")
    laboratory = relationship("LaboratoryModel")


class UserModel(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True)
    email = Column(String(128), unique=True, nullable=False, index=True)
    full_name = Column(String(128), nullable=False)
    hashed_password = Column(String(256), nullable=False)
    role = Column(String(16), default="FACULTY", nullable=False)  # ADMIN | FACULTY
    faculty_id = Column(String(64), ForeignKey("faculty.id"), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    faculty = relationship("FacultyModel")


class AcademicTermSettingsModel(Base):
    """Term-level academic calendar, timing, and capacity settings."""
    __tablename__ = "academic_term_settings"

    academic_term = Column(String(32), primary_key=True)
    working_days_json = Column(Text, default="[0, 1, 2, 3, 4, 5]", nullable=False)
    teaching_periods_per_day = Column(Integer, default=6, nullable=False)
    period_duration_minutes = Column(Integer, default=50, nullable=False)
    college_start_time = Column(String(8), default="09:50", nullable=False)
    college_end_time = Column(String(8), default="15:40", nullable=False)
    lunch_after_period = Column(Integer, default=3, nullable=False)
    lunch_duration_minutes = Column(Integer, default=50, nullable=False)
    reserved_activity_periods = Column(Integer, default=6, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)


