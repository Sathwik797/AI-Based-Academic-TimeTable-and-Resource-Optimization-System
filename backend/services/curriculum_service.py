"""
Service for Branch/Regulation/Year/Semester Curriculum Management (CP-1 & CP-2).
Implements dry-run preview, stale-preview 409 protection, P0.4 serialized transactions,
field-level overrides, lower-bound parallel-batch capacity checks, and safe archiving.
"""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional, Set, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.models import (
    AcademicYearModel,
    BatchModel,
    ConstraintConfigurationModel,
    CourseAssignmentModel,
    CurriculumModel,
    CurriculumSubjectModel,
    DepartmentModel,
    FacultyEligibilityModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)
from backend.schemas import (
    CurriculumApplyRequest,
    CurriculumApplyResponse,
    CurriculumApplySectionReport,
    SectionPeriodSummaryResponse,
)
from backend.transaction import serialized_write_transaction


class CurriculumService:
    @staticmethod
    def _max_contiguous_non_break_segment(periods_per_day: int, break_periods: Set[int]) -> int:
        best = 0
        cur = 0
        for p in range(periods_per_day):
            if p in break_periods:
                cur = 0
            else:
                cur += 1
                if cur > best:
                    best = cur
        return best

    @staticmethod
    def _validate_period_and_block(
        db: Session, weekly_periods: int, block_size: int, config_id: Optional[str] = None
    ) -> None:
        if weekly_periods <= 0 or block_size <= 0 or weekly_periods % block_size != 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="weekly_periods and block_size must be positive, and weekly_periods must be divisible by block_size.",
            )
        periods_per_day = 7
        break_periods: Set[int] = {3}
        cfg = (
            db.query(ConstraintConfigurationModel).filter(ConstraintConfigurationModel.id == config_id).first()
            if config_id
            else db.query(ConstraintConfigurationModel).first()
        )
        if cfg:
            try:
                tg = json.loads(cfg.time_grid_json)
                periods_per_day = int(tg.get("periods_per_day", 7))
                break_periods = set(tg.get("break_periods", [3]))
            except Exception:
                pass
        max_seg = CurriculumService._max_contiguous_non_break_segment(periods_per_day, break_periods)
        if block_size > max_seg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"block_size={block_size} exceeds maximum contiguous non-break segment ({max_seg}) of the configured time grid.",
            )

    @staticmethod
    def _is_assignment_published_locked(db: Session, assignment_id: str) -> Optional[str]:
        row = (
            db.query(TimetableEntryModel)
            .join(TimetableModel, TimetableEntryModel.timetable_id == TimetableModel.id)
            .filter(
                TimetableModel.is_published == True,
                TimetableEntryModel.assignment_id == assignment_id,
            )
            .first()
        )
        return row.timetable_id if row else None

    @staticmethod
    def _compute_assignment_state_hash(db: Session, section_ids: List[str]) -> str:
        sorted_secs = sorted(set(section_ids))
        asgs = (
            db.query(CourseAssignmentModel)
            .filter(CourseAssignmentModel.section_id.in_(sorted_secs))
            .order_by(CourseAssignmentModel.id)
            .all()
        )
        pub_tts = (
            db.query(TimetableModel.id)
            .filter(TimetableModel.is_published == True)
            .order_by(TimetableModel.id)
            .all()
        )
        payload = {
            "sections": sorted_secs,
            "published_timetables": [r[0] for r in pub_tts],
            "assignments": [
                {
                    "id": a.id,
                    "sec": a.section_id,
                    "sub": a.subject_id,
                    "batch": a.batch_id,
                    "wk": a.weekly_periods,
                    "blk": a.block_size,
                    "req_fac": bool(a.requires_faculty),
                    "ovr": a.overridden_fields_json,
                }
                for a in asgs
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]

    # --- Curriculum CRUD ---
    @staticmethod
    def list_curricula(
        db: Session,
        department_id: Optional[str] = None,
        regulation: Optional[str] = None,
        year_number: Optional[int] = None,
        semester: Optional[int] = None,
        include_archived: bool = False,
    ) -> List[CurriculumModel]:
        q = db.query(CurriculumModel)
        if not include_archived:
            q = q.filter(CurriculumModel.is_active == True)
        if department_id:
            q = q.filter(CurriculumModel.department_id == department_id)
        if regulation:
            q = q.filter(CurriculumModel.regulation == regulation)
        if year_number is not None:
            q = q.filter(CurriculumModel.year_number == year_number)
        if semester is not None:
            q = q.filter(CurriculumModel.semester == semester)
        return q.order_by(CurriculumModel.department_id, CurriculumModel.regulation, CurriculumModel.year_number, CurriculumModel.semester).all()

    @staticmethod
    def create_curriculum(db: Session, data: dict) -> CurriculumModel:
        if not db.query(DepartmentModel).filter(DepartmentModel.id == data["department_id"]).first():
            raise HTTPException(status_code=404, detail=f"Department '{data['department_id']}' not found.")
        dup = (
            db.query(CurriculumModel)
            .filter(
                CurriculumModel.department_id == data["department_id"],
                CurriculumModel.regulation == data["regulation"],
                CurriculumModel.year_number == data["year_number"],
                CurriculumModel.semester == data["semester"],
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Curriculum already exists for ({data['department_id']}, {data['regulation']}, Y{data['year_number']}, S{data['semester']}).",
            )
        model = CurriculumModel(**data)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_curriculum(db: Session, curriculum_id: str, updates: dict) -> CurriculumModel:
        model = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not model:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        for k, v in updates.items():
            setattr(model, k, v)
        if updates.get("is_active") is False and model.archived_at is None:
            model.archived_at = datetime.utcnow()
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def archive_or_delete_curriculum(db: Session, curriculum_id: str) -> Dict[str, str]:
        model = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not model:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        cs_ids = [cs.id for cs in model.subjects]
        has_applied = (
            bool(cs_ids)
            and db.query(CourseAssignmentModel)
            .filter(CourseAssignmentModel.curriculum_subject_id.in_(cs_ids))
            .first()
            is not None
        )
        if has_applied:
            model.is_active = False
            model.archived_at = datetime.utcnow()
            db.commit()
            return {"action": "archived", "id": curriculum_id}
        db.delete(model)
        db.commit()
        return {"action": "deleted", "id": curriculum_id}

    @staticmethod
    def add_curriculum_subject(db: Session, curriculum_id: str, data: dict) -> CurriculumSubjectModel:
        cur = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not cur:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        if not db.query(SubjectModel).filter(SubjectModel.id == data["subject_id"]).first():
            raise HTTPException(status_code=404, detail=f"Subject '{data['subject_id']}' not found.")
        CurriculumService._validate_period_and_block(db, data["default_weekly_periods"], data.get("default_block_size", 1))
        dup = (
            db.query(CurriculumSubjectModel)
            .filter(
                CurriculumSubjectModel.curriculum_id == curriculum_id,
                CurriculumSubjectModel.subject_id == data["subject_id"],
            )
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail="Subject already exists in this curriculum.")
        model = CurriculumSubjectModel(curriculum_id=curriculum_id, **data)
        cur.revision += 1
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_curriculum_subject(db: Session, curriculum_id: str, item_id: str, updates: dict) -> CurriculumSubjectModel:
        cur = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not cur:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        item = (
            db.query(CurriculumSubjectModel)
            .filter(CurriculumSubjectModel.id == item_id, CurriculumSubjectModel.curriculum_id == curriculum_id)
            .first()
        )
        if not item:
            raise HTTPException(status_code=404, detail=f"Curriculum subject '{item_id}' not found.")
        new_wk = updates.get("default_weekly_periods", item.default_weekly_periods)
        new_blk = updates.get("default_block_size", item.default_block_size)
        CurriculumService._validate_period_and_block(db, new_wk, new_blk)
        for k, v in updates.items():
            setattr(item, k, v)
        cur.revision += 1
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def remove_curriculum_subject(db: Session, curriculum_id: str, item_id: str) -> None:
        cur = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not cur:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        item = (
            db.query(CurriculumSubjectModel)
            .filter(CurriculumSubjectModel.id == item_id, CurriculumSubjectModel.curriculum_id == curriculum_id)
            .first()
        )
        if not item:
            raise HTTPException(status_code=404, detail=f"Curriculum subject '{item_id}' not found.")
        # Unlink existing CourseAssignments rather than silently deleting them
        linked = db.query(CourseAssignmentModel).filter(CourseAssignmentModel.curriculum_subject_id == item_id).all()
        for a in linked:
            a.curriculum_subject_id = None
        cur.revision += 1
        db.delete(item)
        db.commit()

    # --- Safe Bulk Preview & Apply ---
    @staticmethod
    def apply_curriculum(db: Session, curriculum_id: str, req: CurriculumApplyRequest) -> CurriculumApplyResponse:
        cur = db.query(CurriculumModel).filter(CurriculumModel.id == curriculum_id).first()
        if not cur:
            raise HTTPException(status_code=404, detail=f"Curriculum '{curriculum_id}' not found.")
        if not cur.is_active:
            raise HTTPException(status_code=409, detail=f"Curriculum '{curriculum_id}' is archived and cannot be applied.")
        if not req.section_ids:
            raise HTTPException(status_code=400, detail="At least one section_id must be provided.")

        def _execute() -> CurriculumApplyResponse:
            sections = db.query(SectionModel).filter(SectionModel.id.in_(req.section_ids)).all()
            sec_map = {s.id: s for s in sections}
            for sid in req.section_ids:
                sec = sec_map.get(sid)
                if not sec:
                    raise HTTPException(status_code=404, detail=f"Section '{sid}' not found.")
                ay = db.query(AcademicYearModel).filter(AcademicYearModel.id == sec.academic_year_id).first()
                if (
                    sec.department_id != cur.department_id
                    or not ay
                    or ay.year_number != cur.year_number
                    or ay.semester != cur.semester
                    or (ay.regulation is not None and ay.regulation != cur.regulation)
                ):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=(
                            f"Section '{sec.name}' ({sec.department_id}, Y{ay.year_number if ay else '?'}/S{ay.semester if ay else '?'}"
                            f"{', ' + ay.regulation if ay and ay.regulation else ''}) is incompatible with curriculum "
                            f"({cur.department_id}, {cur.regulation}, Y{cur.year_number}/S{cur.semester})."
                        ),
                    )

            current_hash = CurriculumService._compute_assignment_state_hash(db, req.section_ids)
            if not req.dry_run:
                if req.expected_curriculum_revision is not None and req.expected_curriculum_revision != cur.revision:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Stale preview: curriculum revision changed ({req.expected_curriculum_revision} != {cur.revision}).",
                    )
                if req.assignment_state_hash is not None and req.assignment_state_hash != current_hash:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Stale preview: target section assignments or published timetables changed since preview.",
                    )

            created_count = 0
            updated_count = 0
            sec_reports: List[CurriculumApplySectionReport] = []

            for sid in req.section_ids:
                sec = sec_map[sid]
                batches = db.query(BatchModel).filter(BatchModel.section_id == sid).all()
                existing_asgs = db.query(CourseAssignmentModel).filter(CourseAssignmentModel.section_id == sid).all()
                by_key: Dict[Tuple[Optional[str], str], List[CourseAssignmentModel]] = defaultdict(list)
                for a in existing_asgs:
                    by_key[(a.batch_id, a.subject_id)].append(a)

                rep = CurriculumApplySectionReport(section_id=sid, section_name=sec.name)

                for cs in cur.subjects:
                    if cs.applies_to_all_batches:
                        if not batches:
                            rep.missing_batches.append(cs.subject_id)
                            rep.warnings.append(
                                f"Skipped {cs.subject_id}: requires batch expansion but section '{sec.name}' has no batches configured."
                            )
                            continue
                        target_batches: List[Optional[str]] = [b.id for b in batches]
                    else:
                        target_batches = [None]

                    for b_id in target_batches:
                        matches = by_key.get((b_id, cs.subject_id), [])
                        label = f"{cs.subject_id}" + (f"[{b_id}]" if b_id else "")

                        if len(matches) > 1:
                            rep.warnings.append(
                                f"Legacy duplicate assignments detected for {label} in '{sec.name}' ({len(matches)} rows); preserved untouched."
                            )
                            continue

                        if not matches:
                            rep.to_create.append(label)
                            if not req.dry_run:
                                new_asg = CourseAssignmentModel(
                                    id=f"ASG_{sid}_{cs.subject_id}" + (f"_{b_id.split('_')[-1]}" if b_id else ""),
                                    subject_id=cs.subject_id,
                                    section_id=sid,
                                    batch_id=b_id,
                                    faculty_id=None,
                                    weekly_periods=cs.default_weekly_periods,
                                    block_size=cs.default_block_size,
                                    requires_faculty=cs.default_requires_faculty,
                                    curriculum_subject_id=cs.id,
                                    overridden_fields_json="[]",
                                    applied_curriculum_revision=cur.revision,
                                )
                                # Avoid rare ID collision if an assignment with same ID exists
                                if db.query(CourseAssignmentModel).filter(CourseAssignmentModel.id == new_asg.id).first():
                                    new_asg.id = f"{new_asg.id}_{cur.revision}"
                                db.add(new_asg)
                                created_count += 1
                        else:
                            asg = matches[0]
                            locked_tt = CurriculumService._is_assignment_published_locked(db, asg.id)
                            ovr = set(json.loads(asg.overridden_fields_json or "[]"))
                            needs_wk = "weekly_periods" not in ovr and asg.weekly_periods != cs.default_weekly_periods
                            needs_blk = "block_size" not in ovr and asg.block_size != cs.default_block_size
                            needs_rf = "requires_faculty" not in ovr and bool(asg.requires_faculty) != bool(cs.default_requires_faculty)

                            if ovr and (asg.weekly_periods != cs.default_weekly_periods or asg.block_size != cs.default_block_size):
                                rep.skipped_overridden.append(label)

                            if needs_wk or needs_blk or needs_rf:
                                if locked_tt:
                                    rep.skipped_published_locked.append(f"{label} (locked by {locked_tt})")
                                    continue
                                rep.to_update_default.append(label)
                                if not req.dry_run:
                                    if needs_wk:
                                        asg.weekly_periods = cs.default_weekly_periods
                                    if needs_blk:
                                        asg.block_size = cs.default_block_size
                                    if needs_rf:
                                        asg.requires_faculty = cs.default_requires_faculty
                                    asg.curriculum_subject_id = cs.id
                                    asg.applied_curriculum_revision = cur.revision
                                    updated_count += 1
                            elif not req.dry_run and asg.curriculum_subject_id is None:
                                asg.curriculum_subject_id = cs.id
                                asg.applied_curriculum_revision = cur.revision

                sec_reports.append(rep)

            new_hash = CurriculumService._compute_assignment_state_hash(db, req.section_ids) if not req.dry_run else current_hash
            return CurriculumApplyResponse(
                curriculum_id=curriculum_id,
                dry_run=req.dry_run,
                curriculum_revision=cur.revision,
                assignment_state_hash=new_hash,
                created_count=created_count,
                updated_count=updated_count,
                sections=sec_reports,
            )

        if req.dry_run:
            return _execute()
        with serialized_write_transaction(db):
            return _execute()

    @staticmethod
    def reset_assignment_to_curriculum(db: Session, assignment_id: str, fields: List[str]) -> CourseAssignmentModel:
        with serialized_write_transaction(db):
            asg = db.query(CourseAssignmentModel).filter(CourseAssignmentModel.id == assignment_id).first()
            if not asg:
                raise HTTPException(status_code=404, detail=f"Course assignment '{assignment_id}' not found.")
            if not asg.curriculum_subject_id:
                raise HTTPException(status_code=400, detail="Assignment is not linked to a curriculum subject.")
            cs = db.query(CurriculumSubjectModel).filter(CurriculumSubjectModel.id == asg.curriculum_subject_id).first()
            if not cs:
                raise HTTPException(status_code=404, detail="Linked curriculum subject no longer exists.")

            locked_tt = CurriculumService._is_assignment_published_locked(db, assignment_id)
            if locked_tt:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cannot reset assignment '{assignment_id}': referenced by published timetable '{locked_tt}'.",
                )

            ovr = set(json.loads(asg.overridden_fields_json or "[]"))
            if "weekly_periods" in fields:
                asg.weekly_periods = cs.default_weekly_periods
                ovr.discard("weekly_periods")
            if "block_size" in fields:
                asg.block_size = cs.default_block_size
                ovr.discard("block_size")
            if "requires_faculty" in fields:
                asg.requires_faculty = cs.default_requires_faculty
                ovr.discard("requires_faculty")
            asg.overridden_fields_json = json.dumps(sorted(ovr))
            db.flush()
            db.refresh(asg)
            return asg

    # --- Lower-Bound Parallel-Batch Capacity Summary ---
    @staticmethod
    def get_section_period_summary(
        db: Session, section_id: str, config_id: Optional[str] = None
    ) -> SectionPeriodSummaryResponse:
        sec = db.query(SectionModel).filter(SectionModel.id == section_id).first()
        if not sec:
            raise HTTPException(status_code=404, detail=f"Section '{section_id}' not found.")

        from backend.services.academic_settings_service import AcademicSettingsService

        term_name = sec.academic_year.academic_term if sec.academic_year else None
        eff_days, eff_ppd, eff_breaks = AcademicSettingsService.get_effective_time_grid(db, term_name)
        days = eff_days
        periods_per_day = eff_ppd
        break_periods: Set[int] = set(eff_breaks)
        if config_id:
            cfg = (
                db.query(ConstraintConfigurationModel)
                .filter(ConstraintConfigurationModel.id == config_id)
                .first()
            )
            if cfg:
                try:
                    tg = json.loads(cfg.time_grid_json)
                    days = tg.get("days", days)
                    periods_per_day = int(tg.get("periods_per_day", periods_per_day))
                    break_periods = set(tg.get("break_periods", eff_breaks))
                except Exception:
                    pass

        teachable_per_day = periods_per_day - len(break_periods)
        teachable_capacity = len(days) * teachable_per_day

        asgs = db.query(CourseAssignmentModel).filter(CourseAssignmentModel.section_id == section_id).all()
        whole_periods = sum(a.weekly_periods for a in asgs if a.batch_id is None)
        per_batch: Dict[str, int] = defaultdict(int)
        for a in asgs:
            if a.batch_id is not None:
                per_batch[a.batch_id] += a.weekly_periods

        max_batch = max(per_batch.values(), default=0)
        lower_bound = whole_periods + max_batch
        remaining = teachable_capacity - lower_bound
        is_exceeded = lower_bound > teachable_capacity

        warnings: List[str] = []
        if is_exceeded:
            warnings.append(
                f"Lower-bound student periods ({lower_bound}) exceed weekly teachable capacity ({teachable_capacity})."
            )
        elif per_batch and (whole_periods + sum(per_batch.values()) > teachable_capacity):
            # Check if any batch assignments share eligible/pinned faculty
            elig_by_sub: Dict[str, Set[str]] = defaultdict(set)
            for e in db.query(FacultyEligibilityModel).all():
                elig_by_sub[e.subject_id].add(e.faculty_id)
            batch_fac_sets = []
            for a in asgs:
                if a.batch_id is not None:
                    fset = {a.faculty_id} if a.faculty_id else elig_by_sub.get(a.subject_id, set())
                    batch_fac_sets.append(fset)
            shared_fac = False
            for i in range(len(batch_fac_sets)):
                for j in range(i + 1, len(batch_fac_sets)):
                    if batch_fac_sets[i] & batch_fac_sets[j]:
                        shared_fac = True
                        break
            if shared_fac:
                warnings.append(
                    "Batches share eligible/assigned faculty; if they cannot run in parallel (H2), total required periods may exceed weekly capacity."
                )

        blocks_3h = sum(a.weekly_periods // a.block_size for a in asgs if a.block_size >= 3)
        if blocks_3h > len(days) * 2:
            warnings.append(f"{blocks_3h} 3-period blocks exceed available half-day slots ({len(days) * 2}).")

        return SectionPeriodSummaryResponse(
            section_id=section_id,
            teachable_capacity=teachable_capacity,
            whole_section_periods=whole_periods,
            per_batch_periods=dict(per_batch),
            lower_bound_student_periods=lower_bound,
            remaining_lower_bound=remaining,
            is_lower_bound_exceeded=is_exceeded,
            feasibility_warnings=warnings,
        )
