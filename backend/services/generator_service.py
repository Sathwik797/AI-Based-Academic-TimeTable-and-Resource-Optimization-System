"""
Service orchestrating CP-SAT timetable generation, validation, and database persistence.
"""
import json
import hashlib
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

        if req.academic_year_id:
            year = db.get(AcademicYearModel, req.academic_year_id)
            if not year:
                raise HTTPException(404, "Selected academic year does not exist.")
            if year.academic_term != resolved_term:
                raise HTTPException(400, "Academic term does not match the selected academic year.")
        if req.section_id:
            selected = db.get(SectionModel, req.section_id)
            if selected and (selected.academic_year.academic_term != resolved_term or (
                    req.academic_year_id and selected.academic_year_id != req.academic_year_id)):
                raise HTTPException(400, "Section, academic year and term must describe the same generation scope.")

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
            academic_term=resolved_term,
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
            external_faculty_blocks=inputs["external_faculty_blocks"],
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

        # Freeze precisely the sections selected at solve time, including sections
        # with no scheduled entries in a partial result.
        run_payload["section_ids"] = sorted(section.id for section in inputs["sections"])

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
                tt = DatabaseAdapter.save_timetable(
                    db=db,
                    run_id=run_id,
                    academic_term=resolved_term,
                    schedule=opt_result.schedule,
                    academic_year_id=req.academic_year_id,
                    section_id=req.section_id,
                    publish=False,
                    commit=False,
                )
                db.flush()
                if req.publish:
                    GeneratorService._publish_timetable(db, tt.id, req.confirm_regenerate)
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
            return GeneratorService._publish_timetable(db, timetable_id, confirm_regenerate)

    @staticmethod
    def _publish_timetable(db: Session, timetable_id: str, confirm_regenerate: bool = False) -> Dict:
        # Caller holds the same write lock used by manual edits.
        from backend.services.timetable_service import TimetableService

        tt = db.query(TimetableModel).filter(TimetableModel.id == timetable_id).first()
        if not tt:
            raise HTTPException(404, f"Timetable '{timetable_id}' not found.")
        report, replaceable = TimetableService.validate_persisted_timetable(
            db, tt, replace_existing_scope=True,
        )
        if replaceable and not confirm_regenerate:
            raise HTTPException(409, "Active published timetable exists for this scope. Pass confirm_regenerate=True to replace it.")
        if not report.is_valid:
            raise HTTPException(409, {"message": "Confirmation rejected: hard constraints violated.",
                                      "conflict_details": report.violation_details})
        scope = DatabaseAdapter.timetable_section_ids(tt)
        if tt.section_id is None:
            existing = [db.get(TimetableModel, GeneratorService._section_timetable_id(tt.id, sec)) for sec in sorted(scope)]
            if any(existing):
                if all(row is not None and row.is_published for row in existing):
                    return {"timetable_id": tt.id, "is_published": True, "section_id": None,
                            "confirmed_timetable_ids": [row.id for row in existing]}
                raise HTTPException(409, "This combined candidate was already confirmed and subsequently replaced. Generate a new draft; historical section records are preserved.")

        # Each affected legacy combined record is retained as history. Copy only
        # its unaffected sections before retiring its all-or-nothing active flag.
        for previous in db.query(TimetableModel).filter(TimetableModel.id.in_(replaceable)).all():
            for sec in sorted(DatabaseAdapter.timetable_section_ids(previous) - scope):
                GeneratorService._confirm_section_copy(db, previous, sec)
            previous.is_published = False

        if tt.section_id:
            tt.is_published = True
            confirmed_ids = [tt.id]
        else:
            confirmed_ids = [GeneratorService._confirm_section_copy(db, tt, sec).id for sec in sorted(scope)]
            tt.is_published = False  # Combined candidate retained as immutable history.
        db.flush()
        # Verify the active-owner invariant inside the same transaction.
        DatabaseAdapter.replacement_timetable_ids(db, tt.academic_term, None, None, set())
        return {"timetable_id": tt.id, "is_published": True, "section_id": tt.section_id,
                "confirmed_timetable_ids": confirmed_ids}

    @staticmethod
    def _section_timetable_id(source_id, section_id):
        digest = hashlib.sha256(f"{source_id}\0{section_id}".encode()).hexdigest()[:40]
        return f"TT_SECTION_{digest}"

    @staticmethod
    def _confirm_section_copy(db, source, section_id):
        """Reuse existing run/section relationships; never move or delete historical entries."""
        identity = GeneratorService._section_timetable_id(source.id, section_id)
        if db.get(TimetableModel, identity) is not None:
            raise HTTPException(409, "Historical section confirmation already exists; generate a new candidate.")
        section = db.get(SectionModel, section_id)
        if section is None or section.academic_year.academic_term != source.academic_term:
            raise HTTPException(409, "Candidate section no longer belongs to the recorded academic term.")
        result = TimetableModel(id=identity, run_id=source.run_id, academic_term=source.academic_term,
                               academic_year_id=section.academic_year_id, section_id=section_id,
                               is_published=True)
        db.add(result)
        for index, entry in enumerate(source.entries):
            if entry.assignment.section_id != section_id:
                continue
            db.add(TimetableEntryModel(
                id=f"{identity}_E{index}", timetable_id=identity,
                assignment_id=entry.assignment_id, faculty_id=entry.faculty_id,
                session_id=entry.session_id, session_index=entry.session_index,
                faculty_ids_json=entry.faculty_ids_json, snapshot_json=entry.snapshot_json,
                day=entry.day, start_period=entry.start_period, duration=entry.duration,
                classroom_id=entry.classroom_id, laboratory_id=entry.laboratory_id,
            ))
        return result
