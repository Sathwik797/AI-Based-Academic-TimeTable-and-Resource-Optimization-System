"""
Service handling Academic Entity CRUD operations with validation and dependency protection.
"""
import json
from collections import defaultdict
from typing import Any, Dict, List, Optional, Type, TypeVar
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from backend.transaction import serialized_write_transaction
from optimizer.models import Faculty, TimeGridConfig
from optimizer.workload import occupied_load, workload_limits
from backend.models import (
    AcademicYearModel,
    ClassroomModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyAvailabilityModel,
    FacultyEligibilityModel,
    FacultyModel,
    LaboratoryModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)

T = TypeVar("T")


class AcademicService:
    @staticmethod
    def _get_or_404(db: Session, model_cls: Type[T], obj_id: str, label: str) -> T:
        obj = db.query(model_cls).filter(model_cls.id == obj_id).first()
        if not obj:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{label} '{obj_id}' not found.",
            )
        return obj

    @staticmethod
    def _apply_updates(obj: Any, updates: Dict[str, Any]) -> Any:
        for key, value in updates.items():
            setattr(obj, key, value)
        return obj

    # --- Departments ---
    @staticmethod
    def get_departments(db: Session) -> List[DepartmentModel]:
        return db.query(DepartmentModel).all()

    @staticmethod
    def create_department(db: Session, dept: dict) -> DepartmentModel:
        if db.query(DepartmentModel).filter((DepartmentModel.id == dept["id"]) | (DepartmentModel.code == dept["code"])).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department ID or code already exists.")
        model = DepartmentModel(**dept)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_department(db: Session, dept_id: str, updates: dict) -> DepartmentModel:
        model = AcademicService._get_or_404(db, DepartmentModel, dept_id, "Department")
        if "code" in updates and updates["code"] != model.code:
            if db.query(DepartmentModel).filter(DepartmentModel.code == updates["code"]).first():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department code already exists.")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_department(db: Session, dept_id: str) -> None:
        model = AcademicService._get_or_404(db, DepartmentModel, dept_id, "Department")
        if (
            db.query(AcademicYearModel).filter(AcademicYearModel.department_id == dept_id).first()
            or db.query(SectionModel).filter(SectionModel.department_id == dept_id).first()
            or db.query(FacultyModel).filter(FacultyModel.department_id == dept_id).first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete department with linked academic years, sections, or faculty.",
            )
        db.delete(model)
        db.commit()

    # --- Academic Years ---
    @staticmethod
    def get_academic_years(db: Session) -> List[AcademicYearModel]:
        return db.query(AcademicYearModel).all()

    @staticmethod
    def create_academic_year(db: Session, ay: dict) -> AcademicYearModel:
        AcademicService._get_or_404(db, DepartmentModel, ay["department_id"], "Department")
        model = AcademicYearModel(**ay)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_academic_year(db: Session, ay_id: str, updates: dict) -> AcademicYearModel:
        model = AcademicService._get_or_404(db, AcademicYearModel, ay_id, "Academic year")
        if "department_id" in updates:
            AcademicService._get_or_404(db, DepartmentModel, updates["department_id"], "Department")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_academic_year(db: Session, ay_id: str) -> None:
        model = AcademicService._get_or_404(db, AcademicYearModel, ay_id, "Academic year")
        if (
            db.query(SectionModel).filter(SectionModel.academic_year_id == ay_id).first()
            or db.query(TimetableModel).filter(TimetableModel.academic_year_id == ay_id).first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete academic year with linked sections or timetables.",
            )
        db.delete(model)
        db.commit()

    # --- Classrooms ---
    @staticmethod
    def get_classrooms(db: Session) -> List[ClassroomModel]:
        return db.query(ClassroomModel).all()

    @staticmethod
    def create_classroom(db: Session, cr: dict) -> ClassroomModel:
        if cr["capacity"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Classroom capacity must be positive.")
        if db.query(ClassroomModel).filter((ClassroomModel.id == cr["id"]) | (ClassroomModel.name == cr["name"])).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Classroom ID or name already exists.")
        model = ClassroomModel(**cr)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_classroom(db: Session, cr_id: str, updates: dict) -> ClassroomModel:
        model = AcademicService._get_or_404(db, ClassroomModel, cr_id, "Classroom")
        if "capacity" in updates and updates["capacity"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Classroom capacity must be positive.")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_classroom(db: Session, cr_id: str) -> None:
        model = AcademicService._get_or_404(db, ClassroomModel, cr_id, "Classroom")
        if (
            db.query(SectionModel).filter(SectionModel.fixed_classroom_id == cr_id).first()
            or db.query(TimetableEntryModel).filter(TimetableEntryModel.classroom_id == cr_id).first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete classroom assigned to a section or timetable entry.",
            )
        db.delete(model)
        db.commit()

    # --- Sections ---
    @staticmethod
    def get_sections(db: Session) -> List[SectionModel]:
        return db.query(SectionModel).all()

    @staticmethod
    def create_section(db: Session, sec: dict) -> SectionModel:
        AcademicService._get_or_404(db, DepartmentModel, sec["department_id"], "Department")
        AcademicService._get_or_404(db, AcademicYearModel, sec["academic_year_id"], "Academic year")
        AcademicService._get_or_404(db, ClassroomModel, sec["fixed_classroom_id"], "Classroom")
        if sec["student_count"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student count must be positive.")
        if db.query(SectionModel).filter(SectionModel.fixed_classroom_id == sec["fixed_classroom_id"]).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Classroom is already assigned to another section.")
        model = SectionModel(**sec)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_section(db: Session, sec_id: str, updates: dict) -> SectionModel:
        model = AcademicService._get_or_404(db, SectionModel, sec_id, "Section")
        if "student_count" in updates and updates["student_count"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Student count must be positive.")
        if "fixed_classroom_id" in updates and updates["fixed_classroom_id"] != model.fixed_classroom_id:
            AcademicService._get_or_404(db, ClassroomModel, updates["fixed_classroom_id"], "Classroom")
            if db.query(SectionModel).filter(SectionModel.fixed_classroom_id == updates["fixed_classroom_id"]).first():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Classroom is already assigned to another section.")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_section(db: Session, sec_id: str) -> None:
        model = AcademicService._get_or_404(db, SectionModel, sec_id, "Section")
        if db.query(CourseAssignmentModel).filter(CourseAssignmentModel.section_id == sec_id).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete section with existing course assignments.",
            )
        db.delete(model)
        db.commit()

    # --- Laboratories ---
    @staticmethod
    def get_laboratories(db: Session) -> List[LaboratoryModel]:
        return db.query(LaboratoryModel).all()

    @staticmethod
    def create_laboratory(db: Session, lab: dict) -> LaboratoryModel:
        if lab["capacity"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Laboratory capacity must be positive.")
        model = LaboratoryModel(**lab)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_laboratory(db: Session, lab_id: str, updates: dict) -> LaboratoryModel:
        model = AcademicService._get_or_404(db, LaboratoryModel, lab_id, "Laboratory")
        if "capacity" in updates and updates["capacity"] <= 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Laboratory capacity must be positive.")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_laboratory(db: Session, lab_id: str) -> None:
        model = AcademicService._get_or_404(db, LaboratoryModel, lab_id, "Laboratory")
        if db.query(TimetableEntryModel).filter(TimetableEntryModel.laboratory_id == lab_id).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete laboratory referenced by existing timetable entries.",
            )
        db.delete(model)
        db.commit()

    # --- Subjects ---
    @staticmethod
    def get_subjects(db: Session) -> List[SubjectModel]:
        return db.query(SubjectModel).all()

    @staticmethod
    def create_subject(db: Session, sub: dict) -> SubjectModel:
        if db.query(SubjectModel).filter((SubjectModel.id == sub["id"]) | (SubjectModel.code == sub["code"])).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subject ID or code already exists.")
        model = SubjectModel(**sub)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_subject(db: Session, sub_id: str, updates: dict) -> SubjectModel:
        model = AcademicService._get_or_404(db, SubjectModel, sub_id, "Subject")
        if "code" in updates and updates["code"] != model.code:
            if db.query(SubjectModel).filter(SubjectModel.code == updates["code"]).first():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Subject code already exists.")
        AcademicService._apply_updates(model, updates)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_subject(db: Session, sub_id: str) -> None:
        model = AcademicService._get_or_404(db, SubjectModel, sub_id, "Subject")
        if (
            db.query(CourseAssignmentModel).filter(CourseAssignmentModel.subject_id == sub_id).first()
            or db.query(FacultyEligibilityModel).filter(FacultyEligibilityModel.subject_id == sub_id).first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete subject linked to course assignments or faculty eligibilities.",
            )
        db.delete(model)
        db.commit()

    # --- Faculty ---
    @staticmethod
    def get_faculty(db: Session) -> List[FacultyModel]:
        return db.query(FacultyModel).all()

    @staticmethod
    def _validate_workload_fields(max_daily: Optional[int], max_weekly: Optional[int], min_free: Optional[int]) -> None:
        if max_daily is not None and max_daily < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="max_daily_periods must be >= 0.")
        if max_weekly is not None and not 24 <= max_weekly <= 30:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="max_weekly_periods must be between 24 and 30 (null uses 30).")
        if min_free is not None and min_free < 1:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="min_daily_free_periods must be >= 1.")
        if max_daily is not None and max_weekly is not None and max_weekly < max_daily:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="max_weekly_periods cannot be less than max_daily_periods.",
            )

    @staticmethod
    def create_faculty(db: Session, fac: dict) -> FacultyModel:
        AcademicService._get_or_404(db, DepartmentModel, fac["department_id"], "Department")
        AcademicService._validate_workload_fields(
            fac.get("max_daily_periods"), fac.get("max_weekly_periods"), fac.get("min_daily_free_periods")
        )
        if db.query(FacultyModel).filter((FacultyModel.id == fac["id"]) | (FacultyModel.email == fac["email"])).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Faculty ID or email already exists.")
        model = FacultyModel(**fac)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_faculty(db: Session, fac_id: str, updates: dict) -> FacultyModel:
        with serialized_write_transaction(db):
            return AcademicService._update_faculty(db, fac_id, updates)

    @staticmethod
    def _update_faculty(db: Session, fac_id: str, updates: dict) -> FacultyModel:
        model = AcademicService._get_or_404(db, FacultyModel, fac_id, "Faculty")
        if "department_id" in updates:
            AcademicService._get_or_404(db, DepartmentModel, updates["department_id"], "Department")
        if "email" in updates and updates["email"] != model.email:
            if db.query(FacultyModel).filter(FacultyModel.email == updates["email"]).first():
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Faculty email already exists.")

        new_daily = updates.get("max_daily_periods", model.max_daily_periods)
        new_weekly = updates.get("max_weekly_periods", model.max_weekly_periods)
        new_free = updates.get("min_daily_free_periods", model.min_daily_free_periods)
        if new_free is None:
            raise HTTPException(400, "min_daily_free_periods must be >= 1.")
        AcademicService._validate_workload_fields(new_daily, new_weekly, new_free)

        # Validate all confirmed teaching in each term together, never per timetable.
        from backend.adapter import DatabaseAdapter
        published = db.query(TimetableModel).filter(TimetableModel.is_published == True).all()
        by_term = {}
        for tt in published:
            by_term.setdefault(tt.academic_term, tt)
        proposed = Faculty(fac_id, model.name, model.department_id, new_daily, new_weekly, new_free)
        for term, tt in by_term.items():
            grid_data = json.loads(tt.optimization_run.config.time_grid_json)
            grid = TimeGridConfig(grid_data["days"], grid_data["periods_per_day"], set(grid_data["break_periods"]))
            external, _ = DatabaseAdapter.load_external_commitments(db, term, time_config=grid)
            weekly, daily = occupied_load(external.get(fac_id, set()))
            week_cap, day_caps = workload_limits(proposed, grid)
            if weekly > week_cap or any(daily.get(d, 0) > cap for d, cap in day_caps.items()):
                raise HTTPException(409, f"Confirmed cumulative workload for faculty {fac_id} in term {term} violates the proposed limits.")

        AcademicService._apply_updates(model, updates)
        db.flush()
        return model

    @staticmethod
    def delete_faculty(db: Session, fac_id: str) -> None:
        model = AcademicService._get_or_404(db, FacultyModel, fac_id, "Faculty")
        if (
            db.query(CourseAssignmentModel).filter(CourseAssignmentModel.faculty_id == fac_id).first()
            or db.query(TimetableEntryModel).filter(TimetableEntryModel.faculty_id == fac_id).first()
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete faculty referenced by course assignments or timetable entries.",
            )
        db.delete(model)
        db.commit()

    # --- Faculty Eligibility ---
    @staticmethod
    def get_faculty_eligibility(db: Session) -> List[FacultyEligibilityModel]:
        return db.query(FacultyEligibilityModel).all()

    @staticmethod
    def create_faculty_eligibility(db: Session, elig: dict) -> FacultyEligibilityModel:
        AcademicService._get_or_404(db, FacultyModel, elig["faculty_id"], "Faculty")
        AcademicService._get_or_404(db, SubjectModel, elig["subject_id"], "Subject")
        existing = (
            db.query(FacultyEligibilityModel)
            .filter(
                FacultyEligibilityModel.faculty_id == elig["faculty_id"],
                FacultyEligibilityModel.subject_id == elig["subject_id"],
            )
            .first()
        )
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Faculty already has eligibility for this subject.")
        model = FacultyEligibilityModel(**elig)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_faculty_eligibility(db: Session, eligibility_id: str) -> None:
        model = AcademicService._get_or_404(db, FacultyEligibilityModel, eligibility_id, "Faculty eligibility")

        # Check pinned course assignments
        pinned = (
            db.query(CourseAssignmentModel)
            .filter(
                CourseAssignmentModel.faculty_id == model.faculty_id,
                CourseAssignmentModel.subject_id == model.subject_id,
            )
            .first()
        )
        if pinned:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot revoke permission: pinned in course assignment '{pinned.id}'.",
            )

        # Check active published timetable entries
        published_entry = (
            db.query(TimetableEntryModel)
            .join(TimetableModel, TimetableEntryModel.timetable_id == TimetableModel.id)
            .join(CourseAssignmentModel, TimetableEntryModel.assignment_id == CourseAssignmentModel.id)
            .filter(
                TimetableModel.is_published == True,
                CourseAssignmentModel.subject_id == model.subject_id,
                (TimetableEntryModel.faculty_id == model.faculty_id)
                | ((TimetableEntryModel.faculty_id.is_(None)) & (CourseAssignmentModel.faculty_id == model.faculty_id)),
            )
            .first()
        )
        if published_entry:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot revoke permission: faculty is actively scheduled for this subject in published timetable '{published_entry.timetable_id}'.",
            )

        db.delete(model)
        db.commit()

    # --- Faculty Availability ---
    @staticmethod
    def get_faculty_availability(db: Session) -> List[FacultyAvailabilityModel]:
        return db.query(FacultyAvailabilityModel).all()

    @staticmethod
    def create_faculty_availability(db: Session, avail: dict) -> FacultyAvailabilityModel:
        AcademicService._get_or_404(db, FacultyModel, avail["faculty_id"], "Faculty")
        if avail["day"] < 0 or avail["period"] < 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Day and period must be non-negative.")
        existing = (
            db.query(FacultyAvailabilityModel)
            .filter(
                FacultyAvailabilityModel.faculty_id == avail["faculty_id"],
                FacultyAvailabilityModel.day == avail["day"],
                FacultyAvailabilityModel.period == avail["period"],
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Availability rule already exists for this faculty, day, and period.",
            )

        # Warn/block if marking unavailable on a slot occupied in a published timetable
        if not avail.get("is_available", False):
            published_entries = (
                db.query(TimetableEntryModel)
                .join(TimetableModel, TimetableEntryModel.timetable_id == TimetableModel.id)
                .join(CourseAssignmentModel, TimetableEntryModel.assignment_id == CourseAssignmentModel.id)
                .filter(
                    TimetableModel.is_published == True,
                    TimetableEntryModel.day == avail["day"],
                    (TimetableEntryModel.faculty_id == avail["faculty_id"])
                    | ((TimetableEntryModel.faculty_id.is_(None)) & (CourseAssignmentModel.faculty_id == avail["faculty_id"])),
                )
                .all()
            )
            for e in published_entries:
                if e.start_period <= avail["period"] < e.start_period + e.duration:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Cannot mark day {avail['day']} period {avail['period']} unavailable: faculty is scheduled in published timetable '{e.timetable_id}'.",
                    )

        model = FacultyAvailabilityModel(**avail)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_faculty_availability(db: Session, availability_id: str) -> None:
        model = AcademicService._get_or_404(db, FacultyAvailabilityModel, availability_id, "Faculty availability")
        db.delete(model)
        db.commit()

    # --- Course Assignments ---
    @staticmethod
    def get_course_assignments(db: Session) -> List[CourseAssignmentModel]:
        return db.query(CourseAssignmentModel).all()

    @staticmethod
    def _validate_assignment(db: Session, asg: dict, exclude_id: Optional[str] = None) -> None:
        AcademicService._get_or_404(db, SubjectModel, asg["subject_id"], "Subject")
        AcademicService._get_or_404(db, SectionModel, asg["section_id"], "Section")
        if asg.get("faculty_id"):
            AcademicService._get_or_404(db, FacultyModel, asg["faculty_id"], "Faculty")
        wk = asg["weekly_periods"]
        blk = asg["block_size"]
        if wk <= 0 or blk <= 0 or wk % blk != 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="weekly_periods and block_size must be positive, and weekly_periods must be divisible by block_size.",
            )
        batch_id = asg.get("batch_id")
        dup_query = db.query(CourseAssignmentModel).filter(
            CourseAssignmentModel.section_id == asg["section_id"],
            CourseAssignmentModel.subject_id == asg["subject_id"],
        )
        if batch_id is None:
            dup_query = dup_query.filter(CourseAssignmentModel.batch_id.is_(None))
        else:
            dup_query = dup_query.filter(CourseAssignmentModel.batch_id == batch_id)
        if exclude_id:
            dup_query = dup_query.filter(CourseAssignmentModel.id != exclude_id)
        if dup_query.first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate course assignment for this section, batch, and subject.",
            )

    @staticmethod
    def create_course_assignment(db: Session, asg: dict) -> CourseAssignmentModel:
        data = dict(asg)
        co_facs = data.pop("co_faculty_ids", None)
        if co_facs is not None:
            for fid in co_facs:
                AcademicService._get_or_404(db, FacultyModel, fid, "Co-teaching faculty")
            data["co_faculty_ids_json"] = json.dumps(list(co_facs))
        AcademicService._validate_assignment(db, data)
        model = CourseAssignmentModel(**data)
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def update_course_assignment(db: Session, asg_id: str, updates: dict) -> CourseAssignmentModel:
        model = AcademicService._get_or_404(db, CourseAssignmentModel, asg_id, "Course assignment")
        # Published timetable protection (P0.3 / P0.4)
        pub_entry = (
            db.query(TimetableEntryModel)
            .join(TimetableModel, TimetableEntryModel.timetable_id == TimetableModel.id)
            .filter(TimetableModel.is_published == True, TimetableEntryModel.assignment_id == asg_id)
            .first()
        )
        if pub_entry:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot modify course assignment '{asg_id}': referenced by active published timetable '{pub_entry.timetable_id}'.",
            )

        data = dict(updates)
        if "co_faculty_ids" in data:
            co_facs = data.pop("co_faculty_ids") or []
            for fid in co_facs:
                AcademicService._get_or_404(db, FacultyModel, fid, "Co-teaching faculty")
            data["co_faculty_ids_json"] = json.dumps(list(co_facs))

        merged = {
            "subject_id": data.get("subject_id", model.subject_id),
            "section_id": data.get("section_id", model.section_id),
            "batch_id": data.get("batch_id", model.batch_id),
            "faculty_id": data.get("faculty_id", model.faculty_id),
            "weekly_periods": data.get("weekly_periods", model.weekly_periods),
            "block_size": data.get("block_size", model.block_size),
        }
        AcademicService._validate_assignment(db, merged, exclude_id=asg_id)

        # Field-level override tracking (never mark faculty_id changes as period/block overrides)
        if model.curriculum_subject_id:
            ovr = set(json.loads(model.overridden_fields_json or "[]"))
            for field in ("weekly_periods", "block_size", "requires_faculty"):
                if field in data and data[field] != getattr(model, field):
                    ovr.add(field)
            data["overridden_fields_json"] = json.dumps(sorted(ovr))

        AcademicService._apply_updates(model, data)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def delete_course_assignment(db: Session, asg_id: str) -> None:
        model = AcademicService._get_or_404(db, CourseAssignmentModel, asg_id, "Course assignment")
        entry = db.query(TimetableEntryModel).filter(TimetableEntryModel.assignment_id == asg_id).first()
        if entry:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot delete course assignment '{asg_id}': referenced by timetable '{entry.timetable_id}'.",
            )
        db.delete(model)
        db.commit()
