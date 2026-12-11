"""Phase 1A regressions. Every persistence test uses an owned temporary database."""
import json
from collections import defaultdict

import pytest

from backend.adapter import DatabaseAdapter
from backend.models import (AcademicYearModel, ClassroomModel, ConstraintConfigurationModel,
    CourseAssignmentModel, DepartmentModel, FacultyEligibilityModel, FacultyModel,
    OptimizationRunModel, SectionModel, SubjectModel, TimetableEntryModel, TimetableModel)
from optimizer.engine import TimetableOptimizer, SolverStatus
from optimizer.models import (CourseAssignment, Department, Faculty, FacultyEligibility,
    Section, Subject, SubjectType, TimeGridConfig)
from optimizer.validator import ScheduledSlot, TimetableValidator

GRID = TimeGridConfig(list(range(6)), 7, {3})
GRID_JSON = {"days": GRID.days, "periods_per_day": 7, "break_periods": [3]}
EXISTING_26 = {(d, p) for d in range(5) for p in (0, 1, 2, 4, 5)} | {(5, 0)}


def optimizer(periods=5, block=1, external=None, grid=GRID, cap=30, free=1, daily=5):
    subject = Subject("T", "T", "Teaching", SubjectType.PRACTICAL if block > 1 else SubjectType.THEORY)
    return TimetableOptimizer(
        grid, [Department("D", "Department", "D")], [Section("S", "D", "Section", "R")], [],
        [subject], [Faculty("F", "Faculty", "D", daily, cap, free)],
        {"F": FacultyEligibility("F", {"T"})}, {},
        [CourseAssignment("A", "T", "S", None, "F", periods, block)],
        allocate_lab_rooms=False, external_faculty_blocks={"F": external or set()},
    )


def validator(opt):
    return TimetableValidator(
        opt.time_config, opt.preprocessor.generate_sessions(), opt.sections, [], opt.subjects,
        {}, {"F": {"T"}}, faculty=opt.faculty, allocate_lab_rooms=False,
        external_faculty_blocks=opt.external_faculty_blocks,
    )


def slot(index, day, start, duration=1):
    return ScheduledSlot(f"A_S{index}", "A", "T", "S", "F", day, start, duration,
                         list(range(start, start + duration)),
                         SubjectType.PRACTICAL if duration > 1 else SubjectType.THEORY,
                         "R", None)


def test_existing_26_allows_only_four_additional_periods():
    opt = optimizer(external=EXISTING_26)
    result = opt.solve(3, num_workers=1, allow_partial=True)
    assert result.status == SolverStatus.OPTIMAL
    assert sum(s.duration for s in result.schedule) == 4
    assert result.validation_report.is_valid
    assert result.validation_report.faculty_workload["F"] == 30
    assert all((s.day, p) not in EXISTING_26 for s in result.schedule for p in s.periods)


def test_existing_four_daily_allows_one_and_cannot_disable_free_period():
    opt = optimizer(2, external={(0, p) for p in (0, 1, 2, 4)},
                    grid=TimeGridConfig([0], 7, {3}), free=0, daily=None)
    result = opt.solve(3, num_workers=1, allow_partial=True)
    assert result.status == SolverStatus.OPTIMAL
    assert len(result.schedule) == 1
    assert result.validation_report.faculty_workload["F"] == 5


def test_three_period_practical_is_intact_and_counts_three():
    result = optimizer(6, 3, EXISTING_26).solve(3, num_workers=1, allow_partial=True)
    assert result.status == SolverStatus.OPTIMAL
    assert len(result.schedule) == 1
    assert result.schedule[0].duration == 3
    assert result.validation_report.faculty_workload["F"] == 29


def test_independent_validator_rejects_cumulative_weekly_and_daily_loads():
    opt = optimizer(external=EXISTING_26)
    report = validator(opt).validate([slot(i + 1, 5, p) for i, p in enumerate((1, 2, 4, 5, 6))])
    assert not report.is_valid
    assert any("H-WORKLOAD-WEEK" in v for v in report.violation_details)
    assert any("H-FREE-PERIOD" in v for v in report.violation_details)


@pytest.mark.parametrize("duration,start,external", [(1, 1, {(0, 0), (0, 1), (0, 2)}), (3, 0, {(0, 1)})])
def test_theory_practical_collision_on_any_occupied_period(duration, start, external):
    opt = optimizer(duration, duration, external)
    report = validator(opt).validate([slot(1, 0, start, duration)])
    assert not report.is_valid
    assert any("H4" in v for v in report.violation_details)


def test_load_below_24_is_valid():
    result = optimizer(1, cap=24).solve(3, num_workers=1)
    assert result.validation_report.is_valid
    assert result.validation_report.faculty_workload["F"] == 1


@pytest.fixture
def college(database_factory, api_client_factory):
    with database_factory(seed=False) as (_, sessions):
        with sessions() as db:
            for i in range(1, 4):
                db.add(DepartmentModel(id=f"D{i}", code=f"D{i}", name=f"Branch {i}"))
                db.add(AcademicYearModel(id=f"Y{i}", department_id=f"D{i}", year_number=i,
                                        semester=2*i-1, academic_term="TERM"))
            for i, year in [(1, 1), (2, 1), (3, 2), (4, 3)]:
                db.add(ClassroomModel(id=f"R{i}", name=f"Room {i}", capacity=60))
                db.add(SectionModel(id=f"S{i}", department_id=f"D{year}", academic_year_id=f"Y{year}",
                                    name=f"Section {i}", student_count=40, fixed_classroom_id=f"R{i}"))
            db.add(FacultyModel(id="F", name="Shared Faculty", email="f@example.test", department_id="D1",
                                max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1))
            db.add(FacultyModel(id="F_OTHER", name="Shared Faculty", email="other@example.test", department_id="D2",
                                max_daily_periods=5, max_weekly_periods=30, min_daily_free_periods=1))
            for kind in ["THEORY", "PRACTICAL"]:
                db.add(SubjectModel(id=kind, code=kind, name=kind, subject_type=kind))
                db.add(FacultyEligibilityModel(id=kind, subject_id=kind, faculty_id="F"))
            db.add(ConstraintConfigurationModel(id="CFG", name="College", time_grid_json=json.dumps(GRID_JSON), weights_json="{}"))
            db.commit()
        with api_client_factory(sessions) as client:
            yield sessions, client


def timetable(db, identity, sections, published=True, combined_year=None, faculty="F", term="TERM"):
    """positions: {section_id: [(day, start, duration), ...]}"""
    run = OptimizationRunModel(id=f"RUN_{identity}", config_id="CFG", status="FEASIBLE", solve_time_seconds=0,
                              allocate_lab_rooms=False, validation_report_json='{"is_partial": false}')
    db.add(run)
    section = next(iter(sections)) if combined_year is None else None
    tt = TimetableModel(id=identity, run_id=run.id, academic_term=term, section_id=section,
                        academic_year_id=combined_year, is_published=published)
    db.add(tt)
    for sec, positions in sections.items():
        groups = defaultdict(list)
        for day, start, duration in positions:
            groups[duration].append((day, start))
        for duration, values in groups.items():
            aid = f"{identity}_{sec}_{duration}"
            db.add(CourseAssignmentModel(id=aid, subject_id="PRACTICAL" if duration > 1 else "THEORY",
                                        section_id=sec, faculty_id=faculty, weekly_periods=len(values)*duration,
                                        block_size=duration))
            for index, (day, start) in enumerate(values, 1):
                db.add(TimetableEntryModel(id=f"{aid}_E{index}", timetable_id=identity, assignment_id=aid,
                    faculty_id=faculty, faculty_ids_json=json.dumps([faculty]), session_id=f"{aid}_S{index}",
                    session_index=index, day=day, start_period=start, duration=duration,
                    classroom_id=f"R{sec[1:]}", laboratory_id=None))
    db.commit()
    return tt.id


def add_demand(db, section="S4", periods=5):
    db.add(CourseAssignmentModel(id="DEMAND", subject_id="THEORY", section_id=section,
                                 faculty_id="F", weekly_periods=periods, block_size=1))
    db.commit()


def generate(client, section="S4", **extra):
    return client.post("/api/v1/timetable/generate", json={
        "section_id": section, "academic_term": "TERM", "time_grid": GRID_JSON,
        "allocate_lab_rooms": False, "time_limit_seconds": 3, **extra,
    })


def test_api_generation_counts_multiple_branches_years_and_subjects(college):
    sessions, client = college
    with sessions() as db:
        # Fourteen periods in branch one; twelve in another branch/year.
        first = sorted(EXISTING_26)[:14]
        second = sorted(EXISTING_26)[14:]
        timetable(db, "OLD1", {"S1": [(d,p,1) for d,p in first]})
        timetable(db, "OLD3", {"S3": [(d,p,1) for d,p in second]})
        add_demand(db)
    response = generate(client, allow_partial=True)
    assert response.status_code == 200, response.text
    assert response.json()["scheduled_sessions_count"] == 4
    assert response.json()["validation_report"]["faculty_workload"]["F"] == 30
    with sessions() as db:
        assert db.get(TimetableModel, "OLD1").is_published
        assert db.get(TimetableModel, "OLD3").is_published


def test_regeneration_excludes_only_replaced_section(college):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OLD1", {"S1": [(0,0,3)]})
        timetable(db, "OLD2", {"S2": [(0,4,1)]})
        timetable(db, "OLD3", {"S3": [(1,0,3)]})
        inputs = DatabaseAdapter.load_optimizer_inputs(db, "CFG", "TERM", academic_year_id="Y1",
                    section_ids=["S1"], include_external_commitments=True)
        assert inputs["external_faculty_blocks"]["F"] == {(0,4), (1,0), (1,1), (1,2)}
        assert inputs["faculty_availability"]["F"].unavailable_slots == set()
    response = generate(client, "S1", confirm_regenerate=True)
    assert response.status_code == 200, response.text
    assert response.json()["validation_report"]["faculty_workload"]["F"] == 7
    with sessions() as db:
        assert not db.get(TimetableModel, "OLD1").is_published
        assert db.get(TimetableModel, "OLD2").is_published
        assert db.get(TimetableModel, "OLD3").is_published
        assert db.get(TimetableEntryModel, "OLD2_S2_1_E1").start_period == 4


@pytest.mark.parametrize("published", [False, True])
def test_confirmation_and_edit_reject_weekly_overload_without_mutation(college, published):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OTHER", {"S3": [(d,p,1) for d,p in sorted(EXISTING_26)]})
        timetable(db, "TARGET", {"S1": [(5,p,1) for p in (1,2,4,5,6)]}, published=published)
    if published:
        response = client.put("/api/v1/timetable/entries/TARGET_S1_1_E1", json={"day":5,"start_period":1})
    else:
        response = client.post("/api/v1/timetable/TARGET/publish")
    assert response.status_code == 409, response.text
    assert "H-WORKLOAD-WEEK" in response.text
    with sessions() as db:
        assert db.get(TimetableModel, "TARGET").is_published == published
        assert db.get(TimetableModel, "OTHER").is_published
        assert db.get(TimetableEntryModel, "TARGET_S1_1_E1").start_period == 1


@pytest.mark.parametrize("operation", ["edit", "confirm"])
def test_daily_overload_rejected_even_without_collision(college, operation):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OTHER", {"S3": [(0,p,1) for p in (0,1,2,4)]})
        positions = [(0,5,1), (1,0,1)] if operation == "edit" else [(0,5,1), (0,6,1)]
        timetable(db, "TARGET", {"S1": positions}, published=operation=="edit")
    if operation == "edit":
        response = client.put("/api/v1/timetable/entries/TARGET_S1_1_E2", json={"day":0,"start_period":6})
    else:
        response = client.post("/api/v1/timetable/TARGET/publish")
    assert response.status_code == 409, response.text
    assert "H-WORKLOAD-DAY" in response.text
    with sessions() as db:
        if operation == "edit":
            assert db.get(TimetableEntryModel, "TARGET_S1_1_E2").day == 1
        else:
            assert not db.get(TimetableModel, "TARGET").is_published


@pytest.mark.parametrize("target,other", [("S1","S2"), ("S1","S3"), ("S3","S4")])
def test_confirmation_prevents_theory_practical_collision_across_scopes(college, target, other):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OTHER", {other: [(0,0,3)]})
        timetable(db, "TARGET", {target: [(0,1,1)]}, published=False)
    response = client.post("/api/v1/timetable/TARGET/publish")
    assert response.status_code == 409
    assert "H4" in response.text


def test_mixed_publication_scope_replaces_one_section_and_preserves_entries(college):
    sessions, client = college
    with sessions() as db:
        timetable(db, "COMBINED", {"S1": [(0,0,1)], "S2": [(0,1,1)]}, combined_year="Y1")
    response = generate(client, "S1", confirm_regenerate=True)
    assert response.status_code == 200, response.text
    with sessions() as db:
        assert not db.get(TimetableModel, "COMBINED").is_published
        assert db.query(TimetableEntryModel).filter_by(timetable_id="COMBINED").count() == 2
        active = db.query(TimetableModel).filter_by(is_published=True).all()
        assert sorted(t.section_id for t in active) == ["S1", "S2"]
        preserved = next(t for t in active if t.section_id == "S2")
        assert [(e.day, e.start_period) for e in preserved.entries] == [(0, 1)]


def test_confirm_valid_draft_and_manual_move_below_24(college):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OTHER", {"S3": [(0,0,3)]})
        timetable(db, "TARGET", {"S1": [(0,4,1)]}, published=False)
    assert client.post("/api/v1/timetable/TARGET/publish").status_code == 200
    response = client.put("/api/v1/timetable/entries/TARGET_S1_1_E1", json={"day":0,"start_period":5})
    assert response.status_code == 200, response.text


def test_workload_update_aggregates_confirmed_sections(college):
    sessions, client = college
    with sessions() as db:
        values = sorted(EXISTING_26)
        timetable(db, "ONE", {"S1": [(d,p,1) for d,p in values[:13]]})
        timetable(db, "TWO", {"S3": [(d,p,1) for d,p in values[13:]]})
    response = client.put("/api/v1/academic/faculty/F", json={"max_weekly_periods":24})
    assert response.status_code == 409
    with sessions() as db:
        assert db.get(FacultyModel, "F").max_weekly_periods == 30


@pytest.mark.parametrize("value,code", [(23,400),(24,200),(30,200),(31,400),(None,200)])
def test_weekly_configuration_range(college, value, code):
    _, client = college
    assert client.put("/api/v1/academic/faculty/F", json={"max_weekly_periods":value}).status_code == code


def test_free_period_setting_cannot_be_zero(college):
    _, client = college
    assert client.put("/api/v1/academic/faculty/F", json={"min_daily_free_periods":0}).status_code == 400


def test_same_name_different_id_does_not_consume_faculty_workload(college):
    sessions, _ = college
    with sessions() as db:
        timetable(db, "OTHER", {"S3": [(0,0,3)]}, faculty="F_OTHER")
        add_demand(db, "S1", 1)
        inputs = DatabaseAdapter.load_optimizer_inputs(db, "CFG", "TERM", section_ids=["S1"], include_external_commitments=True)
        assert "F" not in inputs["external_faculty_blocks"]
        assert len(inputs["external_faculty_blocks"]["F_OTHER"]) == 3


def test_drafts_and_other_terms_not_counted(college):
    sessions, _ = college
    with sessions() as db:
        timetable(db, "DRAFT", {"S3": [(0,0,3)]}, published=False)
        timetable(db, "OTHER_TERM", {"S4": [(0,0,3)]}, term="OTHER")
        blocks, _ = DatabaseAdapter.load_external_commitments(db, "TERM")
        assert blocks == {}


@pytest.mark.parametrize("extra", [{"academic_term":"OTHER"}, {"academic_year_id":"Y2"}])
def test_scope_mismatch_cannot_hide_confirmed_commitments(college, extra):
    _, client = college
    response = generate(client, "S1", **extra)
    assert response.status_code == 400


def test_confirmation_rechecks_commitments_added_after_draft(college):
    sessions, client = college
    with sessions() as db:
        add_demand(db, "S1", 5)
    response = generate(client, "S1", publish=False)
    assert response.status_code == 200
    draft_id = response.json()["timetable_id"]
    with sessions() as db:
        occupied = {(e.day,p) for e in db.query(TimetableEntryModel).filter_by(timetable_id=draft_id)
                    for p in range(e.start_period,e.start_period+e.duration)}
        remaining = [(d,p) for d in GRID.days for p in [p for p in (0,1,2,4,5,6) if (d,p) not in occupied][:5]]
        # This simulated later commitment makes cumulative load invalid even if
        # there are no time collisions with the draft.
        timetable(db, "LATER", {"S3": [(d,p,1) for d,p in remaining[:26]]})
    confirmation = client.post(f"/api/v1/timetable/{draft_id}/publish")
    assert confirmation.status_code == 409
    assert "H-WORKLOAD-WEEK" in confirmation.text
    with sessions() as db:
        assert not db.get(TimetableModel,draft_id).is_published


def test_mismatched_time_grids_are_reported_not_miscounted(college):
    sessions, client = college
    with sessions() as db:
        timetable(db, "OTHER", {"S3": [(0,0,3)]})
        add_demand(db, "S1", 1)
    response = generate(client, "S1", time_grid={"days":[0,1,2,3,4],"periods_per_day":7,"break_periods":[3]})
    assert response.status_code == 409
    assert "different time grid" in response.text


def test_existing_confirmed_collision_is_not_deduplicated(college):
    sessions, client = college
    with sessions() as db:
        timetable(db, "ONE", {"S2": [(0,0,3)]})
        timetable(db, "TWO", {"S3": [(0,1,1)]})
        add_demand(db, "S1", 1)
    response = generate(client, "S1")
    assert response.status_code == 409
    assert "Confirmed faculty collision" in response.text


def test_lock_is_acquired_after_sqlalchemy_read_transaction(college):
    from backend.transaction import serialized_write_transaction
    sessions, _ = college
    with sessions() as db:
        db.get(FacultyModel, "F")  # ORM autobegin, e.g. authentication.
        assert db.in_transaction()
        with serialized_write_transaction(db):
            assert db.connection().connection.driver_connection.in_transaction
            from sqlalchemy.exc import OperationalError
            with sessions.kw["bind"].connect() as competing:
                competing.exec_driver_sql("PRAGMA busy_timeout=10")
                with pytest.raises(OperationalError, match="locked"):
                    competing.exec_driver_sql("BEGIN IMMEDIATE")


def test_immediate_publish_rechecks_workload_after_solve(college, monkeypatch):
    sessions, client = college
    with sessions() as db:
        add_demand(db, "S1", 5)
    original_solve = TimetableOptimizer.solve

    def solve_with_later_commitment(self, *args, **kwargs):
        result = original_solve(self, *args, **kwargs)
        assert result.validation_report.is_valid
        occupied = {(s.day,p) for s in result.schedule for p in s.periods}
        remaining = [(d,p) for d in GRID.days
                     for p in [p for p in (0,1,2,4,5,6) if (d,p) not in occupied][:5]]
        assert len(remaining) >= 26
        with sessions() as db:
            timetable(db, "CONCURRENT", {"S3": [(d,p,1) for d,p in remaining[:26]]})
        return result

    monkeypatch.setattr(TimetableOptimizer, "solve", solve_with_later_commitment)
    response = generate(client, "S1")
    assert response.status_code == 409, response.text
    assert "H-WORKLOAD-WEEK" in response.text
    with sessions() as db:
        assert db.query(TimetableModel).count() == 1
        assert db.get(TimetableModel, "CONCURRENT").is_published


def test_infeasibility_diagnosis_includes_confirmed_workload():
    result = optimizer(5, external=EXISTING_26).solve(3, num_workers=1)
    assert result.status == SolverStatus.INFEASIBLE
    assert any(i.evidence.get("confirmed_weekly_periods") == 26 for i in result.diagnosis_report.items)
