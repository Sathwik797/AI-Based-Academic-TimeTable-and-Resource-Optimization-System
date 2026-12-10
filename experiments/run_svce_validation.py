"""Phase D3 & D4: SVCE I-II CSE Level 1 & Level 2 Timetable Generation & Independent Validation."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List

from optimizer.engine import SolverStatus, TimetableOptimizer
from optimizer.evaluator import ScheduleEvaluator
from optimizer.models import (
    Batch,
    CourseAssignment,
    Department,
    Faculty,
    FacultyEligibility,
    Laboratory,
    Section,
    SoftConstraintWeights,
    Subject,
    SubjectType,
    TimeGridConfig,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DATASET_PATH = ROOT_DIR / "INSTITUTION_REFERENCE_DATASET.json"
RESULTS_DIR = ROOT_DIR / "experiments" / "results"
VALIDATION_DB_PATH = RESULTS_DIR / "svce_validation.db"

# Exact section-wise allocations extracted from the SVCE I-II CSE PDF
SECTION_CURRICULA: Dict[str, Dict[str, Any]] = {
    "SEC_CSE_A": {
        "DEVC": ("FAC_K_SIVA_KUMAR", 6),
        "DS": ("FAC_M_VIKRAM", 4),
        "CHE": ("FAC_T_CHANDRAIAH", 4),
        "BEEE": (("FAC_P_SURESH", "FAC_M_BALA_MURALI"), 4),
        "CE": ("FAC_T_MURARI", 3),
        "DS_LAB": ("FAC_M_VIKRAM", 3),
        "EEEWS": (("FAC_P_SURESH", "FAC_M_BALA_MURALI"), 3),
        "CHE_LAB": ("FAC_T_CHANDRAIAH", 4),
        "CE_LAB": ("FAC_T_MURARI", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
    "SEC_CSE_B": {
        "DEVC": ("FAC_S_SUDHAKAR_REDDY", 6),
        "DS": ("FAC_M_VIKRAM", 4),
        "CHE": ("FAC_K_ROJA", 4),
        "BEEE": (("FAC_N_M_GIRISH_KUMAR", "FAC_M_BALA_MURALI"), 4),
        "CE": ("FAC_M_KALYAN_KUMAR", 3),
        "DS_LAB": ("FAC_M_VIKRAM", 3),
        "EEEWS": (("FAC_N_M_GIRISH_KUMAR", "FAC_M_BALA_MURALI"), 3),
        "CHE_LAB": ("FAC_K_ROJA", 4),
        "CE_LAB": ("FAC_M_KALYAN_KUMAR", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
    "SEC_CSE_C": {
        "DEVC": ("FAC_M_NAGAMUNI", 6),
        "DS": ("FAC_R_SURESH", 4),
        "CHE": ("FAC_M_ASWINI", 4),
        "BEEE": (("FAC_G_DILLI_BABU", "FAC_S_MOHAN_RAO"), 4),
        "CE": ("FAC_T_YUGANDHAR", 3),
        "DS_LAB": ("FAC_R_SURESH", 3),
        "EEEWS": (("FAC_G_DILLI_BABU", "FAC_S_MOHAN_RAO"), 3),
        "CHE_LAB": ("FAC_M_ASWINI", 4),
        "CE_LAB": ("FAC_T_YUGANDHAR", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
    "SEC_CSE_D": {
        "DEVC": ("FAC_P_MANINAGA_KUMAR", 6),
        "DS": ("FAC_R_SURESH", 4),
        "CHE": ("FAC_A_VARA_PRASAD", 4),
        "BEEE": (("FAC_M_JYOTHSNA_DEVI", "FAC_P_SREENIVASULU"), 4),
        "CE": ("FAC_K_NAGARJUNA", 3),
        "DS_LAB": ("FAC_R_SURESH", 3),
        "EEEWS": (("FAC_M_JYOTHSNA_DEVI", "FAC_P_SREENIVASULU"), 3),
        "CHE_LAB": ("FAC_A_VARA_PRASAD", 4),
        "CE_LAB": ("FAC_K_NAGARJUNA", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
    "SEC_CSE_E": {
        "DEVC": ("FAC_A_THRIVENI", 6),
        "DS": ("FAC_D_SHAHIN", 4),
        "CHE": ("FAC_P_RAVI_KUMAR", 3),
        "BEEE": (("FAC_P_SUNEETHA", "FAC_P_SREENIVASULU"), 4),
        "CE": ("FAC_C_NAGENDRA_REDDY", 3),
        "DS_LAB": ("FAC_D_SHAHIN", 3),
        "EEEWS": (("FAC_P_SUNEETHA", "FAC_P_SREENIVASULU"), 3),
        "CHE_LAB": ("FAC_P_RAVI_KUMAR", 4),
        "CE_LAB": ("FAC_C_NAGENDRA_REDDY", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 3,
        "LIB": 1,
    },
    "SEC_CSE_F": {
        "DEVC": ("FAC_T_RAMANJANEYULU", 6),
        "DS": ("FAC_D_SHAHIN", 4),
        "CHE": ("FAC_K_ROJA", 4),
        "BEEE": (("FAC_R_SIREESHA", "FAC_M_KALPANA"), 4),
        "CE": ("FAC_M_KALYAN_KUMAR", 3),
        "DS_LAB": ("FAC_D_SHAHIN", 3),
        "EEEWS": (("FAC_R_SIREESHA", "FAC_M_KALPANA"), 3),
        "CHE_LAB": ("FAC_K_ROJA", 4),
        "CE_LAB": ("FAC_M_KALYAN_KUMAR", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
    "SEC_CSE_G": {
        "DEVC": ("FAC_S_BALAKRISHNA", 6),
        "DS": ("FAC_G_SANDEEP_REDDY", 4),
        "CHE": ("FAC_T_ANKAIAH", 4),
        "BEEE": (("FAC_P_V_VARAPRASAD", "FAC_M_KALPANA"), 4),
        "CE": ("FAC_B_PRAVEEN", 3),
        "DS_LAB": ("FAC_G_SANDEEP_REDDY", 3),
        "EEEWS": (("FAC_P_V_VARAPRASAD", "FAC_M_KALPANA"), 3),
        "CHE_LAB": ("FAC_T_ANKAIAH", 4),
        "CE_LAB": ("FAC_B_PRAVEEN", 4),
        "NSS": ("FAC_T_SUJAN_KUMAR", 2),
        "DA": 2,
        "LIB": 1,
    },
}


def _build_svce_inputs(raw: Dict[str, Any], section_ids: List[str]) -> Dict[str, Any]:
    tg = raw["time_grid"]
    time_config = TimeGridConfig(
        days=tg["days"],
        periods_per_day=tg["periods_per_day"],
        break_periods=set(tg["break_periods"]),
    )
    departments = [Department(id=raw["department"]["id"], code=raw["department"]["code"], name=raw["department"]["name"])]

    sec_set = set(section_ids)
    sections = [
        Section(
            id=s["id"],
            department_id=s["department_id"],
            name=s["name"],
            fixed_classroom_id=s["fixed_classroom_id"],
            student_count=None,  # Not provided in PDF -> PENDING H7/H8 capacity check
        )
        for s in raw["sections"]
        if s["id"] in sec_set
    ]
    batches = [
        Batch(id=b["id"], section_id=b["section_id"], name=b["name"], student_count=None)
        for b in raw["batches"]
        if b["section_id"] in sec_set
    ]

    # Lab room allocation removed per scope correction: laboratories=[] and allocate_lab_rooms=False
    laboratories: List[Laboratory] = []

    subjects = [
        Subject(
            id=s["id"],
            code=s["code"],
            name=s["name"],
            subject_type=SubjectType(s["subject_type"]),
            required_lab_type=s["required_lab_type"],
        )
        for s in raw["subjects"]
    ] + [
        Subject(id="SUB_DA", code="DA", name="DA (No-Faculty Section Reservation)", subject_type=SubjectType.THEORY),
        Subject(id="SUB_LIB", code="LIB", name="LIB (No-Faculty Section Reservation)", subject_type=SubjectType.THEORY),
    ]

    wcfg = raw["workload_config"]
    faculty = [
        Faculty(
            id=f["id"],
            name=f["name"],
            department_id="DEP_CSE",
            max_daily_periods=wcfg["max_daily_periods"],
            max_weekly_periods=wcfg["max_weekly_periods"],
            min_daily_free_periods=wcfg["min_daily_free_periods"],
        )
        for f in raw["faculty"]
    ]

    elig_map: Dict[str, set[str]] = defaultdict(set)
    assignments: List[CourseAssignment] = []

    for sec_id in section_ids:
        cur = SECTION_CURRICULA[sec_id]
        # Theory
        for key, sub_id in [
            ("DEVC", "SUB_MA23ABS201"),
            ("DS", "SUB_CS23AES201"),
            ("CHE", "SUB_CH23ABS101"),
            ("CE", "SUB_EG23AHS101"),
        ]:
            fac_id, wk = cur[key]
            elig_map[fac_id].add(sub_id)
            assignments.append(CourseAssignment(f"ASG_{sec_id}_{key}", sub_id, sec_id, None, faculty_id=fac_id, weekly_periods=wk, block_size=1))

        # Co-taught BEEE
        beee_team, beee_wk = cur["BEEE"]
        for fid in beee_team:
            elig_map[fid].add("SUB_EE23AES101")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_BEEE", "SUB_EE23AES101", sec_id, None, weekly_periods=beee_wk, block_size=1, co_faculty_ids=beee_team))

        # NSS (2h block)
        nss_fac, nss_wk = cur["NSS"]
        elig_map[nss_fac].add("SUB_CH23ABS106")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_NSS", "SUB_CH23ABS106", sec_id, None, faculty_id=nss_fac, weekly_periods=nss_wk, block_size=2))

        # 3h Practicals: DS LAB + co-taught EEEWS
        ds_lab_fac, ds_lab_wk = cur["DS_LAB"]
        elig_map[ds_lab_fac].add("SUB_CS23AES202")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_DS_LAB", "SUB_CS23AES202", sec_id, None, faculty_id=ds_lab_fac, weekly_periods=ds_lab_wk, block_size=3))

        eeews_team, eeews_wk = cur["EEEWS"]
        for fid in eeews_team:
            elig_map[fid].add("SUB_EE23AES102")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_EEEWS", "SUB_EE23AES102", sec_id, None, weekly_periods=eeews_wk, block_size=3, co_faculty_ids=eeews_team))

        # 2x2h Split-Batch Practicals: CHE LAB (B1) + CE LAB (B2)
        che_lab_fac, che_lab_wk = cur["CHE_LAB"]
        elig_map[che_lab_fac].add("SUB_CH23ABS102")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_CHE_LAB", "SUB_CH23ABS102", sec_id, f"{sec_id}_B1", faculty_id=che_lab_fac, weekly_periods=che_lab_wk, block_size=2))

        ce_lab_fac, ce_lab_wk = cur["CE_LAB"]
        elig_map[ce_lab_fac].add("SUB_EG23AHS102")
        assignments.append(CourseAssignment(f"ASG_{sec_id}_CE_LAB", "SUB_EG23AHS102", sec_id, f"{sec_id}_B2", faculty_id=ce_lab_fac, weekly_periods=ce_lab_wk, block_size=2))

        # No-faculty reservations: DA and LIB
        assignments.append(CourseAssignment(f"ASG_{sec_id}_DA", "SUB_DA", sec_id, None, weekly_periods=cur["DA"], block_size=1, requires_faculty=False))
        assignments.append(CourseAssignment(f"ASG_{sec_id}_LIB", "SUB_LIB", sec_id, None, weekly_periods=cur["LIB"], block_size=1, requires_faculty=False))

    faculty_eligibility = {fid: FacultyEligibility(fid, subs) for fid, subs in elig_map.items()}

    return {
        "time_config": time_config,
        "departments": departments,
        "sections": sections,
        "batches": batches,
        "laboratories": laboratories,
        "subjects": subjects,
        "faculty": faculty,
        "faculty_eligibility": faculty_eligibility,
        "faculty_availability": {},
        "assignments": assignments,
    }


def _persist_to_sqlite(level_name: str, res_dict: Dict[str, Any]) -> None:
    conn = sqlite3.connect(VALIDATION_DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS validation_runs (
            level TEXT PRIMARY KEY,
            status TEXT,
            solve_time_seconds REAL,
            scheduled_count INTEGER,
            expected_count INTEGER,
            hard_violations_count INTEGER,
            capacity_validation_status TEXT,
            total_weighted_penalty INTEGER,
            result_json TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS validation_slots (
            level TEXT,
            session_id TEXT,
            section_id TEXT,
            subject_id TEXT,
            faculty_ids TEXT,
            day INTEGER,
            start_period INTEGER,
            duration INTEGER,
            classroom_id TEXT,
            lab_id TEXT,
            batch_id TEXT
        )
        """
    )
    cur.execute("DELETE FROM validation_slots WHERE level = ?", (level_name,))
    cur.execute(
        """
        INSERT OR REPLACE INTO validation_runs
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            level_name,
            res_dict["status"],
            res_dict["solve_time_seconds"],
            res_dict["scheduled_count"],
            res_dict["expected_sessions"],
            res_dict["validation"]["hard_violations_count"],
            res_dict["validation"]["capacity_validation_status"],
            res_dict["soft_metrics"]["total_weighted_penalty"],
            json.dumps(res_dict),
        ),
    )
    for slot in res_dict["schedule"]:
        cur.execute(
            "INSERT INTO validation_slots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                level_name,
                slot["session_id"],
                slot["section_id"],
                slot["subject_id"],
                ",".join(slot["faculty_ids"]),
                slot["day"],
                slot["start_period"],
                slot["duration"],
                slot["classroom_id"],
                slot["lab_id"],
                slot["batch_id"],
            ),
        )
    conn.commit()
    conn.close()


def _run_level(raw: Dict[str, Any], level_name: str, section_ids: List[str], out_json: Path, time_limit: float) -> Dict[str, Any]:
    inp = _build_svce_inputs(raw, section_ids)
    weights = SoftConstraintWeights()
    opt = TimetableOptimizer(
        time_config=inp["time_config"],
        departments=inp["departments"],
        sections=inp["sections"],
        laboratories=inp["laboratories"],
        subjects=inp["subjects"],
        faculty=inp["faculty"],
        faculty_eligibility=inp["faculty_eligibility"],
        faculty_availability=inp["faculty_availability"],
        assignments=inp["assignments"],
        weights=weights,
        batches=inp["batches"],
        allocate_lab_rooms=False,
    )
    sessions = opt.preprocessor.generate_sessions()
    res = opt.solve(time_limit_seconds=time_limit, num_workers=4, random_seed=42)

    vr = res.validation_report
    eval_res = ScheduleEvaluator(inp["time_config"], sessions, weights=weights).evaluate(res.schedule) if res.schedule else None

    schedule_out = [
        {
            "session_id": s.session_id,
            "assignment_id": s.assignment_id,
            "subject_id": s.subject_id,
            "section_id": s.section_id,
            "batch_id": s.batch_id,
            "faculty_id": s.faculty_id,
            "faculty_ids": list(s.faculty_ids),
            "day": s.day,
            "start_period": s.start_period,
            "duration": s.duration,
            "periods": s.periods,
            "subject_type": s.subject_type.value,
            "classroom_id": s.classroom_id,
            "lab_id": s.lab_id,
        }
        for s in res.schedule
    ]

    summary = {
        "level": level_name,
        "status": res.status.value,
        "solve_time_seconds": round(res.solve_time_seconds, 4),
        "first_feasible_time_seconds": round(res.first_feasible_time_seconds, 4) if res.first_feasible_time_seconds is not None else None,
        "objective_value": res.objective_value,
        "expected_sessions": len(sessions),
        "scheduled_count": len(res.schedule),
        "unscheduled_count": res.unscheduled_count,
        "completeness_pct": round((len(res.schedule) / len(sessions) * 100.0) if sessions else 0.0, 2),
        "validation": asdict(vr) if vr else None,
        "soft_metrics": asdict(eval_res) if eval_res else None,
        "diagnosis": (
            {
                "summary": res.diagnosis_report.summary,
                "is_proven_infeasible": res.diagnosis_report.is_proven_infeasible,
                "items": [
                    {
                        "category": it.category.value,
                        "explanation": getattr(it, "explanation", str(it)),
                        "details": getattr(it, "details", {}),
                    }
                    for it in res.diagnosis_report.items
                ],
            }
            if res.diagnosis_report
            else None
        ),
        "schedule": schedule_out,
    }

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    if vr and eval_res:
        _persist_to_sqlite(level_name, summary)
    return summary


def main() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    raw = json.loads(DATASET_PATH.read_text(encoding="utf-8"))

    print("=== PHASE D3: LEVEL 1 (CSE-A) ===", flush=True)
    l1 = _run_level(raw, "level_1_cse_a", ["SEC_CSE_A"], RESULTS_DIR / "svce_level1_cse_a.json", time_limit=30.0)
    print(
        f"Level 1 -> status={l1['status']} time={l1['solve_time_seconds']}s "
        f"scheduled={l1['scheduled_count']}/{l1['expected_sessions']} ({l1['completeness_pct']}%) "
        f"hard_viol={l1['validation']['hard_violations_count'] if l1['validation'] else None} "
        f"cap_status={l1['validation']['capacity_validation_status'] if l1['validation'] else None} "
        f"soft_penalty={l1['soft_metrics']['total_weighted_penalty'] if l1['soft_metrics'] else None}",
        flush=True,
    )

    if not l1["validation"] or not l1["validation"]["is_valid"] or l1["completeness_pct"] < 100.0:
        print("Level 1 did NOT pass! Stopping before Level 2.", flush=True)
        return

    print("\n=== PHASE D4: LEVEL 2 (CSE-A through CSE-G Joint Run) ===", flush=True)
    all_secs = ["SEC_CSE_A", "SEC_CSE_B", "SEC_CSE_C", "SEC_CSE_D", "SEC_CSE_E", "SEC_CSE_F", "SEC_CSE_G"]
    l2 = _run_level(raw, "level_2_cse_a_to_g", all_secs, RESULTS_DIR / "svce_level2_all_sections.json", time_limit=60.0)
    print(
        f"Level 2 -> status={l2['status']} time={l2['solve_time_seconds']}s "
        f"scheduled={l2['scheduled_count']}/{l2['expected_sessions']} ({l2['completeness_pct']}%) "
        f"hard_viol={l2['validation']['hard_violations_count'] if l2['validation'] else None} "
        f"cap_status={l2['validation']['capacity_validation_status'] if l2['validation'] else None} "
        f"soft_penalty={l2['soft_metrics']['total_weighted_penalty'] if l2['soft_metrics'] else None}",
        flush=True,
    )
    if l2.get("diagnosis"):
        print("Level 2 Diagnosis:", l2["diagnosis"]["summary"], flush=True)
        for it in l2["diagnosis"]["items"][:10]:
            print("  -", it["category"], ":", it["explanation"], flush=True)


if __name__ == "__main__":
    main()
