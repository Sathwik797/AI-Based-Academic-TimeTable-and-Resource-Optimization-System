"""
Timetable generation, publishing, export, and view retrieval router.
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session
from backend.auth import require_admin
from backend.database import get_db
from backend.schemas import (
    BenchmarkComparisonResponse,
    DashboardAnalyticsResponse,
    DashboardSummaryResponse,
    GenerationResponse,
    OptimizationRunRead,
    OptimizationTriggerRequest,
    TimetableReviewSummaryResponse,
    TimetableViewResponse,
)
from backend.services.export_service import ExportService
from backend.services.generator_service import GeneratorService
from backend.services.timetable_service import TimetableService

router = APIRouter(prefix="/timetable", tags=["Timetable & Optimization"])


@router.post("/generate", response_model=GenerationResponse, dependencies=[Depends(require_admin)])
def trigger_generation(
    req: OptimizationTriggerRequest = OptimizationTriggerRequest(),
    db: Session = Depends(get_db),
):
    """
    Triggers Google OR-Tools CP-SAT timetable generation (joint or sequential section-wise).
    Validates inputs, solves, verifies with independent validator, and persists timetable.
    """
    res = GeneratorService.generate_timetable(db, req)
    if res.status == "MODEL_INVALID":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Timetable generation model is invalid: {res.error_message}",
        )
    return res


@router.post("/{timetable_id}/publish", dependencies=[Depends(require_admin)])
def publish_timetable(
    timetable_id: str,
    confirm_regenerate: bool = Query(False),
    db: Session = Depends(get_db),
):
    """Transaction-safe publication of a draft timetable (P3)."""
    return GeneratorService.publish_timetable(db, timetable_id, confirm_regenerate=confirm_regenerate)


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


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves consolidated term-scoped dashboard statistics, department progress, college-wide faculty workload, and recent generations."""
    return TimetableService.get_dashboard_summary(db, academic_term=academic_term)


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
    timetable_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Retrieves the section-wise timetable grid (active confirmed, or specific draft when timetable_id is provided)."""
    try:
        return TimetableService.get_section_timetable(
            db, section_id, academic_term=academic_term, timetable_id=timetable_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/{timetable_id}/review-summary", response_model=TimetableReviewSummaryResponse)
def get_timetable_review_summary(
    timetable_id: str,
    db: Session = Depends(get_db),
):
    """Retrieves section-wise period coverage and confirmation replacement conflicts for a generated timetable."""
    try:
        return TimetableService.get_timetable_review_summary(db, timetable_id)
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


@router.get("/{view_type}/{entity_id}/export")
def export_timetable(
    view_type: str,
    entity_id: str,
    format: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    academic_term: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Exports a section/faculty/laboratory/department timetable as CSV, XLSX, or PDF (P5)."""
    try:
        if view_type == "section":
            view = TimetableService.get_section_timetable(db, entity_id, academic_term=academic_term)
        elif view_type == "faculty":
            view = TimetableService.get_faculty_timetable(db, entity_id, academic_term=academic_term)
        elif view_type == "laboratory":
            view = TimetableService.get_laboratory_timetable(db, entity_id, academic_term=academic_term)
        elif view_type == "department":
            view = TimetableService.get_department_timetable(db, entity_id, academic_term=academic_term)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported view_type '{view_type}'.")
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    if format == "csv":
        data = ExportService.to_csv(view)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{view_type}_{entity_id}.csv"'},
        )
    if format == "xlsx":
        data = ExportService.to_xlsx(view)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{view_type}_{entity_id}.xlsx"'},
        )
    data = ExportService.to_pdf(view)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{view_type}_{entity_id}.pdf"'},
    )
