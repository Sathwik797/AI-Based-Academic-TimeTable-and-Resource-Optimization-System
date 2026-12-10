"""
Timetable generation and view retrieval router.
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.models import OptimizationRunModel
from backend.schemas import (
    BenchmarkComparisonResponse,
    DashboardAnalyticsResponse,
    GenerationResponse,
    OptimizationRunRead,
    OptimizationTriggerRequest,
    TimetableViewResponse,
)
from backend.services.generator_service import GeneratorService
from backend.services.timetable_service import TimetableService

router = APIRouter(prefix="/timetable", tags=["Timetable & Optimization"])


@router.post("/generate", response_model=GenerationResponse)
def trigger_generation(
    req: OptimizationTriggerRequest = OptimizationTriggerRequest(),
    db: Session = Depends(get_db),
):
    """
    Triggers Google OR-Tools CP-SAT timetable generation.
    Validates inputs, solves, verifies with independent validator, and persists timetable.
    """
    res = GeneratorService.generate_timetable(db, req)
    if res.status == "MODEL_INVALID":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Timetable generation model is invalid: {res.error_message}",
        )
    return res


@router.get("/runs", response_model=List[OptimizationRunRead])
def list_optimization_runs(
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves history of optimization runs and metrics."""
    return TimetableService.get_runs(db, academic_term=academic_term)


@router.get("/latest/analytics", response_model=DashboardAnalyticsResponse)
def get_latest_analytics(
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves live dashboard analytics from the latest timetable and optimization run."""
    return TimetableService.get_latest_analytics(db, academic_term=academic_term)


@router.get("/benchmark", response_model=BenchmarkComparisonResponse)
def run_benchmark_comparison(
    academic_term: Optional[str] = Query(None),
    random_seed: int = Query(42),
    db: Session = Depends(get_db),
):
    """Runs live CP-SAT vs Greedy Baseline benchmark on current DB data."""
    return TimetableService.run_live_benchmark(db, academic_term=academic_term, random_seed=random_seed)


@router.get("/section/{section_id}", response_model=TimetableViewResponse)
def get_section_timetable(
    section_id: str,
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves the section-wise timetable grid."""
    try:
        return TimetableService.get_section_timetable(db, section_id, academic_term=academic_term)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/faculty/{faculty_id}", response_model=TimetableViewResponse)
def get_faculty_timetable(
    faculty_id: str,
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves the faculty-wise timetable grid."""
    try:
        return TimetableService.get_faculty_timetable(db, faculty_id, academic_term=academic_term)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/laboratory/{laboratory_id}", response_model=TimetableViewResponse)
def get_laboratory_timetable(
    laboratory_id: str,
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves the shared laboratory utilization timetable grid."""
    try:
        return TimetableService.get_laboratory_timetable(db, laboratory_id, academic_term=academic_term)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/department/{department_id}", response_model=TimetableViewResponse)
def get_department_timetable(
    department_id: str,
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves the department-wide timetable grid."""
    try:
        return TimetableService.get_department_timetable(db, department_id, academic_term=academic_term)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

