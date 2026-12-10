"""Build and structurally validate REFERENCE_DATASET.json (no solver execution)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent


def build_reference_dataset() -> Dict[str, Any]:
    departments = [
        {"id": "DEP_CSE", "code": "CSE", "name": "Computer Science and Engineering"},
        {"id": "DEP_ECE", "code": "ECE", "name": "Electronics and Communication Engineering"},
    ]

    academic_years = [
        {"id": "AY_CSE_Y1_S1", "department_id": "DEP_CSE", "year_number": 1, "semester": 1, "academic_term": "2026-2027 ODD"},
        {"id": "AY_CSE_Y2_S3", "department_id": "DEP_CSE", "year_number": 2, "semester": 3, "academic_term": "2026-2027 ODD"},
        {"id": "AY_CSE_Y3_S5", "department_id": "DEP_CSE", "year_number": 3, "semester": 5, "academic_term": "2026-2027 ODD"},
        {"id": "AY_CSE_Y4_S7", "department_id": "DEP_CSE", "year_number": 4, "semester": 7, "academic_term": "2026-2027 ODD"},
        {"id": "AY_ECE_Y3_S5", "department_id": "DEP_ECE", "year_number": 3, "semester": 5, "academic_term": "2026-2027 ODD"},
    ]

    section_specs = [
        # CSE Year 1 (2 sections)
        ("SEC_CSE_1A", "CSE 1A", "DEP_CSE", "AY_CSE_Y1_S1", 50, "CR_101", "Room 101 (CSE 1A)"),
        ("SEC_CSE_1B", "CSE 1B", "DEP_CSE", "AY_CSE_Y1_S1", 50, "CR_102", "Room 102 (CSE 1B)"),
        # CSE Year 2 (2 sections)
        ("SEC_CSE_2A", "CSE 2A", "DEP_CSE", "AY_CSE_Y2_S3", 50, "CR_201", "Room 201 (CSE 2A)"),
        ("SEC_CSE_2B", "CSE 2B", "DEP_CSE", "AY_CSE_Y2_S3", 50, "CR_202", "Room 202 (CSE 2B)"),
        # CSE Year 3 (4 sections -> Level 2 academic year test with ECE Year 3 = 8 sections)
        ("SEC_CSE_3A", "CSE 3A", "DEP_CSE", "AY_CSE_Y3_S5", 50, "CR_301", "Room 301 (CSE 3A)"),
        ("SEC_CSE_3B", "CSE 3B", "DEP_CSE", "AY_CSE_Y3_S5", 50, "CR_302", "Room 302 (CSE 3B)"),
        ("SEC_CSE_3C", "CSE 3C", "DEP_CSE", "AY_CSE_Y3_S5", 50, "CR_303", "Room 303 (CSE 3C)"),
        ("SEC_CSE_3D", "CSE 3D", "DEP_CSE", "AY_CSE_Y3_S5", 50, "CR_304", "Room 304 (CSE 3D)"),
        # CSE Year 4 (2 sections)
        ("SEC_CSE_4A", "CSE 4A", "DEP_CSE", "AY_CSE_Y4_S7", 50, "CR_401", "Room 401 (CSE 4A)"),
        ("SEC_CSE_4B", "CSE 4B", "DEP_CSE", "AY_CSE_Y4_S7", 50, "CR_402", "Room 402 (CSE 4B)"),
        # ECE Year 3 (4 sections -> Level 2 academic year test = 8 sections total)
        ("SEC_ECE_3A", "ECE 3A", "DEP_ECE", "AY_ECE_Y3_S5", 50, "CR_501", "Room 501 (ECE 3A)"),
        ("SEC_ECE_3B", "ECE 3B", "DEP_ECE", "AY_ECE_Y3_S5", 50, "CR_502", "Room 502 (ECE 3B)"),
        ("SEC_ECE_3C", "ECE 3C", "DEP_ECE", "AY_ECE_Y3_S5", 50, "CR_503", "Room 503 (ECE 3C)"),
        ("SEC_ECE_3D", "ECE 3D", "DEP_ECE", "AY_ECE_Y3_S5", 50, "CR_504", "Room 504 (ECE 3D)"),
    ]

    classrooms = [
        {"id": cr_id, "name": cr_name, "capacity": 60}
        for _, _, _, _, _, cr_id, cr_name in section_specs
    ]
    sections = [
        {
            "id": sid,
            "name": sname,
            "department_id": dept_id,
            "academic_year_id": ay_id,
            "student_count": cap,
            "fixed_classroom_id": cr_id,
        }
        for sid, sname, dept_id, ay_id, cap, cr_id, _ in section_specs
    ]
    batches = []
    for sid, sname, *_ in section_specs:
        batches.append({"id": f"{sid}_B1", "section_id": sid, "name": "Batch 1", "student_count": 25})
        batches.append({"id": f"{sid}_B2", "section_id": sid, "name": "Batch 2", "student_count": 25})

    laboratories = [
        {"id": "LAB_SYS_1", "name": "Systems Computing Lab 1", "lab_type": "SYSTEMS_LAB", "capacity": 35},
        {"id": "LAB_SYS_2", "name": "Systems Computing Lab 2", "lab_type": "SYSTEMS_LAB", "capacity": 35},
        {"id": "LAB_SYS_3", "name": "Systems Computing Lab 3", "lab_type": "SYSTEMS_LAB", "capacity": 35},
        {"id": "LAB_NET_1", "name": "Networks & Cloud Lab 1", "lab_type": "NETWORK_LAB", "capacity": 35},
        {"id": "LAB_NET_2", "name": "Networks & Cloud Lab 2", "lab_type": "NETWORK_LAB", "capacity": 35},
        {"id": "LAB_HW_1", "name": "Hardware & Embedded Lab 1", "lab_type": "HARDWARE_LAB", "capacity": 35},
        {"id": "LAB_HW_2", "name": "Hardware & Embedded Lab 2", "lab_type": "HARDWARE_LAB", "capacity": 35},
    ]

    subjects = [
        # Shared / Math
        {"id": "SUB_MA101", "code": "MA101", "name": "Engineering Mathematics I", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_MA201", "code": "MA201", "name": "Discrete Mathematics", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_MA301", "code": "MA301", "name": "Probability & Statistics", "subject_type": "THEORY", "required_lab_type": None},
        # CSE Y1
        {"id": "SUB_CS101", "code": "CS101", "name": "Programming in C", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS102", "code": "CS102", "name": "Digital Logic Design", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS103", "code": "CS103", "name": "Computer Organization", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS101L", "code": "CS101L", "name": "C Programming Lab", "subject_type": "PRACTICAL", "required_lab_type": "SYSTEMS_LAB"},
        {"id": "SUB_CS102L", "code": "CS102L", "name": "Digital Logic Lab", "subject_type": "PRACTICAL", "required_lab_type": "HARDWARE_LAB"},
        # CSE Y2
        {"id": "SUB_CS201", "code": "CS201", "name": "Data Structures & Algorithms", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS202", "code": "CS202", "name": "Database Management Systems", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS203", "code": "CS203", "name": "Object Oriented Programming", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS201L", "code": "CS201L", "name": "DSA Lab", "subject_type": "PRACTICAL", "required_lab_type": "SYSTEMS_LAB"},
        {"id": "SUB_CS202L", "code": "CS202L", "name": "DBMS Lab", "subject_type": "PRACTICAL", "required_lab_type": "SYSTEMS_LAB"},
        # CSE Y3
        {"id": "SUB_CS301", "code": "CS301", "name": "Operating Systems", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS302", "code": "CS302", "name": "Computer Networks", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS303", "code": "CS303", "name": "Software Engineering", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS301L", "code": "CS301L", "name": "Operating Systems Lab", "subject_type": "PRACTICAL", "required_lab_type": "SYSTEMS_LAB"},
        {"id": "SUB_CS302L", "code": "CS302L", "name": "Computer Networks Lab", "subject_type": "PRACTICAL", "required_lab_type": "NETWORK_LAB"},
        # CSE Y4
        {"id": "SUB_CS401", "code": "CS401", "name": "Machine Learning", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS402", "code": "CS402", "name": "Cloud & Distributed Systems", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS403", "code": "CS403", "name": "Compiler Design", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS404", "code": "CS404", "name": "Information Security", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_CS401L", "code": "CS401L", "name": "Machine Learning Lab", "subject_type": "PRACTICAL", "required_lab_type": "SYSTEMS_LAB"},
        {"id": "SUB_CS402L", "code": "CS402L", "name": "Cloud Systems Lab", "subject_type": "PRACTICAL", "required_lab_type": "NETWORK_LAB"},
        # ECE Y3
        {"id": "SUB_EC301", "code": "EC301", "name": "Digital Signal Processing", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_EC302", "code": "EC302", "name": "Microprocessors & Interfacing", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_EC303", "code": "EC303", "name": "VLSI Design", "subject_type": "THEORY", "required_lab_type": None},
        {"id": "SUB_EC301L", "code": "EC301L", "name": "DSP & Embedded Lab", "subject_type": "PRACTICAL", "required_lab_type": "HARDWARE_LAB"},
        {"id": "SUB_EC302L", "code": "EC302L", "name": "Microprocessors Lab", "subject_type": "PRACTICAL", "required_lab_type": "HARDWARE_LAB"},
    ]

    faculty = [
        {"id": f"FAC_CSE_{i:02d}", "name": f"Prof. CSE Faculty {i:02d}", "email": f"cse.fac{i:02d}@college.edu", "department_id": "DEP_CSE", "max_daily_periods": 4, "max_weekly_periods": 18, "min_daily_free_periods": 1}
        for i in range(1, 17)
    ] + [
        {"id": f"FAC_ECE_{i:02d}", "name": f"Prof. ECE Faculty {i:02d}", "email": f"ece.fac{i:02d}@college.edu", "department_id": "DEP_ECE", "max_daily_periods": 4, "max_weekly_periods": 18, "min_daily_free_periods": 1}
        for i in range(1, 9)
    ]

    # Deliberate cross-year and cross-department eligibility pools (2-3 eligible faculty per subject)
    elig_map = {
        "SUB_MA101": ["FAC_CSE_01", "FAC_CSE_02", "FAC_ECE_01"],
        "SUB_MA201": ["FAC_CSE_01", "FAC_CSE_02", "FAC_CSE_03"],
        "SUB_MA301": ["FAC_CSE_01", "FAC_CSE_03", "FAC_ECE_01", "FAC_ECE_02"],
        "SUB_CS101": ["FAC_CSE_04", "FAC_CSE_05"],
        "SUB_CS102": ["FAC_CSE_06", "FAC_ECE_03"],
        "SUB_CS103": ["FAC_CSE_06", "FAC_CSE_07"],
        "SUB_CS101L": ["FAC_CSE_04", "FAC_CSE_05"],
        "SUB_CS102L": ["FAC_CSE_06", "FAC_ECE_03"],
        "SUB_CS201": ["FAC_CSE_04", "FAC_CSE_08", "FAC_CSE_09"],
        "SUB_CS202": ["FAC_CSE_09", "FAC_CSE_10"],
        "SUB_CS203": ["FAC_CSE_05", "FAC_CSE_10"],
        "SUB_CS201L": ["FAC_CSE_04", "FAC_CSE_08", "FAC_CSE_09"],
        "SUB_CS202L": ["FAC_CSE_09", "FAC_CSE_10"],
        "SUB_CS301": ["FAC_CSE_07", "FAC_CSE_11", "FAC_CSE_12"],
        "SUB_CS302": ["FAC_CSE_12", "FAC_CSE_13", "FAC_ECE_04"],
        "SUB_CS303": ["FAC_CSE_08", "FAC_CSE_14"],
        "SUB_CS301L": ["FAC_CSE_07", "FAC_CSE_11", "FAC_CSE_12"],
        "SUB_CS302L": ["FAC_CSE_12", "FAC_CSE_13", "FAC_ECE_04"],
        "SUB_CS401": ["FAC_CSE_14", "FAC_CSE_15", "FAC_CSE_16"],
        "SUB_CS402": ["FAC_CSE_11", "FAC_CSE_13", "FAC_CSE_15"],
        "SUB_CS403": ["FAC_CSE_14", "FAC_CSE_16"],
        "SUB_CS404": ["FAC_CSE_15", "FAC_CSE_16"],
        "SUB_CS401L": ["FAC_CSE_14", "FAC_CSE_15", "FAC_CSE_16"],
        "SUB_CS402L": ["FAC_CSE_11", "FAC_CSE_13"],
        "SUB_EC301": ["FAC_ECE_02", "FAC_ECE_04", "FAC_ECE_05"],
        "SUB_EC302": ["FAC_ECE_03", "FAC_ECE_06", "FAC_ECE_07"],
        "SUB_EC303": ["FAC_ECE_05", "FAC_ECE_08"],
        "SUB_EC301L": ["FAC_ECE_02", "FAC_ECE_04", "FAC_ECE_05"],
        "SUB_EC302L": ["FAC_ECE_06", "FAC_ECE_07", "FAC_ECE_08"],
    }

    faculty_eligibilities = [
        {"id": f"ELIG_{fac_id}_{subj_id}", "faculty_id": fac_id, "subject_id": subj_id}
        for subj_id, facs in elig_map.items()
        for fac_id in facs
    ]

    # Sample realistic faculty unavailability blocks (2 slots per day for 4 faculty)
    faculty_availabilities = [
        {"id": "UNAVAIL_FAC_CSE_01_d0_p0", "faculty_id": "FAC_CSE_01", "day": 0, "period": 0, "is_available": False},
        {"id": "UNAVAIL_FAC_CSE_01_d0_p1", "faculty_id": "FAC_CSE_01", "day": 0, "period": 1, "is_available": False},
        {"id": "UNAVAIL_FAC_CSE_11_d4_p5", "faculty_id": "FAC_CSE_11", "day": 4, "period": 5, "is_available": False},
        {"id": "UNAVAIL_FAC_CSE_11_d4_p6", "faculty_id": "FAC_CSE_11", "day": 4, "period": 6, "is_available": False},
        {"id": "UNAVAIL_FAC_ECE_02_d2_p4", "faculty_id": "FAC_ECE_02", "day": 2, "period": 4, "is_available": False},
        {"id": "UNAVAIL_FAC_ECE_02_d2_p5", "faculty_id": "FAC_ECE_02", "day": 2, "period": 5, "is_available": False},
    ]

    # Curriculum templates per academic year: (subject_id, weekly_periods, block_size, is_practical)
    curriculum_by_ay = {
        "AY_CSE_Y1_S1": [
            ("SUB_MA101", 4, 1, False),
            ("SUB_CS101", 4, 1, False),
            ("SUB_CS102", 4, 1, False),
            ("SUB_CS103", 4, 1, False),
            ("SUB_CS101L", 2, 2, True),
            ("SUB_CS102L", 2, 2, True),
        ],
        "AY_CSE_Y2_S3": [
            ("SUB_MA201", 4, 1, False),
            ("SUB_CS201", 4, 1, False),
            ("SUB_CS202", 4, 1, False),
            ("SUB_CS203", 4, 1, False),
            ("SUB_CS201L", 2, 2, True),
            ("SUB_CS202L", 2, 2, True),
        ],
        "AY_CSE_Y3_S5": [
            ("SUB_MA301", 4, 1, False),
            ("SUB_CS301", 4, 1, False),
            ("SUB_CS302", 4, 1, False),
            ("SUB_CS303", 4, 1, False),
            ("SUB_CS301L", 2, 2, True),
            ("SUB_CS302L", 2, 2, True),
        ],
        "AY_CSE_Y4_S7": [
            ("SUB_CS401", 4, 1, False),
            ("SUB_CS402", 4, 1, False),
            ("SUB_CS403", 4, 1, False),
            ("SUB_CS404", 4, 1, False),
            ("SUB_CS401L", 2, 2, True),
            ("SUB_CS402L", 2, 2, True),
        ],
        "AY_ECE_Y3_S5": [
            ("SUB_MA301", 4, 1, False),
            ("SUB_EC301", 4, 1, False),
            ("SUB_EC302", 4, 1, False),
            ("SUB_EC303", 4, 1, False),
            ("SUB_EC301L", 2, 2, True),
            ("SUB_EC302L", 2, 2, True),
        ],
    }

    course_assignments: List[Dict[str, Any]] = []
    for sec in sections:
        sid = sec["id"]
        ay_id = sec["academic_year_id"]
        for subj_id, wk, blk, is_prac in curriculum_by_ay[ay_id]:
            if not is_prac:
                course_assignments.append({
                    "id": f"ASG_{sid}_{subj_id}",
                    "subject_id": subj_id,
                    "section_id": sid,
                    "batch_id": None,
                    "faculty_id": None,  # Automatic optimizer-driven selection
                    "weekly_periods": wk,
                    "block_size": blk,
                })
            else:
                for b_idx in (1, 2):
                    course_assignments.append({
                        "id": f"ASG_{sid}_B{b_idx}_{subj_id}",
                        "subject_id": subj_id,
                        "section_id": sid,
                        "batch_id": f"{sid}_B{b_idx}",
                        "faculty_id": None,  # Automatic optimizer-driven selection
                        "weekly_periods": wk,
                        "block_size": blk,
                    })

    constraint_configuration = {
        "id": "CONFIG_REFERENCE",
        "name": "Reference Engineering Schedule Rules",
        "time_grid": {"days": [0, 1, 2, 3, 4], "periods_per_day": 7, "break_periods": [3]},
        "weights": {
            "w_faculty_gaps": 8,
            "w_consecutive_workload": 6,
            "w_daily_workload_balance": 5,
            "w_weekly_workload_balance": 3,
            "w_subject_distribution": 7,
            "w_undesirable_slots": 2,
            "w_lab_fragmentation": 4,
            "w_section_gaps": 6,
        },
    }

    return {
        "metadata": {
            "name": "Clean Reference Dataset for Timetable Validation",
            "description": "Supports Level 1 (1 section), Level 2 (8 sections in Year 3 across CSE+ECE), and Level 3 (10 sections across CSE Years 1-4).",
            "test_levels": {
                "level_1_single_section": ["SEC_CSE_3A"],
                "level_2_single_year_8_sections": [
                    "SEC_CSE_3A", "SEC_CSE_3B", "SEC_CSE_3C", "SEC_CSE_3D",
                    "SEC_ECE_3A", "SEC_ECE_3B", "SEC_ECE_3C", "SEC_ECE_3D",
                ],
                "level_3_complete_branch_cse": [
                    "SEC_CSE_1A", "SEC_CSE_1B", "SEC_CSE_2A", "SEC_CSE_2B",
                    "SEC_CSE_3A", "SEC_CSE_3B", "SEC_CSE_3C", "SEC_CSE_3D",
                    "SEC_CSE_4A", "SEC_CSE_4B",
                ],
            },
        },
        "departments": departments,
        "academic_years": academic_years,
        "classrooms": classrooms,
        "sections": sections,
        "batches": batches,
        "laboratories": laboratories,
        "subjects": subjects,
        "faculty": faculty,
        "faculty_eligibilities": faculty_eligibilities,
        "faculty_availabilities": faculty_availabilities,
        "course_assignments": course_assignments,
        "constraint_configuration": constraint_configuration,
    }


def validate_slice(dataset: Dict[str, Any], name: str, section_ids: List[str]) -> None:
    sec_set = set(section_ids)
    asgs = [a for a in dataset["course_assignments"] if a["section_id"] in sec_set]
    subj_map = {s["id"]: s for s in dataset["subjects"]}
    elig_by_subj = defaultdict(list)
    for e in dataset["faculty_eligibilities"]:
        elig_by_subj[e["subject_id"]].append(e["faculty_id"])
    labs_by_type = Counter(l["lab_type"] for l in dataset["laboratories"])

    # Duplicate check
    dup = Counter((a["section_id"], a["batch_id"], a["subject_id"]) for a in asgs)
    dups = {k: v for k, v in dup.items() if v > 1}

    total_periods = sum(a["weekly_periods"] for a in asgs)
    practical_blocks = sum(1 for a in asgs if a["block_size"] > 1)
    lab_demand_periods = Counter()
    used_subjs = set()
    for a in asgs:
        used_subjs.add(a["subject_id"])
        s = subj_map[a["subject_id"]]
        if s["subject_type"] == "PRACTICAL":
            lab_demand_periods[s["required_lab_type"]] += a["weekly_periods"]

    # Teachable periods per week = 30; 2-period blocks fit in 4 pairs/day * 5 days = 20 block-slots/week per lab
    lab_capacity_periods = {lt: cnt * 20 * 2 for lt, cnt in labs_by_type.items()}  # 20 pairs * 2 periods = 40 periods/lab
    missing_elig = [sid for sid in used_subjs if len(elig_by_subj[sid]) == 0]

    # Faculty capacity check across all faculty
    total_fac_cap = sum(f["max_weekly_periods"] for f in dataset["faculty"])

    print(f"\n=== VALIDATION: {name} ===")
    print(f"  Sections: {len(section_ids)}")
    print(f"  Total Faculty (global pool): {len(dataset['faculty'])} (weekly cap sum = {total_fac_cap})")
    print(f"  Active Subjects: {len(used_subjs)}")
    print(f"  Course Assignments: {len(asgs)}")
    print(f"  Total Required Weekly Periods (assignment sum): {total_periods}")
    print(f"  Total Practical Blocks (2-period): {practical_blocks}")
    print(f"  Duplicate (section, batch, subject): {len(dups)}")
    print(f"  Subjects missing eligibility: {missing_elig}")
    for lt, dem in sorted(lab_demand_periods.items()):
        cap = lab_capacity_periods.get(lt, 0)
        print(f"  Lab Type {lt}: demand={dem} periods/wk, labs={labs_by_type[lt]}, capacity={cap} periods/wk")


def main() -> None:
    ds = build_reference_dataset()
    out_path = ROOT_DIR / "REFERENCE_DATASET.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(ds, f, indent=2)
    print(f"Saved {out_path}")

    all_secs = [s["id"] for s in ds["sections"]]
    validate_slice(ds, "FULL REFERENCE DATASET", all_secs)
    for lvl, secs in ds["metadata"]["test_levels"].items():
        validate_slice(ds, lvl, secs)


if __name__ == "__main__":
    main()
