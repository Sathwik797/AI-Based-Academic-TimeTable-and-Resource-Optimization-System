"""
Bidirectional adapter between SQLAlchemy database models and the Phase 1 Optimizer models.
Guarantees zero information loss when converting from the database to the CP-SAT engine.
"""
import json
from typing import Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session
from fastapi import HTTPException
from backend.models import (
    AcademicYearModel,
    BatchModel,
    ClassroomModel,
    ConstraintConfigurationModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyAvailabilityModel,
    FacultyEligibilityModel,
    FacultyModel,
    LaboratoryModel,
    OptimizationRunModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)
from optimizer.models import (
    Batch,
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
from optimizer.validator import ScheduledSlot


class DatabaseAdapter:
    """Reads relational models from SQLAlchemy Session and constructs Optimizer domain objects."""

    @staticmethod
    def replacement_timetable_ids(db, academic_term, academic_year_id, section_id, section_ids, exclude_id=None):
        """Only exact publication scopes can be replaced without a publication redesign."""
        replaceable = set()
        owners = {}
        published = db.query(TimetableModel).filter(
            TimetableModel.is_published == True,
            TimetableModel.academic_term == academic_term,
        ).all()
        for tt in published:
            if tt.id == exclude_id:
                continue
            covered = {e.assignment.section_id for e in tt.entries}
            if tt.section_id:
                covered.add(tt.section_id)
            elif tt.academic_year_id:
                covered.update(s.id for s in db.query(SectionModel).filter(
                    SectionModel.academic_year_id == tt.academic_year_id).all())
            for sec in covered:
                if sec in owners:
                    raise HTTPException(409, f"Overlapping confirmed publication scopes for section {sec}: {owners[sec]}, {tt.id}. Publication redesign required; no commitments excluded.")
                owners[sec] = tt.id
            if not covered.intersection(section_ids):
                continue
            same_scope = (tt.section_id == section_id and (
                section_id is not None or tt.academic_year_id == academic_year_id
            ))
            if not same_scope or not covered.issubset(section_ids):
                raise HTTPException(409, f"Cannot replace scope overlapping confirmed timetable {tt.id}. Mixed section/combined publication requires publication redesign; existing commitments preserved.")
            replaceable.add(tt.id)
        return replaceable

    @staticmethod
    def load_external_commitments(
        db: Session,
        academic_term: str,
        exclude_academic_year_id: Optional[str] = None,
        exclude_timetable_id: Optional[str] = None,
        exclude_section_ids: Optional[Set[str]] = None,
        exclude_timetable_ids: Optional[Set[str]] = None,
        time_config: Optional[TimeGridConfig] = None,
    ) -> Tuple[Dict[str, Set[Tuple[int, int]]], Dict[str, Set[Tuple[int, int]]]]:
        """
        Loads occupied (day, period) slots for faculty and shared laboratories from
        active PUBLISHED timetables in the same academic_term belonging to OTHER branches/sections.
        Ignores draft, failed, superseded, and other-term timetables.
        """
        ext_faculty_blocks: Dict[str, Set[Tuple[int, int]]] = {}
        ext_lab_blocks: Dict[str, Set[Tuple[int, int]]] = {}

        tt_query = db.query(TimetableModel).filter(
            TimetableModel.is_published == True,
            TimetableModel.academic_term == academic_term,
        )
        if exclude_timetable_id is not None:
            tt_query = tt_query.filter(TimetableModel.id != exclude_timetable_id)

        published_tts = tt_query.all()
        for tt in published_tts:
            if tt.id in (exclude_timetable_ids or set()):
                continue
            entries = db.query(TimetableEntryModel).filter(TimetableEntryModel.timetable_id == tt.id).all()
            for e in entries:
                sec_id = e.assignment.section_id if e.assignment else None
                if exclude_section_ids is not None:
                    if sec_id in exclude_section_ids:
                        continue
                elif exclude_academic_year_id is not None and e.assignment and e.assignment.section:
                    if e.assignment.section.academic_year_id == exclude_academic_year_id:
                        continue

                if time_config and tt.optimization_run:
                    stored = json.loads(tt.optimization_run.config.time_grid_json)
                    if (set(stored["days"]) != set(time_config.days)
                            or stored["periods_per_day"] != time_config.periods_per_day
                            or set(stored["break_periods"]) != time_config.break_periods):
                        raise HTTPException(409, f"Confirmed timetable {tt.id} uses a different time grid; align college period coordinates before cumulative validation.")
                fac_ids: List[str] = []
                if getattr(e, "faculty_ids_json", None):
                    try:
                        fac_ids = [fid for fid in json.loads(e.faculty_ids_json) if fid]
                    except Exception:
                        fac_ids = []
                if not fac_ids:
                    eff = e.faculty_id or (e.assignment.faculty_id if e.assignment else None)
                    if eff:
                        fac_ids = [eff]

                for p in range(e.start_period, e.start_period + e.duration):
                    if time_config and (e.day not in time_config.days or p not in range(time_config.periods_per_day) or p in time_config.break_periods):
                        raise HTTPException(409, f"Confirmed entry {e.id} occupies an invalid teaching period.")
                    for fid in set(fac_ids):
                        blocks = ext_faculty_blocks.setdefault(fid, set())
                        if (e.day, p) in blocks:
                            raise HTTPException(409, f"Confirmed faculty collision for {fid} at day {e.day} period {p}; resolve existing publication conflicts first.")
                        blocks.add((e.day, p))
                    if e.laboratory_id:
                        ext_lab_blocks.setdefault(e.laboratory_id, set()).add((e.day, p))

        return ext_faculty_blocks, ext_lab_blocks

    @staticmethod
    def load_optimizer_inputs(
        db: Session,
        config_id: Optional[str] = None,
        academic_term: Optional[str] = None,
        academic_year_id: Optional[str] = None,
        include_external_commitments: bool = False,
        exclude_timetable_id: Optional[str] = None,
        section_ids: Optional[List[str]] = None,
        replace_existing_scope: bool = True,
    ) -> Dict:
        # 1. Departments
        dept_models = db.query(DepartmentModel).all()
        departments = [
            Department(id=d.id, name=d.name, code=d.code)
            for d in dept_models
        ]

        # 2. Classrooms
        cr_models = db.query(ClassroomModel).all()
        classrooms = [
            Classroom(id=cr.id, name=cr.name, capacity=cr.capacity)
            for cr in cr_models
        ]

        # Determine academic-year scope if filtering is requested
        scoped_year_ids: Optional[Set[str]] = None
        if academic_term is not None or academic_year_id is not None:
            ay_query = db.query(AcademicYearModel)
            if academic_term is not None:
                ay_query = ay_query.filter(AcademicYearModel.academic_term == academic_term)
            if academic_year_id is not None:
                ay_query = ay_query.filter(AcademicYearModel.id == academic_year_id)
            scoped_year_ids = {ay.id for ay in ay_query.all()}

        # 3. Sections (filtered by section_ids or academic-year scope if specified)
        sec_query = db.query(SectionModel)
        if section_ids is not None:
            sec_models = sec_query.filter(SectionModel.id.in_(section_ids)).all() if section_ids else []
        elif scoped_year_ids is not None:
            if not scoped_year_ids:
                sec_models = []
            else:
                sec_models = sec_query.filter(SectionModel.academic_year_id.in_(scoped_year_ids)).all()
        else:
            sec_models = sec_query.all()

        sections = [
            Section(
                id=s.id,
                department_id=s.department_id,
                name=s.name,
                fixed_classroom_id=s.fixed_classroom_id,
                student_count=s.student_count,
            )
            for s in sec_models
        ]
        scoped_section_ids = {s.id for s in sections}

        # 3b. Batches (filtered to scoped sections)
        if section_ids is not None or scoped_year_ids is not None:
            if not scoped_section_ids:
                batch_models = []
            else:
                batch_models = db.query(BatchModel).filter(BatchModel.section_id.in_(scoped_section_ids)).all()
        else:
            batch_models = db.query(BatchModel).all()
        batches = [
            Batch(id=b.id, section_id=b.section_id, name=b.name, student_count=b.student_count)
            for b in batch_models
        ]

        # 4. Laboratories
        lab_models = db.query(LaboratoryModel).all()
        laboratories = [
            Laboratory(id=l.id, name=l.name, lab_type=l.lab_type, capacity=l.capacity)
            for l in lab_models
        ]

        # 5. Subjects
        sub_models = db.query(SubjectModel).all()
        subjects = [
            Subject(
                id=sub.id,
                code=sub.code,
                name=sub.name,
                subject_type=SubjectType(sub.subject_type),
                required_lab_type=sub.required_lab_type,
            )
            for sub in sub_models
        ]

        # 6. Faculty
        fac_models = db.query(FacultyModel).all()
        faculty = [
            Faculty(
                id=f.id,
                name=f.name,
                department_id=f.department_id,
                max_daily_periods=f.max_daily_periods,
                max_weekly_periods=f.max_weekly_periods,
                min_daily_free_periods=f.min_daily_free_periods,
            )
            for f in fac_models
        ]

        # 7. Faculty Eligibility
        elig_models = db.query(FacultyEligibilityModel).all()
        eligibility_dict: Dict[str, FacultyEligibility] = {}
        for f in faculty:
            eligibility_dict[f.id] = FacultyEligibility(faculty_id=f.id, eligible_subject_ids=set())
        for e in elig_models:
            if e.faculty_id in eligibility_dict:
                eligibility_dict[e.faculty_id].eligible_subject_ids.add(e.subject_id)

        # 8. Faculty Availability
        avail_models = db.query(FacultyAvailabilityModel).filter(FacultyAvailabilityModel.is_available == False).all()
        availability_dict: Dict[str, FacultyAvailability] = {}
        for f in faculty:
            availability_dict[f.id] = FacultyAvailability(faculty_id=f.id, unavailable_slots=set())
        for a in avail_models:
            if a.faculty_id in availability_dict:
                availability_dict[a.faculty_id].unavailable_slots.add((a.day, a.period))

        # 9. Course Assignments (filtered to scoped sections when term/year/section is specified)
        if section_ids is not None or scoped_year_ids is not None:
            if not scoped_section_ids:
                asg_models = []
            else:
                asg_models = db.query(CourseAssignmentModel).filter(
                    CourseAssignmentModel.section_id.in_(scoped_section_ids)
                ).all()
        else:
            asg_models = db.query(CourseAssignmentModel).all()
        assignments = [
            CourseAssignment(
                id=a.id,
                subject_id=a.subject_id,
                section_id=a.section_id,
                batch_id=a.batch_id,
                faculty_id=a.faculty_id,
                weekly_periods=a.weekly_periods,
                block_size=a.block_size,
                co_faculty_ids=tuple(json.loads(a.co_faculty_ids_json or "[]")),
                requires_faculty=bool(a.requires_faculty),
            )
            for a in asg_models
        ]

        # 10. Time Configuration & Weights from DB if config_id exists
        time_config = TimeGridConfig(days=[0, 1, 2, 3, 4], periods_per_day=7, break_periods={3})
        weights = SoftConstraintWeights()

        if config_id:
            cfg = db.query(ConstraintConfigurationModel).filter(ConstraintConfigurationModel.id == config_id).first()
            if cfg:
                t_data = json.loads(cfg.time_grid_json)
                time_config = TimeGridConfig(
                    days=t_data.get("days", [0, 1, 2, 3, 4]),
                    periods_per_day=t_data.get("periods_per_day", 7),
                    break_periods=set(t_data.get("break_periods", [3])),
                )
                w_data = json.loads(cfg.weights_json)
                weights = SoftConstraintWeights(**w_data)

        # Confirmed teaching remains separate from configured unavailability.
        ext_fac_blocks = {}
        ext_lab_blocks = {}
        replaceable = set()
        if include_external_commitments and academic_term:
            if replace_existing_scope:
                replaceable = DatabaseAdapter.replacement_timetable_ids(
                    db, academic_term, academic_year_id,
                    section_ids[0] if section_ids is not None and len(section_ids) == 1 else None,
                    scoped_section_ids, exclude_timetable_id,
                )
            ext_fac_blocks, ext_lab_blocks = DatabaseAdapter.load_external_commitments(
                db, academic_term, exclude_timetable_id=exclude_timetable_id,
                exclude_timetable_ids=replaceable, time_config=time_config,
            )

        return {
            "time_config": time_config,
            "departments": departments,
            "classrooms": classrooms,
            "sections": sections,
            "batches": batches,
            "laboratories": laboratories,
            "subjects": subjects,
            "faculty": faculty,
            "faculty_eligibility": eligibility_dict,
            "faculty_availability": availability_dict,
            "assignments": assignments,
            "weights": weights,
            "external_lab_blocks": ext_lab_blocks,
            "external_faculty_blocks": ext_fac_blocks,
            "replaceable_timetable_ids": replaceable,
        }

    @staticmethod
    def save_timetable(
        db: Session,
        run_id: str,
        academic_term: str,
        schedule: List[ScheduledSlot],
        academic_year_id: Optional[str] = None,
        section_id: Optional[str] = None,
        publish: bool = True,
        commit: bool = True,
    ) -> TimetableModel:
        """
        Persists the generated schedule matrix into Timetable and TimetableEntry rows.
        When publish=True, atomically supersedes prior published timetables for the exact
        (academic_term, academic_year_id, section_id) scope without disturbing other branches/sections.
        """
        if publish:
            prior_query = db.query(TimetableModel).filter(
                TimetableModel.is_published == True,
                TimetableModel.academic_term == academic_term,
            )
            if section_id is not None:
                prior_query = prior_query.filter(TimetableModel.section_id == section_id)
            else:
                prior_query = prior_query.filter(TimetableModel.section_id.is_(None))
                if academic_year_id is not None:
                    prior_query = prior_query.filter(TimetableModel.academic_year_id == academic_year_id)
                else:
                    prior_query = prior_query.filter(TimetableModel.academic_year_id.is_(None))
            for old_tt in prior_query.all():
                old_tt.is_published = False

        timetable_id = f"TT_{run_id}"
        tt = TimetableModel(
            id=timetable_id,
            run_id=run_id,
            academic_term=academic_term,
            academic_year_id=academic_year_id,
            section_id=section_id,
            is_published=publish,
        )
        db.add(tt)

        entries = []
        for idx, slot in enumerate(schedule):
            snapshot = json.dumps({
                "session_id": slot.session_id,
                "assignment_id": slot.assignment_id,
                "subject_id": slot.subject_id,
                "section_id": slot.section_id,
                "batch_id": slot.batch_id,
                "duration": slot.duration,
                "faculty_ids": list(slot.faculty_ids),
            })
            entry = TimetableEntryModel(
                id=f"{timetable_id}_E{idx+1}",
                timetable_id=timetable_id,
                assignment_id=slot.assignment_id,
                faculty_id=slot.faculty_id,
                session_id=slot.session_id,
                faculty_ids_json=json.dumps(list(slot.faculty_ids)),
                snapshot_json=snapshot,
                session_index=idx + 1,
                day=slot.day,
                start_period=slot.start_period,
                duration=slot.duration,
                classroom_id=slot.classroom_id,
                laboratory_id=slot.lab_id,
            )
            entries.append(entry)

        db.add_all(entries)
        if commit:
            db.commit()
            db.refresh(tt)
        return tt

