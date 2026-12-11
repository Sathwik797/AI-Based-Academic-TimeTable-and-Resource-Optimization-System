"""
Service handling timetable retrieval (by Section, Faculty, Lab, Dept)
and manual timetable editing with strict hard-constraint revalidation.
"""
import json
from typing import Dict, List, Optional
from sqlalchemy.orm import Session, joinedload
from backend.adapter import DatabaseAdapter
from backend.transaction import serialized_write_transaction
from backend.models import (
    AcademicYearModel,
    ClassroomModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyModel,
    LaboratoryModel,
    OptimizationRunModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)
from backend.schemas import (
    AnalyticsItem,
    BenchmarkAlgorithmSummary,
    BenchmarkComparisonResponse,
    BenchmarkComponentMetric,
    ConflictingConfirmedSectionItem,
    DashboardAnalyticsResponse,
    DashboardSummaryResponse,
    DepartmentProgressItem,
    ManualEditResponse,
    RecentGenerationItem,
    SectionReviewItem,
    TimetableEntryRead,
    TimetableEntryUpdate,
    TimetableGridCell,
    TimetableReviewSummaryResponse,
    TimetableViewResponse,
    WorkloadBucketItem,
)
from optimizer.baseline_greedy import GreedyBaselineScheduler
from optimizer.engine import TimetableOptimizer
from optimizer.evaluator import ScheduleEvaluator
from optimizer.models import SubjectType
from optimizer.preprocessor import DataPreprocessor
from optimizer.validator import ScheduledSlot, TimetableValidator


class TimetableService:
    @staticmethod
    def get_latest_timetable(db: Session, academic_term: Optional[str] = None) -> Optional[TimetableModel]:
        query = db.query(TimetableModel)
        if academic_term:
            query = query.filter(TimetableModel.academic_term == academic_term)
        published = query.filter(TimetableModel.is_published == True).order_by(TimetableModel.created_at.desc()).first()
        if published:
            return published
        return query.order_by(TimetableModel.created_at.desc()).first()

    @staticmethod
    def get_active_timetables(db: Session, academic_term: Optional[str] = None) -> List[TimetableModel]:
        """Returns all active published timetables for a term (supporting multi-branch generation)."""
        query = db.query(TimetableModel).filter(TimetableModel.is_published == True)
        if academic_term:
            query = query.filter(TimetableModel.academic_term == academic_term)
        published = query.order_by(TimetableModel.created_at.desc()).all()
        if published:
            return published
        fallback = TimetableService.get_latest_timetable(db, academic_term=academic_term)
        return [fallback] if fallback else []

    @staticmethod
    def get_runs(db: Session, academic_term: Optional[str] = None) -> List[OptimizationRunModel]:
        runs = db.query(OptimizationRunModel).order_by(OptimizationRunModel.created_at.desc()).all()
        if not academic_term:
            return runs
        filtered = []
        for r in runs:
            if r.validation_report_json:
                try:
                    data = json.loads(r.validation_report_json)
                    if data.get("academic_term") == academic_term:
                        filtered.append(r)
                except Exception:
                    pass
        return filtered

    @staticmethod
    def _entry_faculty_ids(entry: TimetableEntryModel) -> List[str]:
        asg = entry.assignment
        if asg and not getattr(asg, "requires_faculty", True):
            return []
        if getattr(entry, "faculty_ids_json", None):
            try:
                parsed = [fid for fid in json.loads(entry.faculty_ids_json) if fid]
                if parsed:
                    return parsed
            except Exception:
                pass
        if entry.faculty_id:
            return [entry.faculty_id]
        if asg and asg.faculty_id:
            return [asg.faculty_id]
        return []

    @staticmethod
    def _build_grid_cell(entry: TimetableEntryModel, faculty_name_map: Optional[Dict[str, str]] = None) -> TimetableGridCell:
        asg = entry.assignment
        sub = asg.subject
        fac = entry.faculty or asg.faculty
        sec = asg.section
        cr = entry.classroom
        lab = entry.laboratory

        fac_ids = TimetableService._entry_faculty_ids(entry)
        if not getattr(asg, "requires_faculty", True):
            fac_id_display: Optional[str] = None
            fac_name_display = "No Faculty"
            fac_names: List[str] = []
        else:
            if faculty_name_map:
                fac_names = [faculty_name_map.get(fid, fid) for fid in fac_ids]
            else:
                fac_names = [fac.name] if fac and len(fac_ids) == 1 else fac_ids
            fac_id_display = fac_ids[0] if fac_ids else "UNASSIGNED"
            fac_name_display = " / ".join(fac_names) if fac_names else (fac.name if fac else "Unassigned")

        periods_occupied = list(range(entry.start_period, entry.start_period + entry.duration))

        return TimetableGridCell(
            entry_id=entry.id,
            session_id=entry.session_id or f"{asg.id}_S{entry.session_index}",
            assignment_id=asg.id,
            subject_code=sub.code,
            subject_name=sub.name,
            subject_type=sub.subject_type,
            faculty_id=fac_id_display,
            faculty_name=fac_name_display,
            faculty_ids=fac_ids,
            faculty_names=fac_names,
            section_id=sec.id,
            section_name=sec.name,
            batch_id=asg.batch_id,
            classroom_id=cr.id,
            classroom_name=cr.name,
            laboratory_id=lab.id if lab else None,
            laboratory_name=lab.name if lab else None,
            day=entry.day,
            start_period=entry.start_period,
            duration=entry.duration,
            periods=periods_occupied,
        )

    @classmethod
    def get_section_timetable(
        cls,
        db: Session,
        section_id: str,
        academic_term: Optional[str] = None,
        timetable_id: Optional[str] = None,
    ) -> TimetableViewResponse:
        sec = db.query(SectionModel).filter(SectionModel.id == section_id).first()
        if not sec:
            raise ValueError(f"Section {section_id} not found")

        if timetable_id:
            specific = db.query(TimetableModel).filter(TimetableModel.id == timetable_id).first()
            tts = [specific] if specific else []
        else:
            tts = cls.get_active_timetables(db, academic_term=academic_term)
        cells = []
        if tts:
            tt_ids = [t.id for t in tts]
            fac_map = {f.id: f.name for f in db.query(FacultyModel).all()}
            entries = (
                db.query(TimetableEntryModel)
                .join(CourseAssignmentModel)
                .filter(
                    TimetableEntryModel.timetable_id.in_(tt_ids),
                    CourseAssignmentModel.section_id == section_id,
                )
                .all()
            )
            cells = [cls._build_grid_cell(e, fac_map) for e in entries]

        return TimetableViewResponse(
            view_type="section",
            entity_id=sec.id,
            entity_name=sec.name,
            academic_term=tts[0].academic_term if tts else (academic_term or "No timetable generated"),
            cells=cells,
        )

    @classmethod
    def get_faculty_timetable(
        cls, db: Session, faculty_id: str, academic_term: Optional[str] = None
    ) -> TimetableViewResponse:
        fac = db.query(FacultyModel).filter(FacultyModel.id == faculty_id).first()
        if not fac:
            raise ValueError(f"Faculty {faculty_id} not found")

        tts = cls.get_active_timetables(db, academic_term=academic_term)
        cells = []
        if tts:
            tt_ids = [t.id for t in tts]
            fac_map = {f.id: f.name for f in db.query(FacultyModel).all()}
            all_entries = (
                db.query(TimetableEntryModel)
                .join(CourseAssignmentModel)
                .filter(TimetableEntryModel.timetable_id.in_(tt_ids))
                .all()
            )
            cells = [
                cls._build_grid_cell(e, fac_map)
                for e in all_entries
                if faculty_id in cls._entry_faculty_ids(e)
            ]

        return TimetableViewResponse(
            view_type="faculty",
            entity_id=fac.id,
            entity_name=fac.name,
            academic_term=tts[0].academic_term if tts else (academic_term or "No timetable generated"),
            cells=cells,
        )

    @classmethod
    def get_laboratory_timetable(
        cls, db: Session, lab_id: str, academic_term: Optional[str] = None
    ) -> TimetableViewResponse:
        lab = db.query(LaboratoryModel).filter(LaboratoryModel.id == lab_id).first()
        if not lab:
            raise ValueError(f"Laboratory {lab_id} not found")

        tts = cls.get_active_timetables(db, academic_term=academic_term)
        cells = []
        if tts:
            tt_ids = [t.id for t in tts]
            entries = (
                db.query(TimetableEntryModel)
                .filter(
                    TimetableEntryModel.timetable_id.in_(tt_ids),
                    TimetableEntryModel.laboratory_id == lab_id,
                )
                .all()
            )
            cells = [cls._build_grid_cell(e) for e in entries]

        return TimetableViewResponse(
            view_type="laboratory",
            entity_id=lab.id,
            entity_name=lab.name,
            academic_term=tts[0].academic_term if tts else (academic_term or "No timetable generated"),
            cells=cells,
        )

    @classmethod
    def get_department_timetable(
        cls, db: Session, department_id: str, academic_term: Optional[str] = None
    ) -> TimetableViewResponse:
        dept = db.query(DepartmentModel).filter(DepartmentModel.id == department_id).first()
        if not dept:
            raise ValueError(f"Department {department_id} not found")

        tts = cls.get_active_timetables(db, academic_term=academic_term)
        cells = []
        if tts:
            tt_ids = [t.id for t in tts]
            entries = (
                db.query(TimetableEntryModel)
                .join(CourseAssignmentModel)
                .join(SectionModel)
                .filter(
                    TimetableEntryModel.timetable_id.in_(tt_ids),
                    SectionModel.department_id == department_id,
                )
                .all()
            )
            cells = [cls._build_grid_cell(e) for e in entries]

        return TimetableViewResponse(
            view_type="department",
            entity_id=dept.id,
            entity_name=dept.name,
            academic_term=tts[0].academic_term if tts else (academic_term or "No timetable generated"),
            cells=cells,
        )

    @classmethod
    def validate_persisted_timetable(cls, db, tt, entry_id=None, update=None, replace_existing_scope=False):
        """Reconstruct and independently validate against current confirmed commitments."""
        all_entries = db.query(TimetableEntryModel).filter(
            TimetableEntryModel.timetable_id == tt.id
        ).all()
        # Load the actual TimeGridConfig, academic_term, and external cross-branch commitments
        config_id = tt.optimization_run.config_id if (tt and tt.optimization_run) else None
        academic_term = tt.academic_term if tt else None
        allocate_lab_rooms = (
            bool(tt.optimization_run.allocate_lab_rooms)
            if (tt and tt.optimization_run and getattr(tt.optimization_run, "allocate_lab_rooms", None) is not None)
            else True
        )
        inputs = DatabaseAdapter.load_optimizer_inputs(
            db,
            config_id=config_id,
            academic_term=academic_term,
            academic_year_id=tt.academic_year_id if tt else None,
            include_external_commitments=True,
            exclude_timetable_id=tt.id if tt else None,
            section_ids=sorted(DatabaseAdapter.timetable_section_ids(tt)),
            replace_existing_scope=replace_existing_scope,
        )

        # Build hypothetical schedule preserving persisted session_id & co-teaching faculty
        asg_counter: Dict[str, int] = {}
        proposed_slots: List[ScheduledSlot] = []
        for e in all_entries:
            asg = e.assignment
            sub = asg.subject
            asg_counter[asg.id] = asg_counter.get(asg.id, 0) + 1
            sess_idx = asg_counter[asg.id]

            day = update.day if update is not None and e.id == entry_id else e.day
            start_p = update.start_period if update is not None and e.id == entry_id else e.start_period
            lab_id = update.laboratory_id if (update is not None and e.id == entry_id and update.laboratory_id is not None) else e.laboratory_id
            fac_ids = tuple(cls._entry_faculty_ids(e))
            effective_fac_id = fac_ids[0] if fac_ids else None

            periods = list(range(start_p, start_p + e.duration))
            slot = ScheduledSlot(
                session_id=e.session_id or f"{asg.id}_S{sess_idx}",
                assignment_id=asg.id,
                subject_id=asg.subject_id,
                section_id=asg.section_id,
                faculty_id=effective_fac_id,
                faculty_ids=fac_ids,
                day=day,
                start_period=start_p,
                duration=e.duration,
                periods=periods,
                subject_type=SubjectType(sub.subject_type),
                classroom_id=e.classroom_id,
                lab_id=lab_id,
                batch_id=asg.batch_id,
            )
            proposed_slots.append(slot)

        # Independent revalidation (including cross-branch/section commitments and workload limits)
        pre = DataPreprocessor(
            inputs["time_config"],
            inputs["sections"],
            inputs["laboratories"],
            inputs["subjects"],
            inputs["assignments"],
            inputs["faculty_eligibility"],
            inputs["faculty_availability"],
            batches=inputs["batches"],
            faculty=inputs["faculty"],
            external_lab_blocks=inputs["external_lab_blocks"],
            external_faculty_blocks=inputs["external_faculty_blocks"],
            allocate_lab_rooms=allocate_lab_rooms,
        )
        sessions = pre.generate_sessions()

        validator = TimetableValidator(
            time_config=inputs["time_config"],
            sessions=sessions,
            sections=inputs["sections"],
            laboratories=inputs["laboratories"],
            subjects=inputs["subjects"],
            faculty_availability={k: v.unavailable_slots for k, v in inputs["faculty_availability"].items()},
            faculty_eligibility={k: v.eligible_subject_ids for k, v in inputs["faculty_eligibility"].items()},
            faculty=inputs["faculty"],
            external_lab_blocks=inputs["external_lab_blocks"],
            external_faculty_blocks=inputs["external_faculty_blocks"],
            allocate_lab_rooms=allocate_lab_rooms,
        )

        tt_is_partial = False
        if tt and tt.optimization_run and tt.optimization_run.validation_report_json:
            try:
                tt_is_partial = bool(json.loads(tt.optimization_run.validation_report_json).get("is_partial", False))
            except Exception:
                tt_is_partial = False

        report = validator.validate(proposed_slots, allow_partial=tt_is_partial)

        return report, inputs["replaceable_timetable_ids"]

    @classmethod
    def edit_timetable_entry(cls, db, entry_id, update):
        with serialized_write_transaction(db):
            target_entry = db.query(TimetableEntryModel).filter(TimetableEntryModel.id == entry_id).first()
            if not target_entry:
                return ManualEditResponse(success=False, message=f"Entry {entry_id} not found")
            report, _ = cls.validate_persisted_timetable(
                db, target_entry.timetable, entry_id, update,
                replace_existing_scope=not target_entry.timetable.is_published,
            )
            if not report.is_valid:
                return ManualEditResponse(
                    success=False, message="Manual edit rejected: hard constraints violated.",
                    conflict_details=report.violation_details,
                )
            target_entry.day = update.day
            target_entry.start_period = update.start_period
            if update.laboratory_id is not None:
                target_entry.laboratory_id = update.laboratory_id
            db.flush()
            result = ManualEditResponse(
                success=True, message="Timetable entry successfully updated and revalidated.",
                updated_entry=TimetableEntryRead.model_validate(target_entry), conflict_details=[],
            )
        return result

    @classmethod
    def get_latest_analytics(
        cls, db: Session, academic_term: Optional[str] = None
    ) -> DashboardAnalyticsResponse:
        """Computes live analytics from the latest persisted timetable and optimization run."""
        runs = cls.get_runs(db, academic_term=academic_term)
        latest_run = runs[0] if runs else None
        tt = cls.get_latest_timetable(db, academic_term=academic_term)

        if not tt and not latest_run:
            return DashboardAnalyticsResponse(has_timetable=False, academic_term=academic_term)

        labs_by_id = {l.id: l for l in db.query(LaboratoryModel).all()}
        fac_by_id = {f.id: f for f in db.query(FacultyModel).all()}

        val_data = {}
        if latest_run and latest_run.validation_report_json:
            try:
                val_data = json.loads(latest_run.validation_report_json)
            except Exception:
                val_data = {}

        if not tt:
            return DashboardAnalyticsResponse(
                has_timetable=False,
                academic_term=val_data.get("academic_term", academic_term),
                latest_run_id=latest_run.id if latest_run else None,
                latest_status=latest_run.status if latest_run else None,
                is_valid=val_data.get("is_valid"),
                hard_violations_count=val_data.get("hard_violations_count"),
                solve_time_seconds=latest_run.solve_time_seconds if latest_run else None,
                objective_value=latest_run.objective_value if latest_run else None,
                is_partial=bool(val_data.get("is_partial", False)),
                diagnosis_report=val_data.get("diagnosis_report"),
            )

        entries = db.query(TimetableEntryModel).filter(TimetableEntryModel.timetable_id == tt.id).all()
        lab_counts: Dict[str, int] = {l_id: 0 for l_id in labs_by_id}
        fac_counts: Dict[str, int] = {}

        for e in entries:
            if e.laboratory_id and e.laboratory_id in lab_counts:
                lab_counts[e.laboratory_id] += e.duration
            fac_id = e.faculty_id or e.assignment.faculty_id
            if fac_id:
                fac_counts[fac_id] = fac_counts.get(fac_id, 0) + e.duration

        # Expected sessions count for this term
        inputs = DatabaseAdapter.load_optimizer_inputs(db, academic_term=tt.academic_term)
        expected_sessions = len(
            DataPreprocessor(
                inputs["time_config"],
                inputs["sections"],
                inputs["laboratories"],
                inputs["subjects"],
                inputs["assignments"],
                inputs["faculty_eligibility"],
                inputs["faculty_availability"],
                batches=inputs["batches"],
            ).generate_sessions()
        )

        lab_items = [
            AnalyticsItem(
                id=l_id,
                name=labs_by_id[l_id].name,
                periods=cnt,
                capacity=labs_by_id[l_id].capacity,
            )
            for l_id, cnt in lab_counts.items()
        ]
        fac_items = sorted(
            [
                AnalyticsItem(
                    id=f_id,
                    name=fac_by_id[f_id].name if f_id in fac_by_id else f_id,
                    periods=cnt,
                )
                for f_id, cnt in fac_counts.items()
            ],
            key=lambda x: x.periods,
            reverse=True,
        )

        run_obj = tt.optimization_run
        tt_val = {}
        if run_obj and run_obj.validation_report_json:
            try:
                tt_val = json.loads(run_obj.validation_report_json)
            except Exception:
                tt_val = {}

        return DashboardAnalyticsResponse(
            has_timetable=True,
            academic_term=tt.academic_term,
            timetable_id=tt.id,
            latest_run_id=run_obj.id if run_obj else None,
            latest_status=run_obj.status if run_obj else None,
            is_valid=tt_val.get("is_valid"),
            hard_violations_count=tt_val.get("hard_violations_count"),
            solve_time_seconds=run_obj.solve_time_seconds if run_obj else None,
            objective_value=run_obj.objective_value if run_obj else None,
            is_partial=bool(tt_val.get("is_partial", False)),
            total_slots_scheduled=len(entries),
            expected_slots=expected_sessions,
            lab_utilization=lab_items,
            faculty_workload=fac_items,
            diagnosis_report=tt_val.get("diagnosis_report"),
        )

    @classmethod
    def run_live_benchmark(
        cls, db: Session, academic_term: Optional[str] = None, random_seed: int = 42
    ) -> BenchmarkComparisonResponse:
        """Runs CP-SAT and Greedy Baseline on identical DB inputs for live comparison."""
        resolved_term = academic_term
        if not resolved_term:
            first_ay = db.query(AcademicYearModel).first()
            resolved_term = first_ay.academic_term if first_ay else "UNSPECIFIED"

        inputs = DatabaseAdapter.load_optimizer_inputs(db, academic_term=resolved_term)
        weights = inputs["weights"]

        opt = TimetableOptimizer(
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
            weights=weights,
        )
        res_cpsat = opt.solve(time_limit_seconds=15.0, random_seed=random_seed)

        greedy = GreedyBaselineScheduler(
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
        )
        res_greedy = greedy.schedule()

        sessions = opt.preprocessor.generate_sessions()
        evaluator = ScheduleEvaluator(inputs["time_config"], sessions, weights=weights)
        cpsat_soft = evaluator.evaluate(res_cpsat.schedule)
        greedy_soft = evaluator.evaluate(res_greedy.schedule)

        components = [
            BenchmarkComponentMetric(
                constraint_id="S1",
                name="Faculty Idle Gaps",
                weight=weights.w_faculty_gaps,
                cpsat_raw=cpsat_soft.s1_faculty_gaps,
                cpsat_weighted=cpsat_soft.s1_faculty_gaps * weights.w_faculty_gaps,
                greedy_raw=greedy_soft.s1_faculty_gaps,
                greedy_weighted=greedy_soft.s1_faculty_gaps * weights.w_faculty_gaps,
            ),
            BenchmarkComponentMetric(
                constraint_id="S2",
                name="Consecutive Load (>3h)",
                weight=weights.w_consecutive_workload,
                cpsat_raw=cpsat_soft.s2_consecutive_workload,
                cpsat_weighted=cpsat_soft.s2_consecutive_workload * weights.w_consecutive_workload,
                greedy_raw=greedy_soft.s2_consecutive_workload,
                greedy_weighted=greedy_soft.s2_consecutive_workload * weights.w_consecutive_workload,
            ),
            BenchmarkComponentMetric(
                constraint_id="S3",
                name="Faculty Daily Overload (>4h)",
                weight=weights.w_daily_workload_balance,
                cpsat_raw=cpsat_soft.s3_daily_overload,
                cpsat_weighted=cpsat_soft.s3_daily_overload * weights.w_daily_workload_balance,
                greedy_raw=greedy_soft.s3_daily_overload,
                greedy_weighted=greedy_soft.s3_daily_overload * weights.w_daily_workload_balance,
            ),
            BenchmarkComponentMetric(
                constraint_id="S4",
                name="Weekly Workload Balance",
                weight=weights.w_weekly_workload_balance,
                cpsat_raw=cpsat_soft.s4_workload_variance,
                cpsat_weighted=cpsat_soft.s4_workload_variance * weights.w_weekly_workload_balance,
                greedy_raw=greedy_soft.s4_workload_variance,
                greedy_weighted=greedy_soft.s4_workload_variance * weights.w_weekly_workload_balance,
            ),
            BenchmarkComponentMetric(
                constraint_id="S5",
                name="Subject Day Clustering",
                weight=weights.w_subject_distribution,
                cpsat_raw=cpsat_soft.s5_subject_distribution_excess,
                cpsat_weighted=cpsat_soft.s5_subject_distribution_excess * weights.w_subject_distribution,
                greedy_raw=greedy_soft.s5_subject_distribution_excess,
                greedy_weighted=greedy_soft.s5_subject_distribution_excess * weights.w_subject_distribution,
            ),
            BenchmarkComponentMetric(
                constraint_id="S6",
                name="Undesirable Slots",
                weight=weights.w_undesirable_slots,
                cpsat_raw=cpsat_soft.s6_undesirable_slots,
                cpsat_weighted=cpsat_soft.s6_undesirable_slots * weights.w_undesirable_slots,
                greedy_raw=greedy_soft.s6_undesirable_slots,
                greedy_weighted=greedy_soft.s6_undesirable_slots * weights.w_undesirable_slots,
            ),
            BenchmarkComponentMetric(
                constraint_id="S7",
                name="Lab Fragmentation",
                weight=weights.w_lab_fragmentation,
                cpsat_raw=cpsat_soft.s7_lab_fragmentation,
                cpsat_weighted=cpsat_soft.s7_lab_fragmentation * weights.w_lab_fragmentation,
                greedy_raw=greedy_soft.s7_lab_fragmentation,
                greedy_weighted=greedy_soft.s7_lab_fragmentation * weights.w_lab_fragmentation,
            ),
            BenchmarkComponentMetric(
                constraint_id="S8",
                name="Student Section Gaps",
                weight=weights.w_section_gaps,
                cpsat_raw=cpsat_soft.s8_section_gaps,
                cpsat_weighted=cpsat_soft.s8_section_gaps * weights.w_section_gaps,
                greedy_raw=greedy_soft.s8_section_gaps,
                greedy_weighted=greedy_soft.s8_section_gaps * weights.w_section_gaps,
            ),
        ]

        reduction = None
        if res_greedy.is_feasible and greedy_soft.total_weighted_penalty > 0:
            reduction = round(
                ((greedy_soft.total_weighted_penalty - cpsat_soft.total_weighted_penalty) / greedy_soft.total_weighted_penalty) * 100.0,
                1,
            )

        return BenchmarkComparisonResponse(
            academic_term=resolved_term,
            random_seed=random_seed,
            cpsat=BenchmarkAlgorithmSummary(
                status=res_cpsat.status.value,
                hard_violations=res_cpsat.validation_report.hard_violations_count if res_cpsat.validation_report else -1,
                scheduled_sessions=len(res_cpsat.schedule),
                total_sessions=len(sessions),
                execution_time_ms=round(res_cpsat.solve_time_seconds * 1000, 2),
                total_weighted_penalty=cpsat_soft.total_weighted_penalty,
            ),
            greedy=BenchmarkAlgorithmSummary(
                status="FEASIBLE" if res_greedy.is_feasible else "INFEASIBLE",
                hard_violations=res_greedy.validation_report.hard_violations_count if res_greedy.validation_report else -1,
                scheduled_sessions=res_greedy.scheduled_sessions_count,
                total_sessions=res_greedy.total_requested_sessions,
                execution_time_ms=round(res_greedy.solve_time_seconds * 1000, 2),
                total_weighted_penalty=greedy_soft.total_weighted_penalty,
            ),
            penalty_reduction_percent=reduction,
            components=components,
        )

    @classmethod
    def get_dashboard_summary(
        cls, db: Session, academic_term: Optional[str] = None
    ) -> DashboardSummaryResponse:
        """
        Consolidated term-scoped dashboard summary reusing Phase 1A workload limits
        and Phase 1B active-confirmation scope logic.
        """
        resolved_term = academic_term
        if not resolved_term:
            first_ay = db.query(AcademicYearModel).order_by(AcademicYearModel.academic_term).first()
            resolved_term = first_ay.academic_term if first_ay else None

        departments = db.query(DepartmentModel).order_by(DepartmentModel.code).all()
        dept_by_id = {d.id: d for d in departments}
        academic_years = db.query(AcademicYearModel).all()
        ay_by_id = {ay.id: ay for ay in academic_years}
        all_sections = db.query(SectionModel).all()
        sec_by_id = {s.id: s for s in all_sections}
        all_faculty = db.query(FacultyModel).all()

        if resolved_term:
            term_ay_ids = {ay.id for ay in academic_years if ay.academic_term == resolved_term}
            term_sections = [s for s in all_sections if s.academic_year_id in term_ay_ids]
        else:
            term_sections = all_sections
        term_section_ids = {s.id for s in term_sections}

        # Active confirmed timetables (Phase 1B scope logic)
        published_query = db.query(TimetableModel).filter(TimetableModel.is_published == True)
        if resolved_term:
            published_query = published_query.filter(TimetableModel.academic_term == resolved_term)
        published_timetables = published_query.all()

        active_confirmed_section_ids = set()
        faculty_occupied_slots: Dict[str, set] = {}

        for tt in published_timetables:
            try:
                covered = DatabaseAdapter.timetable_section_ids(tt)
            except Exception:
                covered = {e.assignment.section_id for e in tt.entries if e.assignment}
            active_confirmed_section_ids.update(covered & term_section_ids if term_section_ids else covered)

            for entry in tt.entries:
                fac_ids = cls._entry_faculty_ids(entry)
                for fid in fac_ids:
                    slots = faculty_occupied_slots.setdefault(fid, set())
                    for p in range(entry.start_period, entry.start_period + entry.duration):
                        slots.add((entry.day, p))

        confirmed_count = len(active_confirmed_section_ids)
        pending_count = max(0, len(term_sections) - confirmed_count)

        # Department progress
        dept_progress: List[DepartmentProgressItem] = []
        for dept in departments:
            d_secs = [s for s in term_sections if s.department_id == dept.id]
            d_conf = sum(1 for s in d_secs if s.id in active_confirmed_section_ids)
            pct = round((d_conf / len(d_secs)) * 100) if d_secs else 0
            dept_progress.append(
                DepartmentProgressItem(
                    department_id=dept.id,
                    code=dept.code,
                    name=dept.name,
                    confirmed_sections=d_conf,
                    total_sections=len(d_secs),
                    progress_percent=pct,
                )
            )

        # College-wide faculty workload distribution (Phase 1A effective cap = min(30, max_weekly_periods or 30))
        bucket_defs = [
            ("≤ 12", lambda p: p <= 12),
            ("13–16", lambda p: 13 <= p <= 16),
            ("17–20", lambda p: 17 <= p <= 20),
            ("21–24", lambda p: 21 <= p <= 24),
            ("25–28", lambda p: 25 <= p <= 28),
            ("29–30", lambda p: 29 <= p <= 30),
            ("> 30", lambda p: p > 30),
        ]
        bucket_counts = [0] * len(bucket_defs)
        total_periods_sum = 0
        approaching_count = 0
        within_count = 0
        exceeding_count = 0

        for fac in all_faculty:
            periods = len(faculty_occupied_slots.get(fac.id, set()))
            total_periods_sum += periods
            effective_limit = min(30, fac.max_weekly_periods if fac.max_weekly_periods is not None else 30)
            if periods > effective_limit:
                exceeding_count += 1
            else:
                within_count += 1
                if periods >= 0.9 * effective_limit:
                    approaching_count += 1
            for idx, (_lbl, pred) in enumerate(bucket_defs):
                if pred(periods):
                    bucket_counts[idx] += 1
                    break

        avg_workload = round(total_periods_sum / len(all_faculty), 1) if all_faculty else 0.0
        workload_buckets = [
            WorkloadBucketItem(label=lbl, count=bucket_counts[idx])
            for idx, (lbl, _pred) in enumerate(bucket_defs)
        ]

        # Recent Timetable Generations
        all_assignments = db.query(CourseAssignmentModel).all()
        req_periods_by_sec: Dict[str, int] = {}
        for a in all_assignments:
            req_periods_by_sec[a.section_id] = req_periods_by_sec.get(a.section_id, 0) + a.weekly_periods

        runs = cls.get_runs(db, academic_term=resolved_term)
        run_ids = [r.id for r in runs[:10]]
        tt_by_run: Dict[str, TimetableModel] = {}
        if run_ids:
            for tt in db.query(TimetableModel).filter(TimetableModel.run_id.in_(run_ids)).all():
                tt_by_run[tt.run_id] = tt

        def _year_ord(y: int) -> str:
            return {1: "1st Year", 2: "2nd Year", 3: "3rd Year"}.get(y, f"{y}th Year")

        def _format_tt_name(scope_ids: List[str]) -> str:
            if not scope_ids:
                return resolved_term or "Timetable Run"
            secs = [sec_by_id[sid] for sid in scope_ids if sid in sec_by_id]
            if not secs:
                return f"{len(scope_ids)} Section(s)"
            dept_codes = sorted({dept_by_id[s.department_id].code for s in secs if s.department_id in dept_by_id})
            years = sorted({ay_by_id[s.academic_year_id].year_number for s in secs if s.academic_year_id in ay_by_id})
            if len(secs) == 1:
                s = secs[0]
                d_str = dept_codes[0] if dept_codes else ""
                y_str = _year_ord(years[0]) if years else ""
                parts = [p for p in (d_str, y_str, s.name) if p]
                return " · ".join(parts)
            sec_names = sorted(s.name for s in secs)
            sec_summary = ", ".join(sec_names[:2]) + (f" (+{len(sec_names) - 2})" if len(sec_names) > 2 else "")
            if len(dept_codes) == 1 and len(years) == 1:
                return f"{dept_codes[0]} · {_year_ord(years[0])} · {sec_summary}"
            return f"{', '.join(dept_codes)} · {len(secs)} Sections"

        recent_generations: List[RecentGenerationItem] = []
        for r in runs[:10]:
            val_data = {}
            if r.validation_report_json:
                try:
                    val_data = json.loads(r.validation_report_json)
                except Exception:
                    val_data = {}

            tt = tt_by_run.get(r.id)
            scope_ids: List[str] = list(val_data.get("section_ids") or [])
            if not scope_ids and tt:
                if tt.section_id:
                    scope_ids = [tt.section_id]
                else:
                    scope_ids = sorted({e.assignment.section_id for e in tt.entries if e.assignment})

            gen_mode_raw = getattr(r, "generation_mode", None)
            if gen_mode_raw == "sequential_section" or (not gen_mode_raw and len(scope_ids) == 1):
                gen_mode = "Sequential"
            elif gen_mode_raw == "joint" or (not gen_mode_raw and len(scope_ids) > 1):
                gen_mode = "Combined"
            else:
                gen_mode = "Unavailable"

            is_partial = bool(val_data.get("is_partial", False))
            is_failed = r.status in ("INFEASIBLE", "MODEL_INVALID", "UNKNOWN") or val_data.get("is_valid") is False

            req_periods: Optional[int] = sum(req_periods_by_sec.get(sid, 0) for sid in scope_ids) if scope_ids else None
            if tt is not None:
                sched_periods: Optional[int] = sum(e.duration for e in tt.entries)
            elif is_failed:
                sched_periods = 0
            elif val_data.get("total_slots_scheduled") is not None:
                sched_periods = int(val_data["total_slots_scheduled"])
            else:
                sched_periods = None

            if sched_periods is not None and req_periods is not None and req_periods > 0:
                comp_pct: Optional[int] = min(100, round((sched_periods / req_periods) * 100))
            elif is_failed:
                comp_pct = 0
            else:
                comp_pct = None

            if is_failed:
                row_status = "Failed"
            elif tt is not None and tt.is_published:
                row_status = "Confirmed"
            elif tt is not None and scope_ids and all(sid in active_confirmed_section_ids for sid in scope_ids):
                row_status = "Superseded"
            else:
                row_status = "Draft"

            recent_generations.append(
                RecentGenerationItem(
                    run_id=r.id,
                    timetable_id=tt.id if tt else None,
                    timetable_name=_format_tt_name(scope_ids),
                    generation_mode=gen_mode,
                    scheduled_periods=sched_periods,
                    required_periods=req_periods,
                    completion_percent=comp_pct,
                    status=row_status,
                    is_partial=is_partial,
                    generated_at=r.created_at,
                    primary_section_id=scope_ids[0] if scope_ids else None,
                )
            )

        return DashboardSummaryResponse(
            academic_term=resolved_term,
            departments_count=len(departments),
            sections_count=len(term_sections),
            faculty_count=len(all_faculty),
            confirmed_sections_count=confirmed_count,
            pending_sections_count=pending_count,
            confirmed_section_ids=sorted(active_confirmed_section_ids),
            department_progress=dept_progress,
            workload_buckets=workload_buckets,
            average_workload=avg_workload,
            approaching_limit_count=approaching_count,
            within_limit_count=within_count,
            exceeding_limit_count=exceeding_count,
            total_faculty_evaluated=len(all_faculty),
            recent_generations=recent_generations,
        )

    @classmethod
    def get_timetable_review_summary(
        cls, db: Session, timetable_id: str
    ) -> TimetableReviewSummaryResponse:
        """Returns section-wise period coverage, faculty counts, and replacement conflicts for a generated timetable."""
        tt = db.query(TimetableModel).filter(TimetableModel.id == timetable_id).first()
        if not tt:
            raise ValueError(f"Timetable '{timetable_id}' not found")

        run = tt.optimization_run
        val_data = {}
        if run and run.validation_report_json:
            try:
                val_data = json.loads(run.validation_report_json)
            except Exception:
                val_data = {}

        try:
            scope_ids = sorted(DatabaseAdapter.timetable_section_ids(tt))
        except Exception:
            scope_ids = sorted({e.assignment.section_id for e in tt.entries if e.assignment})

        sections = db.query(SectionModel).filter(SectionModel.id.in_(scope_ids)).all() if scope_ids else []
        sec_by_id = {s.id: s for s in sections}

        # Required periods per section
        asgs = db.query(CourseAssignmentModel).filter(CourseAssignmentModel.section_id.in_(scope_ids)).all() if scope_ids else []
        req_by_sec: Dict[str, int] = {}
        for a in asgs:
            req_by_sec[a.section_id] = req_by_sec.get(a.section_id, 0) + a.weekly_periods

        # Scheduled periods & unique faculty per section from this timetable's entries
        sched_by_sec: Dict[str, int] = {}
        fac_by_sec: Dict[str, set] = {}
        for e in tt.entries:
            sid = e.assignment.section_id if e.assignment else None
            if not sid:
                continue
            sched_by_sec[sid] = sched_by_sec.get(sid, 0) + e.duration
            for fid in cls._entry_faculty_ids(e):
                fac_by_sec.setdefault(sid, set()).add(fid)

        # Check active confirmed timetables in the same term for replacement conflicts
        confirmed_owner_by_sec: Dict[str, str] = {}
        published_in_term = (
            db.query(TimetableModel)
            .filter(
                TimetableModel.is_published == True,
                TimetableModel.academic_term == tt.academic_term,
                TimetableModel.id != tt.id,
            )
            .all()
        )
        for pub_tt in published_in_term:
            try:
                covered = DatabaseAdapter.timetable_section_ids(pub_tt)
            except Exception:
                covered = {e.assignment.section_id for e in pub_tt.entries if e.assignment}
            for sid in covered:
                if sid in scope_ids:
                    confirmed_owner_by_sec[sid] = pub_tt.id

        conflicts = [
            ConflictingConfirmedSectionItem(
                section_id=sid,
                section_name=sec_by_id[sid].name if sid in sec_by_id else sid,
                existing_timetable_id=pub_id,
            )
            for sid, pub_id in sorted(confirmed_owner_by_sec.items())
        ]

        section_items: List[SectionReviewItem] = []
        total_sched = 0
        total_req = 0
        for sid in scope_ids:
            s_obj = sec_by_id.get(sid)
            sched_p = sched_by_sec.get(sid, 0)
            req_p = req_by_sec.get(sid, 0)
            total_sched += sched_p
            total_req += req_p
            section_items.append(
                SectionReviewItem(
                    section_id=sid,
                    section_name=s_obj.name if s_obj else sid,
                    scheduled_periods=sched_p,
                    required_periods=req_p,
                    assigned_faculty_count=len(fac_by_sec.get(sid, set())),
                    is_complete=(req_p > 0 and sched_p >= req_p),
                    has_existing_confirmed=(sid in confirmed_owner_by_sec),
                )
            )

        return TimetableReviewSummaryResponse(
            timetable_id=tt.id,
            run_id=tt.run_id,
            academic_term=tt.academic_term,
            is_published=tt.is_published,
            solver_status=run.status if run else "UNKNOWN",
            solve_time_seconds=run.solve_time_seconds if run else 0.0,
            is_partial=bool(val_data.get("is_partial", False)),
            total_scheduled_periods=total_sched,
            total_required_periods=total_req,
            unscheduled_periods=max(0, total_req - total_sched),
            hard_violations_count=int(val_data.get("hard_violations_count") or 0),
            conflicting_confirmed_sections=conflicts,
            sections=section_items,
        )

