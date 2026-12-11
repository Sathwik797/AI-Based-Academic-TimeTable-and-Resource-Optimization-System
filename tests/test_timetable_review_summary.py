import json
from datetime import datetime, timedelta
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import (
    AcademicYearModel,
    ClassroomModel,
    ConstraintConfigurationModel,
    CourseAssignmentModel,
    DepartmentModel,
    FacultyModel,
    OptimizationRunModel,
    SectionModel,
    SubjectModel,
    TimetableEntryModel,
    TimetableModel,
)
from backend.services.timetable_service import TimetableService


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_review_summary_and_draft_retrieval(db_session):
    now = datetime.utcnow()
    db_session.add(DepartmentModel(id="DEP_CSE", code="CSE", name="CSE"))
    db_session.add(AcademicYearModel(id="AY_1", department_id="DEP_CSE", year_number=3, semester=5, academic_term="2026-2027 ODD"))
    db_session.add(ClassroomModel(id="CR_1", name="R101", capacity=60))
    db_session.add(SectionModel(id="SEC_A", department_id="DEP_CSE", academic_year_id="AY_1", name="CSE 3A", student_count=50, fixed_classroom_id="CR_1"))
    db_session.add_all([
        SubjectModel(id="SUB_1", code="CS501", name="OS", subject_type="THEORY"),
        SubjectModel(id="SUB_2", code="CS502L", name="OS Lab", subject_type="PRACTICAL", required_lab_type="SYS"),
    ])
    db_session.add(FacultyModel(id="F1", name="Fac One", email="f1@test.edu", department_id="DEP_CSE"))
    db_session.add_all([
        CourseAssignmentModel(id="ASG_1", subject_id="SUB_1", section_id="SEC_A", faculty_id="F1", weekly_periods=4, block_size=1),
        CourseAssignmentModel(id="ASG_2", subject_id="SUB_2", section_id="SEC_A", faculty_id="F1", weekly_periods=3, block_size=3),
    ])
    db_session.add(ConstraintConfigurationModel(id="CFG_1", name="Default", weights_json="{}", time_grid_json='{"days":[0,1,2,3,4],"periods_per_day":7,"break_periods":[3]}'))
    db_session.add_all([
        OptimizationRunModel(id="RUN_PUB", config_id="CFG_1", status="OPTIMAL", solve_time_seconds=0.2, validation_report_json='{"academic_term":"2026-2027 ODD","is_valid":true,"section_ids":["SEC_A"]}', created_at=now - timedelta(hours=1)),
        OptimizationRunModel(id="RUN_DRAFT", config_id="CFG_1", status="FEASIBLE", solve_time_seconds=0.3, validation_report_json='{"academic_term":"2026-2027 ODD","is_valid":true,"is_partial":true,"section_ids":["SEC_A"]}', created_at=now),
    ])
    db_session.add_all([
        TimetableModel(id="TT_PUB", run_id="RUN_PUB", academic_term="2026-2027 ODD", section_id="SEC_A", is_published=True),
        TimetableModel(id="TT_DRAFT", run_id="RUN_DRAFT", academic_term="2026-2027 ODD", section_id="SEC_A", is_published=False),
    ])
    # Published has 4 periods; draft has 3-period lab (incomplete 3/7)
    db_session.add_all([
        TimetableEntryModel(id="E_PUB", timetable_id="TT_PUB", assignment_id="ASG_1", faculty_id="F1", session_index=0, day=0, start_period=0, duration=4, classroom_id="CR_1"),
        TimetableEntryModel(id="E_DRF", timetable_id="TT_DRAFT", assignment_id="ASG_2", faculty_id="F1", session_index=0, day=1, start_period=0, duration=3, classroom_id="CR_1"),
    ])
    db_session.commit()

    rev = TimetableService.get_timetable_review_summary(db_session, "TT_DRAFT")
    assert rev.is_published is False
    assert rev.is_partial is True
    assert rev.total_scheduled_periods == 3
    assert rev.total_required_periods == 7
    assert rev.unscheduled_periods == 4
    assert len(rev.conflicting_confirmed_sections) == 1
    assert rev.conflicting_confirmed_sections[0].existing_timetable_id == "TT_PUB"
    assert rev.sections[0].assigned_faculty_count == 1
    assert rev.sections[0].is_complete is False

    # Specific draft retrieval returns TT_DRAFT entry, not TT_PUB
    draft_view = TimetableService.get_section_timetable(db_session, "SEC_A", academic_term="2026-2027 ODD", timetable_id="TT_DRAFT")
    assert len(draft_view.cells) == 1
    assert draft_view.cells[0].subject_code == "CS502L"
