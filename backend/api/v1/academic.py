"""
REST API Router for Academic Entities CRUD.
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from backend.database import get_db
from backend.schemas import (
    AcademicTermSettingsRead,
    AcademicTermSettingsUpdate,
    AcademicYearCreate,
    AcademicYearRead,
    AcademicYearUpdate,
    ClassroomCreate,
    ClassroomRead,
    ClassroomUpdate,
    CourseAssignmentCreate,
    CourseAssignmentRead,
    CourseAssignmentUpdate,
    CurriculumApplyRequest,
    CurriculumApplyResponse,
    CurriculumCreate,
    CurriculumRead,
    CurriculumSubjectCreate,
    CurriculumSubjectRead,
    CurriculumSubjectUpdate,
    CurriculumUpdate,
    DepartmentCreate,
    DepartmentRead,
    DepartmentUpdate,
    FacultyAvailabilityCreate,
    FacultyAvailabilityRead,
    FacultyCreate,
    FacultyEligibilityCreate,
    FacultyEligibilityRead,
    FacultyRead,
    FacultyUpdate,
    LaboratoryCreate,
    LaboratoryRead,
    LaboratoryUpdate,
    ResetToCurriculumRequest,
    SectionCreate,
    SectionPeriodSummaryResponse,
    SectionRead,
    SectionUpdate,
    SubjectCreate,
    SubjectRead,
    SubjectUpdate,
)
from backend.services.academic_service import AcademicService
from backend.services.academic_settings_service import AcademicSettingsService
from backend.services.curriculum_service import CurriculumService

router = APIRouter(prefix="/academic", tags=["Academic Data Setup"])


# --- Departments ---
@router.get("/departments", response_model=List[DepartmentRead])
def list_departments(db: Session = Depends(get_db)):
    return AcademicService.get_departments(db)


@router.post("/departments", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(dept: DepartmentCreate, db: Session = Depends(get_db)):
    return AcademicService.create_department(db, dept.model_dump())


@router.put("/departments/{department_id}", response_model=DepartmentRead)
def update_department(department_id: str, dept: DepartmentUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_department(db, department_id, dept.model_dump(exclude_unset=True))


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_department(db, department_id)


# --- Academic Years ---
@router.get("/academic-years", response_model=List[AcademicYearRead])
def list_academic_years(db: Session = Depends(get_db)):
    return AcademicService.get_academic_years(db)


@router.post("/academic-years", response_model=AcademicYearRead, status_code=status.HTTP_201_CREATED)
def create_academic_year(ay: AcademicYearCreate, db: Session = Depends(get_db)):
    return AcademicService.create_academic_year(db, ay.model_dump())


@router.put("/academic-years/{academic_year_id}", response_model=AcademicYearRead)
def update_academic_year(academic_year_id: str, ay: AcademicYearUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_academic_year(db, academic_year_id, ay.model_dump(exclude_unset=True))


@router.delete("/academic-years/{academic_year_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_academic_year(academic_year_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_academic_year(db, academic_year_id)


# --- Classrooms ---
@router.get("/classrooms", response_model=List[ClassroomRead])
def list_classrooms(db: Session = Depends(get_db)):
    return AcademicService.get_classrooms(db)


@router.post("/classrooms", response_model=ClassroomRead, status_code=status.HTTP_201_CREATED)
def create_classroom(cr: ClassroomCreate, db: Session = Depends(get_db)):
    return AcademicService.create_classroom(db, cr.model_dump())


@router.put("/classrooms/{classroom_id}", response_model=ClassroomRead)
def update_classroom(classroom_id: str, cr: ClassroomUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_classroom(db, classroom_id, cr.model_dump(exclude_unset=True))


@router.delete("/classrooms/{classroom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_classroom(classroom_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_classroom(db, classroom_id)


# --- Sections ---
@router.get("/sections", response_model=List[SectionRead])
def list_sections(db: Session = Depends(get_db)):
    return AcademicService.get_sections(db)


@router.post("/sections", response_model=SectionRead, status_code=status.HTTP_201_CREATED)
def create_section(sec: SectionCreate, db: Session = Depends(get_db)):
    return AcademicService.create_section(db, sec.model_dump())


@router.put("/sections/{section_id}", response_model=SectionRead)
def update_section(section_id: str, sec: SectionUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_section(db, section_id, sec.model_dump(exclude_unset=True))


@router.delete("/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(section_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_section(db, section_id)


# --- Laboratories ---
@router.get("/laboratories", response_model=List[LaboratoryRead])
def list_laboratories(db: Session = Depends(get_db)):
    return AcademicService.get_laboratories(db)


@router.post("/laboratories", response_model=LaboratoryRead, status_code=status.HTTP_201_CREATED)
def create_laboratory(lab: LaboratoryCreate, db: Session = Depends(get_db)):
    return AcademicService.create_laboratory(db, lab.model_dump())


@router.put("/laboratories/{laboratory_id}", response_model=LaboratoryRead)
def update_laboratory(laboratory_id: str, lab: LaboratoryUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_laboratory(db, laboratory_id, lab.model_dump(exclude_unset=True))


@router.delete("/laboratories/{laboratory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_laboratory(laboratory_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_laboratory(db, laboratory_id)


# --- Subjects ---
@router.get("/subjects", response_model=List[SubjectRead])
def list_subjects(db: Session = Depends(get_db)):
    return AcademicService.get_subjects(db)


@router.post("/subjects", response_model=SubjectRead, status_code=status.HTTP_201_CREATED)
def create_subject(sub: SubjectCreate, db: Session = Depends(get_db)):
    return AcademicService.create_subject(db, sub.model_dump())


@router.put("/subjects/{subject_id}", response_model=SubjectRead)
def update_subject(subject_id: str, sub: SubjectUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_subject(db, subject_id, sub.model_dump(exclude_unset=True))


@router.delete("/subjects/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_subject(subject_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_subject(db, subject_id)


# --- Faculty ---
@router.get("/faculty", response_model=List[FacultyRead])
def list_faculty(db: Session = Depends(get_db)):
    return AcademicService.get_faculty(db)


@router.post("/faculty", response_model=FacultyRead, status_code=status.HTTP_201_CREATED)
def create_faculty(fac: FacultyCreate, db: Session = Depends(get_db)):
    return AcademicService.create_faculty(db, fac.model_dump())


@router.put("/faculty/{faculty_id}", response_model=FacultyRead)
def update_faculty(faculty_id: str, fac: FacultyUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_faculty(db, faculty_id, fac.model_dump(exclude_unset=True))


@router.delete("/faculty/{faculty_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty(faculty_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_faculty(db, faculty_id)


# --- Faculty Eligibility ---
@router.get("/faculty-eligibility", response_model=List[FacultyEligibilityRead])
def list_faculty_eligibility(db: Session = Depends(get_db)):
    return AcademicService.get_faculty_eligibility(db)


@router.post("/faculty-eligibility", response_model=FacultyEligibilityRead, status_code=status.HTTP_201_CREATED)
def create_faculty_eligibility(elig: FacultyEligibilityCreate, db: Session = Depends(get_db)):
    return AcademicService.create_faculty_eligibility(db, elig.model_dump())


@router.delete("/faculty-eligibility/{eligibility_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty_eligibility(eligibility_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_faculty_eligibility(db, eligibility_id)


# --- Faculty Availability ---
@router.get("/faculty-availability", response_model=List[FacultyAvailabilityRead])
def list_faculty_availability(db: Session = Depends(get_db)):
    return AcademicService.get_faculty_availability(db)


@router.post("/faculty-availability", response_model=FacultyAvailabilityRead, status_code=status.HTTP_201_CREATED)
def create_faculty_availability(avail: FacultyAvailabilityCreate, db: Session = Depends(get_db)):
    return AcademicService.create_faculty_availability(db, avail.model_dump())


@router.delete("/faculty-availability/{availability_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty_availability(availability_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_faculty_availability(db, availability_id)


# --- Course Assignments ---
@router.get("/course-assignments", response_model=List[CourseAssignmentRead])
def list_course_assignments(db: Session = Depends(get_db)):
    return AcademicService.get_course_assignments(db)


@router.post("/course-assignments", response_model=CourseAssignmentRead, status_code=status.HTTP_201_CREATED)
def create_course_assignment(asg: CourseAssignmentCreate, db: Session = Depends(get_db)):
    return AcademicService.create_course_assignment(db, asg.model_dump())


@router.put("/course-assignments/{assignment_id}", response_model=CourseAssignmentRead)
def update_course_assignment(assignment_id: str, asg: CourseAssignmentUpdate, db: Session = Depends(get_db)):
    return AcademicService.update_course_assignment(db, assignment_id, asg.model_dump(exclude_unset=True))


@router.delete("/course-assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course_assignment(assignment_id: str, db: Session = Depends(get_db)):
    AcademicService.delete_course_assignment(db, assignment_id)


@router.post("/course-assignments/{assignment_id}/reset-to-curriculum", response_model=CourseAssignmentRead)
def reset_course_assignment_to_curriculum(
    assignment_id: str, req: ResetToCurriculumRequest = ResetToCurriculumRequest(), db: Session = Depends(get_db)
):
    return CurriculumService.reset_assignment_to_curriculum(db, assignment_id, req.fields)


@router.get("/sections/{section_id}/period-summary", response_model=SectionPeriodSummaryResponse)
def get_section_period_summary(
    section_id: str, config_id: Optional[str] = Query(None), db: Session = Depends(get_db)
):
    return CurriculumService.get_section_period_summary(db, section_id, config_id=config_id)


# --- Curriculum Management (CP-1 / CP-2) ---
@router.get("/curricula", response_model=List[CurriculumRead])
def list_curricula(
    department_id: Optional[str] = Query(None),
    regulation: Optional[str] = Query(None),
    year_number: Optional[int] = Query(None),
    semester: Optional[int] = Query(None),
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
):
    return CurriculumService.list_curricula(
        db,
        department_id=department_id,
        regulation=regulation,
        year_number=year_number,
        semester=semester,
        include_archived=include_archived,
    )


@router.post("/curricula", response_model=CurriculumRead, status_code=status.HTTP_201_CREATED)
def create_curriculum(cur: CurriculumCreate, db: Session = Depends(get_db)):
    return CurriculumService.create_curriculum(db, cur.model_dump())


@router.put("/curricula/{curriculum_id}", response_model=CurriculumRead)
def update_curriculum(curriculum_id: str, cur: CurriculumUpdate, db: Session = Depends(get_db)):
    return CurriculumService.update_curriculum(db, curriculum_id, cur.model_dump(exclude_unset=True))


@router.delete("/curricula/{curriculum_id}")
def archive_or_delete_curriculum(curriculum_id: str, db: Session = Depends(get_db)):
    return CurriculumService.archive_or_delete_curriculum(db, curriculum_id)


@router.post("/curricula/{curriculum_id}/subjects", response_model=CurriculumSubjectRead, status_code=status.HTTP_201_CREATED)
def add_curriculum_subject(curriculum_id: str, item: CurriculumSubjectCreate, db: Session = Depends(get_db)):
    return CurriculumService.add_curriculum_subject(db, curriculum_id, item.model_dump())


@router.put("/curricula/{curriculum_id}/subjects/{item_id}", response_model=CurriculumSubjectRead)
def update_curriculum_subject(
    curriculum_id: str, item_id: str, item: CurriculumSubjectUpdate, db: Session = Depends(get_db)
):
    return CurriculumService.update_curriculum_subject(db, curriculum_id, item_id, item.model_dump(exclude_unset=True))


@router.delete("/curricula/{curriculum_id}/subjects/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_curriculum_subject(curriculum_id: str, item_id: str, db: Session = Depends(get_db)):
    CurriculumService.remove_curriculum_subject(db, curriculum_id, item_id)


@router.post("/curricula/{curriculum_id}/apply", response_model=CurriculumApplyResponse)
def apply_curriculum(curriculum_id: str, req: CurriculumApplyRequest, db: Session = Depends(get_db)):
    return CurriculumService.apply_curriculum(db, curriculum_id, req)


# --- Term-Level Academic Settings ---
@router.get("/term-settings", response_model=AcademicTermSettingsRead)
def get_term_settings(
    academic_term: str = Query(..., description="Academic term identifier, e.g. '2026-2027 ODD'"),
    db: Session = Depends(get_db),
):
    return AcademicSettingsService.get_settings(db, academic_term)


@router.put("/term-settings", response_model=AcademicTermSettingsRead)
def update_term_settings(
    payload: AcademicTermSettingsUpdate,
    academic_term: str = Query(..., description="Academic term identifier, e.g. '2026-2027 ODD'"),
    db: Session = Depends(get_db),
):
    return AcademicSettingsService.upsert_settings(db, academic_term, payload)
