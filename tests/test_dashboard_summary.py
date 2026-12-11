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


def test_dashboard_summary_counts_workload_and_statuses(db_session):
    now = datetime.utcnow()
    db_session.add_all([
        DepartmentModel(id="DEP_CSE", code="CSE", name="Computer Science"),
        DepartmentModel(id="DEP_ECE", code="ECE", name="Electronics"),
    ])
    db_session.add_all([
        AcademicYearModel(id="AY_CSE", department_id="DEP_CSE", year_number=3, semester=5, academic_term="2026-2027 ODD"),
        AcademicYearModel(id="AY_ECE", department_id="DEP_ECE", year_number=3, semester=5, academic_term="2026-2027 ODD"),
    ])
    db_session.add_all([
        ClassroomModel(id="CR_1", name="R101", capacity=60),
        ClassroomModel(id="CR_2", name="R102", capacity=60),
        ClassroomModel(id="CR_3", name="R201", capacity=60),
    ])
    db_session.add_all([
        SectionModel(id="SEC_CSE_A", department_id="DEP_CSE", academic_year_id="AY_CSE", name="CSE 3A", student_count=50, fixed_classroom_id="CR_1"),
        SectionModel(id="SEC_CSE_B", department_id="DEP_CSE", academic_year_id="AY_CSE", name="CSE 3B", student_count=50, fixed_classroom_id="CR_2"),
        SectionModel(id="SEC_ECE_A", department_id="DEP_ECE", academic_year_id="AY_ECE", name="ECE 3A", student_count=50, fixed_classroom_id="CR_3"),
    ])
    db_session.add_all([
        SubjectModel(id="SUB_TH", code="CS501", name="OS", subject_type="THEORY"),
        SubjectModel(id="SUB_LAB", code="CS502L", name="OS Lab", subject_type="PRACTICAL", required_lab_type="SYS"),
    ])
    # 3 faculty: F1 (cap 30 default), F2 (cap 24 legacy stricter), F3 (0 periods)
    db_session.add_all([
        FacultyModel(id="F1", name="Fac One", email="f1@test.edu", department_id="DEP_CSE", max_weekly_periods=None),
        FacultyModel(id="F2", name="Fac Two", email="f2@test.edu", department_id="DEP_ECE", max_weekly_periods=24),
        FacultyModel(id="F3", name="Fac Three", email="f3@test.edu", department_id="DEP_CSE", max_weekly_periods=30),
    ])
    db_session.add_all([
        CourseAssignmentModel(id="ASG_1", subject_id="SUB_TH", section_id="SEC_CSE_A", faculty_id="F1", weekly_periods=4, block_size=1),
        CourseAssignmentModel(id="ASG_2", subject_id="SUB_LAB", section_id="SEC_CSE_A", faculty_id="F1", weekly_periods=3, block_size=3),
        CourseAssignmentModel(id="ASG_3", subject_id="SUB_TH", section_id="SEC_ECE_A", faculty_id="F2", weekly_periods=22, block_size=1),
    ])
    db_session.add(
        ConstraintConfigurationModel(
            id="CFG_1",
            name="Default",
            weights_json="{}",
            time_grid_json=json.dumps({"days": [0, 1, 2, 3, 4], "periods_per_day": 7, "break_periods": [3]}),
        )
    )
    # Run 1 (superseded draft for CSE_A)
    db_session.add(
        OptimizationRunModel(
            id="RUN_OLD",
            config_id="CFG_1",
            status="OPTIMAL",
            solve_time_seconds=0.3,
            generation_mode="sequential_section",
            validation_report_json=json.dumps({"academic_term": "2026-2027 ODD", "is_valid": True, "section_ids": ["SEC_CSE_A"]}),
            created_at=now - timedelta(hours=2),
        )
    )
    db_session.add(TimetableModel(id="TT_OLD", run_id="RUN_OLD", academic_term="2026-2027 ODD", section_id="SEC_CSE_A", is_published=False))
    # Run 2 (confirmed combined for CSE_A + ECE_A)
    db_session.add(
        OptimizationRunModel(
            id="RUN_CONF",
            config_id="CFG_1",
            status="OPTIMAL",
            solve_time_seconds=0.4,
            generation_mode="joint",
            validation_report_json=json.dumps({"academic_term": "2026-2027 ODD", "is_valid": True, "section_ids": ["SEC_CSE_A", "SEC_ECE_A"]}),
            created_at=now - timedelta(hours=1),
        )
    )
    db_session.add(TimetableModel(id="TT_CONF", run_id="RUN_CONF", academic_term="2026-2027 ODD", section_id=None, is_published=True))
    # F1 has 4 + 3 = 7 periods in TT_CONF; F2 has 22 periods (>= 90% of 24 = 21.6)
    db_session.add_all([
        TimetableEntryModel(id="E1", timetable_id="TT_CONF", assignment_id="ASG_1", faculty_id="F1", session_index=0, day=0, start_period=0, duration=4, classroom_id="CR_1"),
        TimetableEntryModel(id="E2", timetable_id="TT_CONF", assignment_id="ASG_2", faculty_id="F1", session_index=0, day=1, start_period=0, duration=3, classroom_id="CR_1"),
        TimetableEntryModel(id="E3", timetable_id="TT_CONF", assignment_id="ASG_3", faculty_id="F2", session_index=0, day=2, start_period=0, duration=4, classroom_id="CR_3"),
        TimetableEntryModel(id="E4", timetable_id="TT_CONF", assignment_id="ASG_3", faculty_id="F2", session_index=1, day=3, start_period=0, duration=4, classroom_id="CR_3"),
        TimetableEntryModel(id="E5", timetable_id="TT_CONF", assignment_id="ASG_3", faculty_id="F2", session_index=2, day=4, start_period=0, duration=4, classroom_id="CR_3"),
        TimetableEntryModel(id="E6", timetable_id="TT_CONF", assignment_id="ASG_3", faculty_id="F2", session_index=3, day=0, start_period=1, duration=5, classroom_id="CR_3"),
        TimetableEntryModel(id="E7", timetable_id="TT_CONF", assignment_id="ASG_3", faculty_id="F2", session_index=4, day=1, start_period=1, duration=5, classroom_id="CR_3"),
    ])
    db_session.commit()

    summary = TimetableService.get_dashboard_summary(db_session, academic_term="2026-2027 ODD")
    assert summary.departments_count == 2
    assert summary.sections_count == 3
    assert summary.faculty_count == 3
    assert summary.confirmed_sections_count == 2
    assert summary.pending_sections_count == 1

    cse_prog = next(p for p in summary.department_progress if p.code == "CSE")
    assert cse_prog.confirmed_sections == 1
    assert cse_prog.total_sections == 2
    assert cse_prog.progress_percent == 50

    ece_prog = next(p for p in summary.department_progress if p.code == "ECE")
    assert ece_prog.confirmed_sections == 1
    assert ece_prog.total_sections == 1
    assert ece_prog.progress_percent == 100

    # F1=7, F2=22, F3=0 -> avg = 29/3 = 9.7
    assert summary.average_workload == 9.7
    assert summary.within_limit_count == 3
    assert summary.approaching_limit_count == 1  # F2 at 22 >= 0.9*24
    assert summary.exceeding_limit_count == 0

    # Recent generations: RUN_CONF is Confirmed Combined 29/29 (100%), RUN_OLD is Superseded Sequential
    assert len(summary.recent_generations) == 2
    assert summary.recent_generations[0].status == "Confirmed"
    assert summary.recent_generations[0].generation_mode == "Combined"
    assert summary.recent_generations[0].scheduled_periods == 29
    assert summary.recent_generations[0].required_periods == 29
    assert summary.recent_generations[0].completion_percent == 100
    assert summary.recent_generations[1].status == "Superseded"
    assert summary.recent_generations[1].generation_mode == "Sequential"
