"""
Package init for the optimizer module.
"""
from optimizer.dataset import get_synthetic_dataset
from optimizer.engine import OptimizationResult, SolverStatus, TimetableOptimizer
from optimizer.models import (
    Classroom,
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
from optimizer.validator import ScheduledSlot, TimetableValidator, ValidationReport

__all__ = [
    "TimetableOptimizer",
    "SolverStatus",
    "OptimizationResult",
    "ScheduledSlot",
    "TimetableValidator",
    "ValidationReport",
    "get_synthetic_dataset",
    "TimeGridConfig",
    "Department",
    "Classroom",
    "Section",
    "Laboratory",
    "Subject",
    "SubjectType",
    "Faculty",
    "FacultyAvailability",
    "FacultyEligibility",
    "CourseAssignment",
    "SoftConstraintWeights",
]

