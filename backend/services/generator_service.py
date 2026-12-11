"""
Service orchestrating CP-SAT timetable generation, validation, and database persistence.
"""
import json
import uuid
from datetime import datetime
from typing import Dict
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from backend.adapter import DatabaseAdapter
from backend.models import (
    AcademicYearModel,
    ConstraintConfigurationModel,
    OptimizationRunModel,
    SectionModel,
    TimetableEntryModel,
    TimetableModel,
)
from backend.schemas import GenerationResponse, OptimizationTriggerRequest
from backend.transaction import serialized_write_transaction
from optimizer.engine import SolverStatus, TimetableOptimizer


class GeneratorService:
    @staticmethod
    def _resolve_academic_term(db: Session, req: OptimizationTriggerRequest) -> str:
        if req.academic_term:
            return req.academic_term
        if req.section_id:
            sec = db.query(SectionModel).filter(SectionModel.id == req.section_id).first()
            if sec and sec.academic_year:
                return sec.academic_year.academic_term
        if req.academic_year_id:
            ay = db.query(AcademicYearModel).filter(AcademicYearModel.id == req.academic_year_id).first()
            if ay:
                return ay.academic_term
        first_ay = db.query(AcademicYearModel).first()
        return first_ay.academic_term if first_ay else "UNSPECIFIED"

    @staticmethod
    def generate_timetable(db: Session, req: OptimizationTriggerRequest) -> GenerationResponse:
        run_id = f"RUN_{uuid.uuid4().hex[:8].upper()}"
        resolved_term = GeneratorService._resolve_academic_term(db, req)
        generation_mode = "sequential_section" if req.section_id else "joint"

        if req.section_id:
            sec = db.query(SectionModel).filter(SectionModel.id == req.section_id).first()
            if not sec:
                raise HTTPException(status_code=404, detail=f"Section '{req.section_id}' not found.")
            if req.publish and not req.confirm_regenerate:
                existing_pub = (
                    db.query(TimetableModel)
                    .filter(
                        TimetableModel.is_published == True,
                        TimetableModel.academic_term == resolved_term,
                        TimetableModel.section_id == req.section_id,
                    )
                    .first()
                )
                if existing_pub:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Section '{req.section_id}' already has published timetable '{existing_pub.id}'. Pass confirm_regenerate=True to replace it.",
                    )

        # 1. Store or fetch constraint configuration
        config_id = f"CONFIG_{uuid.uuid4().hex[:8].upper()}"
        config_model = ConstraintConfigurationModel(
            id=config_id,
            name=req.config_name,
            weights_json=req.weights.model_dump_json(),
            time_grid_json=req.time_grid.model_dump_json(),
        )
        db.add(config_model)
        db.commit()

        # 2. Load optimizer inputs from Database scoped to selected term/year/section
        inputs = DatabaseAdapter.load_optimizer_inputs(
            db,
            config_id=config_id,
            academic_term=resolved_term if (req.academic_year_id is not None or req.section_id is not None) else req.academic_term,
            academic_year_id=req.academic_year_id,
            include_external_commitments=True,
            section_ids=[req.section_id] if req.section_id else None,
        )

        if not inputs["assignments"]:
            err_msg = f"No course assignments found for academic term '{resolved_term}'."
            run_record = OptimizationRunModel(
                id=run_id,
                config_id=config_id,
                status=SolverStatus.MODEL_INVALID.value,
                solve_time_seconds=0.0,
                objective_value=None,
                validation_report_json=json.dumps({"academic_term": resolved_term}),
                created_at=datetime.utcnow(),
            )
            db.add(run_record)
            db.commit()
            return GenerationResponse(
                run_id=run_id,
                timetable_id=None,
                academic_term=resolved_term,
                status=SolverStatus.MODEL_INVALID.value,
                solve_time_seconds=0.0,
                objective_value=None,
                validation_report=None,
                error_message=err_msg,
            )

        # 3. Instantiate CP-SAT Optimizer
        optimizer = TimetableOptimizer(
            time_config=inputs["time_config"],
            departments=inputs["departments"],
            sections=inputs["sections"],
            batches=inputs["batches"],
            laboratories=inputs["laboratories"],
            subjects=inputs["subjects"],
            faculty=inputs["faculty"],
            faculty_eligibility=inputs["faculty_eligibility"],
            faculty_availability=inputs["faculty_availability"],
            assignments=inputs["assignments"],
            weights=inputs["weights"],
            external_lab_blocks=inputs["external_lab_blocks"],
            allocate_lab_rooms=req.allocate_lab_rooms,
        )

        # 4. Execute CP-SAT Solve
        opt_result = optimizer.solve(
            time_limit_seconds=req.time_limit_seconds,
            random_seed=req.random_seed,
            allow_partial=req.allow_partial,
            diagnose_infeasibility=True,
        )

        # Serialize DiagnosisReport if present
        diag_dict = None
        if opt_result.diagnosis_report:
            dr = opt_result.diagnosis_report
            diag_dict = {
                "summary": dr.summary,
                "is_proven_infeasible": dr.is_proven_infeasible,
                "items": [
                    {
                        "category": it.category.value,
                        "severity": it.severity,
                        "title": it.title,
                        "explanation": it.explanation,
                        "affected_entities": it.affected_entities,
                        "evidence": it.evidence,
                        "suggested_actions": it.suggested_actions,
                    }
                    for it in dr.items
                ],
                "unscheduled_sessions": [
                    {
                        "session_id": u.session_id,
                        "assignment_id": u.assignment_id,
                        "subject_id": u.subject_id,
                        "section_id": u.section_id,
                        "batch_id": u.batch_id,
                        "duration": u.duration,
                        "reason": u.reason,
                        "affected_entities": u.affected_entities,
                    }
                    for u in dr.unscheduled_sessions
                ],
            }

        # Prepare validation report serializable dict
        val_summary = None
        if opt_result.validation_report:
            vr = opt_result.validation_report
            val_summary = {
                "academic_term": resolved_term,
                "is_valid": vr.is_valid,
                "is_partial": opt_result.is_partial,
                "hard_violations_count": vr.hard_violations_count,
                "violation_details": vr.violation_details,
                "total_slots_scheduled": vr.total_slots_scheduled,
                "scheduled_sessions_count": opt_result.scheduled_count,
                "unscheduled_sessions_count": opt_result.unscheduled_count,
                "lab_utilization": vr.lab_utilization,
                "faculty_workload": vr.faculty_workload,
                "diagnosis_report": diag_dict,
            }

        run_payload = val_summary or {
            "academic_term": resolved_term,
            "is_partial": False,
            "diagnosis_report": diag_dict,
        }

        # 5. Record OptimizationRun
        run_record = OptimizationRunModel(
            id=run_id,
            config_id=config_id,
            status=opt_result.status.value,
            solve_time_seconds=opt_result.solve_time_seconds,
            objective_value=opt_result.objective_value,
            validation_report_json=json.dumps(run_payload),
            allocate_lab_rooms=req.allocate_lab_rooms,
            generation_mode=generation_mode,
            created_at=datetime.utcnow(),
        )
        db.add(run_record)
        db.commit()

        # 6. Only publish/save timetable if solver succeeded and independent validation passed
        timetable_id = None
        if opt_result.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) and opt_result.validation_report and opt_result.validation_report.is_valid:
            with serialized_write_transaction(db):
                # Re-verify against latest external commitments inside serialized lock
                if req.publish:
                    ext_fac, ext_lab = DatabaseAdapter.load_external_commitments(
                        db,
                        academic_term=resolved_term,
                        exclude_academic_year_id=req.academic_year_id,
                        exclude_section_ids={req.section_id} if req.section_id else None,
                    )
                    for slot in opt_result.schedule:
                        for p in slot.periods:
                            for fid in (slot.faculty_ids or ((slot.faculty_id,) if slot.faculty_id else ())):
                                if (slot.day, p) in ext_fac.get(fid, set()):
                                    raise HTTPException(
                                        status_code=status.HTTP_409_CONFLICT,
                                        detail=f"Concurrent publish conflict: faculty '{fid}' committed at day {slot.day} period {p}.",
                                    )
                            if req.allocate_lab_rooms and slot.lab_id and (slot.day, p) in ext_lab.get(slot.lab_id, set()):
                                raise HTTPException(
                                    status_code=status.HTTP_409_CONFLICT,
                                    detail=f"Concurrent publish conflict: lab '{slot.lab_id}' committed at day {slot.day} period {p}.",
                                )

                tt = DatabaseAdapter.save_timetable(
                    db=db,
                    run_id=run_id,
                    academic_term=resolved_term,
                    schedule=opt_result.schedule,
                    academic_year_id=req.academic_year_id,
                    section_id=req.section_id,
                    publish=req.publish,
                    commit=False,
                )
                timetable_id = tt.id

        return GenerationResponse(
            run_id=run_id,
            timetable_id=timetable_id,
            academic_term=resolved_term,
            status=opt_result.status.value,
            solve_time_seconds=opt_result.solve_time_seconds,
            objective_value=opt_result.objective_value,
            is_partial=opt_result.is_partial,
            scheduled_sessions_count=opt_result.scheduled_count,
            unscheduled_sessions_count=opt_result.unscheduled_count,
            validation_report=val_summary,
            diagnosis_report=diag_dict,
            error_message=opt_result.error_message,
        )

    @staticmethod
    def publish_timetable(db: Session, timetable_id: str, confirm_regenerate: bool = False) -> Dict:
        with serialized_write_transaction(db):
            tt = db.query(TimetableModel).filter(TimetableModel.id == timetable_id).first()
            if not tt:
                raise HTTPException(status_code=404, detail=f"Timetable '{timetable_id}' not found.")

            prior_q = db.query(TimetableModel).filter(
                TimetableModel.is_published == True,
                TimetableModel.academic_term == tt.academic_term,
                TimetableModel.id != tt.id,
            )
            if tt.section_id is not None:
                prior_q = prior_q.filter(TimetableModel.section_id == tt.section_id)
            else:
                prior_q = prior_q.filter(TimetableModel.section_id.is_(None))
                if tt.academic_year_id is not None:
                    prior_q = prior_q.filter(TimetableModel.academic_year_id == tt.academic_year_id)

            existing_pub = prior_q.first()
            if existing_pub and not confirm_regenerate:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Active published timetable '{existing_pub.id}' already exists for this scope. Pass confirm_regenerate=True to replace it.",
                )

            ext_fac, ext_lab = DatabaseAdapter.load_external_commitments(
                db,
                academic_term=tt.academic_term,
                exclude_academic_year_id=tt.academic_year_id if tt.section_id is None else None,
                exclude_timetable_id=tt.id,
                exclude_section_ids={tt.section_id} if tt.section_id else None,
            )
            entries = db.query(TimetableEntryModel).filter(TimetableEntryModel.timetable_id == tt.id).all()
            for e in entries:
                fac_ids = json.loads(e.faculty_ids_json or "[]") if getattr(e, "faculty_ids_json", None) else []
                if not fac_ids and e.faculty_id:
                    fac_ids = [e.faculty_id]
                for p in range(e.start_period, e.start_period + e.duration):
                    for fid in fac_ids:
                        if (e.day, p) in ext_fac.get(fid, set()):
                            raise HTTPException(
                                status_code=status.HTTP_409_CONFLICT,
                                detail=f"Cannot publish '{tt.id}': faculty '{fid}' conflicts with published commitment on day {e.day} period {p}.",
                            )
                    if e.laboratory_id and (e.day, p) in ext_lab.get(e.laboratory_id, set()):
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Cannot publish '{tt.id}': lab '{e.laboratory_id}' conflicts on day {e.day} period {p}.",
                        )

            for old_tt in prior_q.all():
                old_tt.is_published = False
            tt.is_published = True
            return {"timetable_id": tt.id, "is_published": True, "section_id": tt.section_id}

