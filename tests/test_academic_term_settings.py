import json
from datetime import datetime
from fastapi import HTTPException
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import (
    AcademicYearModel,
    ConstraintConfigurationModel,
    DepartmentModel,
    OptimizationRunModel,
    TimetableModel,
)
from backend.schemas import AcademicTermSettingsUpdate
from backend.services.academic_settings_service import AcademicSettingsService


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


def test_default_timings_and_lunch_exclusion(db_session):
    res = AcademicSettingsService.get_settings(db_session, "2026-2027 EVEN")
    assert res.source == "default"
    assert res.timings_persisted is False
    assert res.working_days == [0, 1, 2, 3, 4, 5]
    assert res.teaching_periods_per_day == 6
    assert res.total_weekly_periods == 36
    assert res.available_academic_periods == 30
    assert res.required_minutes == 350
    assert res.available_operating_minutes == 350
    assert res.remaining_operating_minutes == 0
    assert len(res.schedule_slots) == 7
    assert res.schedule_slots[0].start_time == "09:50"
    assert res.schedule_slots[0].end_time == "10:40"
    assert res.schedule_slots[3].kind == "LUNCH"
    assert res.schedule_slots[3].start_time == "12:20"
    assert res.schedule_slots[3].end_time == "13:10"
    assert res.schedule_slots[-1].end_time == "15:40"
    assert res.time_grid.break_periods == [3]


def test_save_reload_and_term_isolation(db_session):
    payload = AcademicTermSettingsUpdate(
        working_days=[0, 1, 2, 3, 4],
        teaching_periods_per_day=5,
        period_duration_minutes=55,
        college_start_time="09:00",
        college_end_time="15:00",
        lunch_after_period=2,
        lunch_duration_minutes=45,
        reserved_activity_periods=4,
    )
    saved = AcademicSettingsService.upsert_settings(db_session, "2026-2027 ODD", payload)
    assert saved.source == "persisted"
    assert saved.timings_persisted is True
    assert saved.total_weekly_periods == 25
    assert saved.available_academic_periods == 21
    assert saved.required_minutes == 320
    assert saved.available_operating_minutes == 360
    assert saved.remaining_operating_minutes == 40

    reloaded = AcademicSettingsService.get_settings(db_session, "2026-2027 ODD")
    assert reloaded.working_days == [0, 1, 2, 3, 4]
    assert reloaded.college_start_time == "09:00"
    assert reloaded.college_end_time == "15:00"

    other_term = AcademicSettingsService.get_settings(db_session, "2027-2028 ODD")
    assert other_term.source == "default"
    assert other_term.working_days == [0, 1, 2, 3, 4, 5]


def test_validation_rejects_excess_hours_and_activity_budget(db_session):
    with pytest.raises(HTTPException) as exc_hours:
        AcademicSettingsService.upsert_settings(
            db_session,
            "2026-2027 ODD",
            AcademicTermSettingsUpdate(
                working_days=[0, 1, 2, 3, 4],
                teaching_periods_per_day=6,
                period_duration_minutes=60,
                college_start_time="09:00",
                college_end_time="14:00",  # 300 mins < 360+45
                lunch_after_period=3,
                lunch_duration_minutes=45,
                reserved_activity_periods=5,
            ),
        )
    assert exc_hours.value.status_code == 400

    with pytest.raises(HTTPException) as exc_act:
        AcademicSettingsService.upsert_settings(
            db_session,
            "2026-2027 ODD",
            AcademicTermSettingsUpdate(
                working_days=[0, 1],
                teaching_periods_per_day=4,  # 8 total
                period_duration_minutes=50,
                college_start_time="09:00",
                college_end_time="16:00",
                lunch_after_period=2,
                lunch_duration_minutes=40,
                reserved_activity_periods=9,
            ),
        )
    assert exc_act.value.status_code == 400


def test_confirmed_timetable_protection(db_session):
    db_session.add(DepartmentModel(id="DEP_CSE", code="CSE", name="CSE"))
    db_session.add(
        AcademicYearModel(
            id="AY_1",
            department_id="DEP_CSE",
            year_number=3,
            semester=5,
            academic_term="2026-2027 ODD",
        )
    )
    db_session.add(
        ConstraintConfigurationModel(
            id="CFG_1",
            name="Confirmed 5-day",
            weights_json="{}",
            time_grid_json=json.dumps({"days": [0, 1, 2, 3, 4], "periods_per_day": 7, "break_periods": [3]}),
        )
    )
    db_session.add(
        OptimizationRunModel(
            id="RUN_1",
            config_id="CFG_1",
            status="OPTIMAL",
            solve_time_seconds=0.5,
            created_at=datetime.utcnow(),
        )
    )
    db_session.add(
        TimetableModel(
            id="TT_1",
            run_id="RUN_1",
            academic_term="2026-2027 ODD",
            is_published=True,
        )
    )
    db_session.commit()

    # Must preserve 5-day grid instead of overwriting with 6-day default
    res = AcademicSettingsService.get_settings(db_session, "2026-2027 ODD")
    assert res.has_confirmed_timetables is True
    assert res.source == "confirmed_timetable"
    assert res.timings_persisted is False
    assert res.working_days == [0, 1, 2, 3, 4]
    assert res.teaching_periods_per_day == 6

    # Incompatible 6-day grid change must be rejected with 409
    with pytest.raises(HTTPException) as exc_conflict:
        AcademicSettingsService.upsert_settings(
            db_session,
            "2026-2027 ODD",
            AcademicTermSettingsUpdate(
                working_days=[0, 1, 2, 3, 4, 5],
                teaching_periods_per_day=6,
                period_duration_minutes=50,
                college_start_time="09:50",
                college_end_time="15:40",
                lunch_after_period=3,
                lunch_duration_minutes=50,
                reserved_activity_periods=6,
            ),
        )
    assert exc_conflict.value.status_code == 409
