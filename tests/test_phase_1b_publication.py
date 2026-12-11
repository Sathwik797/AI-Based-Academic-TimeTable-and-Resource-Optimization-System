"""Targeted section-level confirmation/replacement tests; isolated databases only."""
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from backend.adapter import DatabaseAdapter
from backend.models import (TimetableModel, TimetableEntryModel, SectionModel, ClassroomModel,
                            CourseAssignmentModel)
from backend.services.generator_service import GeneratorService
from test_phase_1a_workload import college, timetable, generate, add_demand, GRID_JSON


def active(db):
    result = {}
    for tt in db.query(TimetableModel).filter_by(is_published=True, academic_term="TERM"):
        for section in DatabaseAdapter.timetable_section_ids(tt):
            assert section not in result, f"Duplicate confirmation for {section}"
            result[section] = tt
    return result


def entries(tt, section):
    return sorted((e.assignment_id,e.session_id,e.faculty_id,e.day,e.start_period,e.duration,
                   e.classroom_id,e.laboratory_id,e.faculty_ids_json,e.snapshot_json)
                  for e in tt.entries if e.assignment.section_id == section)


def combined(client, **extra):
    return client.post("/api/v1/timetable/generate", json={
        "academic_term":"TERM", "academic_year_id":"Y1", "time_grid":GRID_JSON,
        "allocate_lab_rooms":False,"time_limit_seconds":3, **extra})


def confirm(client, identity):
    return client.post(f"/api/v1/timetable/{identity}/publish", params={"confirm_regenerate":True})


def test_legacy_combined_to_single_preserves_unaffected_and_history(college):
    sessions, client = college
    with sessions() as db:
        timetable(db,"LEGACY",{"S1":[(0,0,3)],"S2":[(0,4,1)]},combined_year="Y1")
        timetable(db,"EXTERNAL",{"S3":[(1,0,3)]})
        untouched = entries(db.get(TimetableModel,"LEGACY"),"S2")
        history = entries(db.get(TimetableModel,"LEGACY"),"S1")
        inputs = DatabaseAdapter.load_optimizer_inputs(db,"CFG","TERM",academic_year_id="Y1",
                    section_ids=["S1"],include_external_commitments=True)
        assert inputs["external_faculty_blocks"]["F"] == {(0,4),(1,0),(1,1),(1,2)}
    draft = generate(client,"S1",publish=False)
    assert draft.status_code == 200, draft.text
    with sessions() as db:
        assert db.get(TimetableModel,"LEGACY").is_published
        assert entries(db.get(TimetableModel,"LEGACY"),"S2") == untouched
    assert confirm(client,draft.json()["timetable_id"]).status_code == 200
    with sessions() as db:
        owners = active(db)
        assert set(owners) == {"S1","S2","S3"}
        assert entries(owners["S2"],"S2") == untouched
        assert owners["S3"].id == "EXTERNAL"
        assert entries(db.get(TimetableModel,"LEGACY"),"S1") == history
        assert entries(db.get(TimetableModel,"LEGACY"),"S2") == untouched
        assert not db.get(TimetableModel,"LEGACY").is_published


def test_individuals_to_combined_then_back_to_individual(college):
    sessions, client = college
    with sessions() as db:
        timetable(db,"OLD1",{"S1":[(0,0,1)]})
        timetable(db,"OLD2",{"S2":[(0,1,1)]})
        timetable(db,"OTHER",{"S3":[(1,0,3)]})
    draft = combined(client,publish=False)
    assert draft.status_code == 200, draft.text
    with sessions() as db:
        assert {t.id for t in active(db).values()} == {"OLD1","OLD2","OTHER"}
    published = confirm(client,draft.json()["timetable_id"])
    assert published.status_code == 200, published.text
    assert len(published.json()["confirmed_timetable_ids"]) == 2
    with sessions() as db:
        owners = active(db)
        assert set(owners) == {"S1","S2","S3"}
        assert owners["S1"].run_id == owners["S2"].run_id == draft.json()["run_id"]
        preserved_id = owners["S2"].id
        preserved = entries(owners["S2"],"S2")
        assert not db.get(TimetableModel,"OLD1").is_published
        assert not db.get(TimetableModel,"OLD2").is_published
    regenerated = generate(client,"S1",confirm_regenerate=True)
    assert regenerated.status_code == 200, regenerated.text
    with sessions() as db:
        owners = active(db)
        assert owners["S2"].id == preserved_id
        assert entries(owners["S2"],"S2") == preserved
        assert owners["S3"].id == "OTHER"
    # Older combined candidates cannot reactivate historical section snapshots.
    assert confirm(client,draft.json()["timetable_id"]).status_code == 409


def test_reconfirm_combined_does_not_duplicate_active_rows(college):
    sessions, client = college
    with sessions() as db:
        add_demand(db,"S1",1)
    response = combined(client,publish=False)
    assert response.status_code == 200
    identity = response.json()["timetable_id"]
    first = confirm(client,identity)
    assert first.status_code == 200, first.text
    second = confirm(client,identity)
    assert second.status_code == 200, second.text
    assert first.json()["confirmed_timetable_ids"] == second.json()["confirmed_timetable_ids"]
    with sessions() as db:
        assert set(active(db)) == {"S1","S2"}  # S2 has no assigned sessions.
        assert db.query(TimetableModel).filter_by(is_published=True).count() == 2


def test_combined_scope_frozen_before_new_section_is_added(college):
    sessions, client = college
    with sessions() as db:
        add_demand(db,"S1",1)
    response = combined(client,publish=False)
    assert response.status_code == 200
    with sessions() as db:
        db.add(ClassroomModel(id="R5",name="Room 5",capacity=60))
        db.add(SectionModel(id="S5",name="New section",department_id="D1",academic_year_id="Y1",
                            student_count=40,fixed_classroom_id="R5"))
        db.commit()
        timetable(db,"LATER",{"S5":[(5,0,1)]})
    assert confirm(client,response.json()["timetable_id"]).status_code == 200
    with sessions() as db:
        owners = active(db)
        assert set(owners) == {"S1","S2","S5"}
        assert owners["S5"].id == "LATER"


@pytest.mark.parametrize("failure", ["collision","workload"])
def test_failed_combined_confirmation_preserves_individuals(college,failure):
    sessions, client = college
    with sessions() as db:
        timetable(db,"OLD1",{"S1":[(0,0,1)]})
        timetable(db,"OLD2",{"S2":[(0,1,1)]})
    response = combined(client,publish=False)
    assert response.status_code == 200
    identity = response.json()["timetable_id"]
    with sessions() as db:
        if failure == "collision":
            e = db.query(TimetableEntryModel).filter_by(timetable_id=identity).first()
            timetable(db,"OTHER",{"S3":[(e.day,e.start_period,1)]})
        else:
            occupied = {(e.day,p) for e in db.get(TimetableModel,identity).entries
                        for p in range(e.start_period,e.start_period+e.duration)}
            available = [(d,p) for d in range(6)
                         for p in [p for p in (0,1,2,4,5,6) if (d,p) not in occupied][:5]]
            timetable(db,"OTHER",{"S3":[(d,p,1) for d,p in available[:29]]})
    failed = confirm(client,identity)
    assert failed.status_code == 409, failed.text
    assert ("H4" if failure=="collision" else "H-WORKLOAD-WEEK") in failed.text
    with sessions() as db:
        owners = active(db)
        assert owners["S1"].id == "OLD1" and owners["S2"].id == "OLD2"
        assert not db.get(TimetableModel,identity).is_published


def test_failure_during_replacement_rolls_back_all_publication_changes(college,monkeypatch):
    sessions, client = college
    with sessions() as db:
        timetable(db,"OLD1",{"S1":[(0,0,1)]})
        timetable(db,"OLD2",{"S2":[(0,1,1)]})
    response = combined(client,publish=False)
    identity = response.json()["timetable_id"]
    original = GeneratorService._confirm_section_copy
    def fail_after_copy(db,source,section):
        original(db,source,section)
        db.flush()
        raise HTTPException(409,"Injected failure during replacement")
    monkeypatch.setattr(GeneratorService,"_confirm_section_copy",staticmethod(fail_after_copy))
    assert confirm(client,identity).status_code == 409
    with sessions() as db:
        assert {t.id for t in active(db).values()} == {"OLD1","OLD2"}
        assert db.query(TimetableModel).count() == 3  # two originals plus draft; no leaked copy


def test_concurrent_confirmations_have_one_active_owner(college):
    sessions, client = college
    with sessions() as db:
        add_demand(db,"S1",1)
    candidates = [generate(client,"S1",publish=False).json()["timetable_id"] for _ in range(2)]
    def publish(identity):
        with sessions() as db:
            try:
                GeneratorService.publish_timetable(db,identity)
                return 200
            except HTTPException as exc:
                return exc.status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(publish,candidates))
    assert sorted(outcomes) == [200,409]
    with sessions() as db:
        assert set(active(db)) == {"S1"}
        assert db.query(TimetableModel).filter_by(is_published=True).count() == 1


def test_adapter_persistence_cannot_bypass_confirmation(college):
    sessions, _ = college
    with sessions() as db:
        timetable(db,"OLD",{"S1":[(0,0,1)]})
        with pytest.raises(ValueError, match="validated section-level confirmation"):
            DatabaseAdapter.save_timetable(db,"RUN_OLD","TERM",[],publish=True)
        draft = DatabaseAdapter.save_timetable(db,"RUN_OLD","TERM",[],section_id="S1")
        assert not draft.is_published
        assert db.get(TimetableModel,"OLD").is_published


def test_api_views_include_every_confirmed_section_after_combined_generation(college):
    sessions, client = college
    with sessions() as db:
        timetable(db,"OLD1",{"S1":[(0,0,1)]})
        timetable(db,"OLD2",{"S2":[(0,1,1)]})
    response = combined(client,confirm_regenerate=True)
    assert response.status_code == 200, response.text
    for sec in ("S1","S2"):
        view = client.get(f"/api/v1/timetable/section/{sec}",params={"academic_term":"TERM"})
        assert view.status_code == 200
        assert len(view.json()["cells"]) == 1
    faculty = client.get("/api/v1/timetable/faculty/F",params={"academic_term":"TERM"}).json()
    assert {cell["section_id"] for cell in faculty["cells"]} == {"S1","S2"}
