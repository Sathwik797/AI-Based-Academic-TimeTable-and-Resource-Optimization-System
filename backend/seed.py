"""
Database seed script populating all 15 tables with data equivalent
to the synthetic college dataset used in Phase 1 & 2.
"""
import json
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session
from backend.database import Base, SessionLocal
from backend.models import (
    AcademicYearModel,
    ClassroomModel,
    ConstraintConfigurationModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyAvailabilityModel,
    FacultyEligibilityModel,
    FacultyModel,
    LaboratoryModel,
    SectionModel,
    SubjectModel,
)
from optimizer.dataset import get_synthetic_dataset


def seed_database(db: Session = None):
    """Populate an empty, migrated database; never reset or alter existing records."""
    if db is None:
        with SessionLocal() as session:
            return seed_database(db=session)

    try:
        _seed_empty_database(db)
    except Exception:
        db.rollback()
        raise


def _seed_empty_database(db: Session):
    existing_tables = set(inspect(db.get_bind()).get_table_names())
    missing = set(Base.metadata.tables) - existing_tables
    if missing:
        raise RuntimeError("Database schema is missing tables. Run reviewed Alembic migrations before seeding.")
    for table in Base.metadata.sorted_tables:
        if db.execute(select(table).limit(1)).first() is not None:
            raise RuntimeError("Refusing to seed a non-empty database; existing data has been preserved.")

    data = get_synthetic_dataset()

    # 1. Departments
    dept_models = [
        DepartmentModel(id=d.id, name=d.name, code=d.code)
        for d in data["departments"]
    ]
    db.add_all(dept_models)
    db.flush()

    # 2. Academic Years (Semester 5 for Year 3)
    ay_cse = AcademicYearModel(
        id="AY_CSE_Y3_S5",
        department_id="DEP_CSE",
        year_number=3,
        semester=5,
        academic_term="2026-2027 ODD",
    )
    ay_ece = AcademicYearModel(
        id="AY_ECE_Y3_S5",
        department_id="DEP_ECE",
        year_number=3,
        semester=5,
        academic_term="2026-2027 ODD",
    )
    db.add_all([ay_cse, ay_ece])
    db.flush()

    # 3. Classrooms (Fixed rooms for sections)
    cr_models = [
        ClassroomModel(id=c.id, name=c.name, capacity=c.capacity)
        for c in data["classrooms"]
    ]
    db.add_all(cr_models)
    db.flush()

    # 4. Sections
    sec_models = []
    for s in data["sections"]:
        ay_id = "AY_CSE_Y3_S5" if "CSE" in s.id else "AY_ECE_Y3_S5"
        sec_models.append(
            SectionModel(
                id=s.id,
                department_id=s.department_id,
                academic_year_id=ay_id,
                name=s.name,
                student_count=s.student_count,
                fixed_classroom_id=s.fixed_classroom_id,
            )
        )
    db.add_all(sec_models)
    db.flush()

    # 5. Shared Laboratories
    lab_models = [
        LaboratoryModel(id=l.id, name=l.name, lab_type=l.lab_type, capacity=l.capacity)
        for l in data["laboratories"]
    ]
    db.add_all(lab_models)
    db.flush()

    # 6. Subjects
    sub_models = [
        SubjectModel(
            id=sub.id,
            code=sub.code,
            name=sub.name,
            subject_type=sub.subject_type.value,
            required_lab_type=sub.required_lab_type,
        )
        for sub in data["subjects"]
    ]
    db.add_all(sub_models)
    db.flush()

    # 7. Faculty
    fac_models = [
        FacultyModel(
            id=f.id,
            name=f.name,
            email=f"{f.id.lower()}@college.edu",
            department_id=f.department_id,
        )
        for f in data["faculty"]
    ]
    db.add_all(fac_models)
    db.flush()

    # 8. Faculty Eligibility
    elig_models = []
    for fac_id, elig in data["faculty_eligibility"].items():
        for sub_id in elig.eligible_subject_ids:
            elig_models.append(
                FacultyEligibilityModel(
                    id=f"ELIG_{fac_id}_{sub_id}",
                    faculty_id=fac_id,
                    subject_id=sub_id,
                )
            )
    db.add_all(elig_models)
    db.flush()

    # 9. Faculty Availability
    avail_models = []
    for fac_id, avail in data["faculty_availability"].items():
        for (day, period) in avail.unavailable_slots:
            avail_models.append(
                FacultyAvailabilityModel(
                    id=f"UNAVAIL_{fac_id}_d{day}_p{period}",
                    faculty_id=fac_id,
                    day=day,
                    period=period,
                    is_available=False,
                )
            )
    db.add_all(avail_models)
    db.flush()

    # 10. Course Assignments
    asg_models = [
        CourseAssignmentModel(
            id=a.id,
            subject_id=a.subject_id,
            section_id=a.section_id,
            batch_id=a.batch_id,
            faculty_id=a.faculty_id,
            weekly_periods=a.weekly_periods,
            block_size=a.block_size,
        )
        for a in data["assignments"]
    ]
    db.add_all(asg_models)
    db.flush()

    # 11. Constraint Configuration
    default_config = ConstraintConfigurationModel(
        id="CONFIG_DEFAULT",
        name="Default Engineering Schedule Rules",
        weights_json=json.dumps({
            "w_faculty_gaps": 8,
            "w_consecutive_workload": 6,
            "w_daily_workload_balance": 5,
            "w_weekly_workload_balance": 3,
            "w_subject_distribution": 7,
            "w_undesirable_slots": 2,
            "w_lab_fragmentation": 4,
            "w_section_gaps": 6,
        }),
        time_grid_json=json.dumps({
            "days": [0, 1, 2, 3, 4],
            "periods_per_day": 7,
            "break_periods": [3],
        }),
    )
    db.add(default_config)
    db.commit()

    print("Seed complete: synthetic college dataset added to an empty database.")


if __name__ == "__main__":
    seed_database()
