"""
Phase P4: Safe, Idempotent SVCE Institutional Dataset Importer.
Imports SVCE I-II CSE (CSE-A through CSE-G) from INSTITUTION_REFERENCE_DATASET.json
without overwriting or deleting existing records.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.config import PROJECT_ROOT
from backend.database import create_database_engine, SessionLocal
from backend.models import (
    AcademicYearModel,
    BatchModel,
    ClassroomModel,
    CourseAssignmentModel,
    CurriculumModel,
    CurriculumSubjectModel,
    DepartmentModel,
    FacultyEligibilityModel,
    FacultyModel,
    SectionModel,
    SubjectModel,
)
from experiments.run_svce_validation import SECTION_CURRICULA

DEFAULT_DATASET_PATH = PROJECT_ROOT / "INSTITUTION_REFERENCE_DATASET.json"

SUBJECT_KEY_TO_ID = {
    "DEVC": "SUB_MA23ABS201",
    "DS": "SUB_CS23AES201",
    "CHE": "SUB_CH23ABS101",
    "BEEE": "SUB_EE23AES101",
    "CE": "SUB_EG23AHS101",
    "DS_LAB": "SUB_CS23AES202",
    "EEEWS": "SUB_EE23AES102",
    "CHE_LAB": "SUB_CH23ABS102",
    "CE_LAB": "SUB_EG23AHS102",
    "NSS": "SUB_CH23ABS106",
    "DA": "SUB_DA",
    "LIB": "SUB_LIB",
}

BLOCK_SIZES = {
    "DS_LAB": 3,
    "EEEWS": 3,
    "CHE_LAB": 2,
    "CE_LAB": 2,
    "NSS": 2,
}


def import_svce_dataset(
    db: Session,
    dataset_path: Path = DEFAULT_DATASET_PATH,
) -> Dict[str, Any]:
    """
    Idempotently imports the SVCE I-II CSE dataset into `db`.
    Preserves existing records and never deletes unrelated data.
    """
    raw = json.loads(dataset_path.read_text(encoding="utf-8"))
    counts = {
        "departments": 0,
        "academic_years": 0,
        "classrooms": 0,
        "sections": 0,
        "batches": 0,
        "subjects": 0,
        "faculty": 0,
        "eligibilities": 0,
        "curricula": 0,
        "curriculum_subjects": 0,
        "course_assignments": 0,
    }

    # 1. Department
    dept_data = raw["department"]
    if not db.query(DepartmentModel).filter_by(id=dept_data["id"]).first():
        db.add(DepartmentModel(id=dept_data["id"], code=dept_data["code"], name=dept_data["name"]))
        counts["departments"] += 1

    # 2. Academic Year
    ay_data = raw["academic_year"]
    if not db.query(AcademicYearModel).filter_by(id=ay_data["id"]).first():
        db.add(
            AcademicYearModel(
                id=ay_data["id"],
                department_id=ay_data["department_id"],
                year_number=ay_data["year_number"],
                semester=ay_data["semester"],
                academic_term=ay_data["academic_term"],
                regulation="R23",
            )
        )
        counts["academic_years"] += 1

    # 3. Classrooms
    for cr in raw["classrooms"]:
        if not db.query(ClassroomModel).filter_by(id=cr["id"]).first():
            db.add(ClassroomModel(id=cr["id"], name=cr["name"], capacity=cr.get("capacity") or 60))
            counts["classrooms"] += 1

    # 4. Sections
    for sec in raw["sections"]:
        if not db.query(SectionModel).filter_by(id=sec["id"]).first():
            db.add(
                SectionModel(
                    id=sec["id"],
                    department_id=sec["department_id"],
                    academic_year_id=sec["academic_year_id"],
                    name=sec["name"],
                    fixed_classroom_id=sec["fixed_classroom_id"],
                    student_count=sec.get("student_count") or 60,
                )
            )
            counts["sections"] += 1

    # 5. Batches
    for batch in raw["batches"]:
        if not db.query(BatchModel).filter_by(id=batch["id"]).first():
            db.add(
                BatchModel(
                    id=batch["id"],
                    section_id=batch["section_id"],
                    name=batch["name"],
                    student_count=batch.get("student_count") or 30,
                )
            )
            counts["batches"] += 1

    # 6. Subjects (10 PDF subjects + DA + LIB)
    for sub in raw["subjects"]:
        if not db.query(SubjectModel).filter_by(id=sub["id"]).first():
            db.add(
                SubjectModel(
                    id=sub["id"],
                    code=sub["code"],
                    name=sub["name"],
                    subject_type=sub["subject_type"],
                    required_lab_type=sub.get("required_lab_type"),
                )
            )
            counts["subjects"] += 1

    for extra_id, extra_code, extra_name in [
        ("SUB_DA", "DA", "Departmental Activity / Mentoring"),
        ("SUB_LIB", "LIB", "Library"),
    ]:
        if not db.query(SubjectModel).filter_by(id=extra_id).first():
            db.add(
                SubjectModel(
                    id=extra_id,
                    code=extra_code,
                    name=extra_name,
                    subject_type="THEORY",
                    required_lab_type=None,
                )
            )
            counts["subjects"] += 1

    # 7. Faculty
    wc = raw.get("workload_config", {})
    max_daily = wc.get("max_daily_periods", 5)
    max_weekly = wc.get("max_weekly_periods", 30)
    min_free = wc.get("min_daily_free_periods", 1)

    for fac in raw["faculty"]:
        if not db.query(FacultyModel).filter_by(id=fac["id"]).first():
            db.add(
                FacultyModel(
                    id=fac["id"],
                    name=fac["name"],
                    email=f"{fac['id'].lower()}@svce.edu.in",
                    department_id=dept_data["id"],
                    max_daily_periods=max_daily,
                    max_weekly_periods=max_weekly,
                    min_daily_free_periods=min_free,
                )
            )
            counts["faculty"] += 1

    db.flush()

    # 8. Curriculum Template
    cur_id = "CUR_CSE_R23_Y1_S2"
    cur = db.query(CurriculumModel).filter_by(id=cur_id).first()
    if not cur:
        cur = CurriculumModel(
            id=cur_id,
            department_id=dept_data["id"],
            regulation="R23",
            year_number=ay_data["year_number"],
            semester=ay_data["semester"],
            name="SVCE CSE I-II (R23)",
            is_active=True,
            revision=1,
        )
        db.add(cur)
        counts["curricula"] += 1
        db.flush()

    standard_spec = SECTION_CURRICULA["SEC_CSE_A"]
    cur_sub_map: Dict[str, str] = {}
    for key, val in standard_spec.items():
        sub_id = SUBJECT_KEY_TO_ID[key]
        cs_id = f"CS_SVCE_{key}"
        cur_sub_map[key] = cs_id
        if not db.query(CurriculumSubjectModel).filter_by(id=cs_id).first():
            weekly_p = val if isinstance(val, int) else val[1]
            is_split = key in ("CHE_LAB", "CE_LAB")
            db.add(
                CurriculumSubjectModel(
                    id=cs_id,
                    curriculum_id=cur_id,
                    subject_id=sub_id,
                    default_weekly_periods=weekly_p,
                    default_block_size=BLOCK_SIZES.get(key, 1),
                    applies_to_all_batches=is_split,
                    default_requires_faculty=key not in ("DA", "LIB"),
                )
            )
            counts["curriculum_subjects"] += 1

    db.flush()

    # 9. Faculty Eligibilities + Section Course Assignments
    seen_elig: set[Tuple[str, str]] = set()
    for sec_id, spec in SECTION_CURRICULA.items():
        for key, val in spec.items():
            sub_id = SUBJECT_KEY_TO_ID[key]
            requires_faculty = key not in ("DA", "LIB")
            if requires_faculty:
                fac_spec, weekly_p = val
                fac_ids = list(fac_spec) if isinstance(fac_spec, tuple) else [fac_spec]
                primary_fac = fac_ids[0]
                co_facs = fac_ids if len(fac_ids) > 1 else None
                for fid in fac_ids:
                    if (fid, sub_id) not in seen_elig:
                        seen_elig.add((fid, sub_id))
                        if not db.query(FacultyEligibilityModel).filter_by(faculty_id=fid, subject_id=sub_id).first():
                            db.add(FacultyEligibilityModel(id=f"ELIG_{fid}_{sub_id}", faculty_id=fid, subject_id=sub_id))
                            counts["eligibilities"] += 1
            else:
                weekly_p = val
                primary_fac = None
                co_facs = None

            batch_id: Optional[str] = None
            if key == "CHE_LAB":
                batch_id = f"{sec_id}_B1"
            elif key == "CE_LAB":
                batch_id = f"{sec_id}_B2"

            ca_id = f"CA_SVCE_{sec_id}_{key}"
            if not db.query(CourseAssignmentModel).filter_by(id=ca_id).first():
                db.add(
                    CourseAssignmentModel(
                        id=ca_id,
                        section_id=sec_id,
                        batch_id=batch_id,
                        subject_id=sub_id,
                        faculty_id=primary_fac,
                        co_faculty_ids_json=json.dumps(co_facs) if co_facs else "[]",
                        requires_faculty=requires_faculty,
                        weekly_periods=weekly_p,
                        block_size=BLOCK_SIZES.get(key, 1),
                        curriculum_subject_id=cur_sub_map.get(key),
                        applied_curriculum_revision=1,
                    )
                )
                counts["course_assignments"] += 1

    db.commit()
    return counts


def main():
    parser = argparse.ArgumentParser(description="Import SVCE I-II CSE dataset safely.")
    parser.add_argument("--db-url", default=None, help="Target SQLAlchemy database URL")
    args = parser.parse_args()

    if args.db_url:
        from sqlalchemy.orm import sessionmaker
        engine = create_database_engine(args.db_url)
        SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionMaker()
    else:
        db = SessionLocal()

    try:
        res = import_svce_dataset(db)
        print("SVCE dataset import summary:", json.dumps(res, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
