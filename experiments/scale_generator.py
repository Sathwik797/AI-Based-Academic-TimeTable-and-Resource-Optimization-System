"""
Deterministic Synthetic College Dataset Generator for Scalability,
Optimization Quality, Stress Testing, and Infeasibility Diagnosis Experiments.

All datasets are synthetic experimental configurations (not real institutional data).
"""
import json
import os
import random
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Set, Tuple

from optimizer.models import (
    Batch,
    Classroom,
    CourseAssignment,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)


SCALE_CONFIGS = {
    "small_2s_10f": {
        "label": "Small",
        "num_depts": 2,
        "num_sections": 2,
        "num_faculty": 10,
        "num_sys_labs": 1,
        "num_hw_labs": 1,
        "external_block_ratio": 0.05,
    },
    "medium_8s_25f": {
        "label": "Medium",
        "num_depts": 3,
        "num_sections": 8,
        "num_faculty": 25,
        "num_sys_labs": 2,
        "num_hw_labs": 2,
        "external_block_ratio": 0.05,
    },
    "large_20s_60f": {
        "label": "Large",
        "num_depts": 4,
        "num_sections": 20,
        "num_faculty": 60,
        "num_sys_labs": 4,
        "num_hw_labs": 4,
        "external_block_ratio": 0.05,
    },
    "xlarge_40s_100f": {
        "label": "Extra Large",
        "num_depts": 5,
        "num_sections": 40,
        "num_faculty": 100,
        "num_sys_labs": 8,
        "num_hw_labs": 8,
        "external_block_ratio": 0.05,
    },
}


def generate_experimental_dataset(
    scale_key: str,
    seed: int = 42,
    override_sys_labs: Optional[int] = None,
    override_hw_labs: Optional[int] = None,
    eligibility_pool_size: int = 3,
    external_block_ratio: Optional[float] = None,
    max_weekly_periods: int = 18,
    max_daily_periods: int = 4,
    min_daily_free_periods: int = 1,
) -> Dict[str, Any]:
    """
    Generates a deterministic synthetic college dataset with:
    - Multiple departments and academic years (Year 2 & Year 3)
    - Fixed 1-to-1 section classrooms (60 capacity)
    - Parallel practical batches (B1, B2 of 30 students each)
    - Common cross-branch subjects (Mathematics, Python Programming)
    - Optimizer-driven faculty selection (faculty_id=None)
    - Availability restrictions, daily/weekly workload limits, >=1 free period/day
    - Shared labs (SYSTEMS_LAB, HARDWARE_LAB) with 2-hour consecutive practicals
    - External cross-branch commitments (faculty & lab blocked slots)
    """
    rng = random.Random(seed)
    cfg = SCALE_CONFIGS[scale_key]

    num_depts = cfg["num_depts"]
    num_sections = cfg["num_sections"]
    num_faculty = cfg["num_faculty"]
    num_sys_labs = override_sys_labs if override_sys_labs is not None else cfg["num_sys_labs"]
    num_hw_labs = override_hw_labs if override_hw_labs is not None else cfg["num_hw_labs"]
    ext_ratio = external_block_ratio if external_block_ratio is not None else cfg["external_block_ratio"]

    # 5 working days (Mon-Fri), 7 periods/day (0..6), Lunch Break at Period 3
    time_config = TimeGridConfig(days=[0, 1, 2, 3, 4], periods_per_day=7, break_periods={3})
    non_break = [0, 1, 2, 4, 5, 6]

    dept_codes = ["CSE", "ECE", "IT", "EEE", "MECH"]
    departments = [
        Department(id=f"DEP_{dept_codes[i]}", name=f"Department of {dept_codes[i]}", code=dept_codes[i])
        for i in range(num_depts)
    ]

    # Classrooms & Sections & Batches
    classrooms: List[Classroom] = []
    sections: List[Section] = []
    batches: List[Batch] = []

    for i in range(num_sections):
        dept = departments[i % num_depts]
        year_num = 2 if (i // num_depts) % 2 == 0 else 3
        cr_id = f"CR_{i+1:03d}"
        sec_id = f"SEC_{dept.code}_{year_num}_{i+1:02d}"
        classrooms.append(Classroom(id=cr_id, name=f"Room {100 + i + 1}", capacity=60))
        sections.append(
            Section(
                id=sec_id,
                department_id=dept.id,
                name=f"{dept.code} Y{year_num}-{i+1}",
                fixed_classroom_id=cr_id,
                student_count=60,
            )
        )
        batches.append(Batch(id=f"{sec_id}_B1", section_id=sec_id, name="Batch 1", student_count=30))
        batches.append(Batch(id=f"{sec_id}_B2", section_id=sec_id, name="Batch 2", student_count=30))

    # Shared Laboratories (capacity 35 -> fits 30-student batches, forces batching!)
    laboratories: List[Laboratory] = []
    for i in range(num_sys_labs):
        laboratories.append(Laboratory(id=f"LAB_SYS_{i+1}", name=f"Systems Lab {i+1}", lab_type="SYSTEMS_LAB", capacity=35))
    for i in range(num_hw_labs):
        laboratories.append(Laboratory(id=f"LAB_HW_{i+1}", name=f"Hardware Lab {i+1}", lab_type="HARDWARE_LAB", capacity=35))

    # Subjects (Common + Core Theory + Practicals)
    subjects = [
        Subject(id="SUB_MATH", code="MA301", name="Engineering Mathematics", subject_type=SubjectType.THEORY),
        Subject(id="SUB_PY", code="CS301", name="Python Programming", subject_type=SubjectType.THEORY),
        Subject(id="SUB_CORE1", code="CR301", name="Core Engineering I", subject_type=SubjectType.THEORY),
        Subject(id="SUB_CORE2", code="CR302", name="Core Engineering II", subject_type=SubjectType.THEORY),
        Subject(id="SUB_SYS_LAB", code="CS301L", name="Systems Programming Lab", subject_type=SubjectType.PRACTICAL, required_lab_type="SYSTEMS_LAB"),
        Subject(id="SUB_HW_LAB", code="EC301L", name="Hardware & Circuits Lab", subject_type=SubjectType.PRACTICAL, required_lab_type="HARDWARE_LAB"),
    ]

    # Faculty (Global pool across departments)
    faculty_list: List[Faculty] = []
    for i in range(num_faculty):
        dept = departments[i % num_depts]
        faculty_list.append(
            Faculty(
                id=f"FAC_{i+1:03d}",
                name=f"Prof. Faculty-{i+1:03d}",
                department_id=dept.id,
                max_daily_periods=max_daily_periods,
                max_weekly_periods=max_weekly_periods,
                min_daily_free_periods=min_daily_free_periods,
            )
        )

    # Faculty Eligibility: ensure each subject has a healthy pool scaled by num_faculty
    eligibility: Dict[str, FacultyEligibility] = {
        f.id: FacultyEligibility(faculty_id=f.id, eligible_subject_ids=set())
        for f in faculty_list
    }
    target_pool = max(1, min(num_faculty, (num_sections * eligibility_pool_size) // 4 + 1))
    for sub_idx, sub in enumerate(subjects):
        # Round-robin deterministic assignment so every faculty gets >=1 subject and every subject gets target_pool faculty
        for k in range(max(target_pool, num_faculty // len(subjects) + 1)):
            fac = faculty_list[(sub_idx * 3 + k) % num_faculty]
            eligibility[fac.id].eligible_subject_ids.add(sub.id)
    # Guarantee every faculty has at least 1 subject
    for i, f in enumerate(faculty_list):
        if not eligibility[f.id].eligible_subject_ids:
            eligibility[f.id].eligible_subject_ids.add(subjects[i % len(subjects)].id)

    # Faculty Availability + External Cross-Branch Faculty Commitments
    availability: Dict[str, FacultyAvailability] = {}
    all_slots = [(d, p) for d in time_config.days for p in non_break]
    for f in faculty_list:
        unavail: Set[Tuple[int, int]] = set()
        # 2 personal unavailable slots per week
        for slot in rng.sample(all_slots, k=min(2, len(all_slots))):
            unavail.add(slot)
        # External cross-branch commitments on a subset of faculty
        if ext_ratio > 0 and rng.random() < 0.4:
            ext_count = max(1, int(len(all_slots) * ext_ratio))
            for slot in rng.sample(all_slots, k=min(ext_count, len(all_slots))):
                unavail.add(slot)
        availability[f.id] = FacultyAvailability(faculty_id=f.id, unavailable_slots=unavail)

    # External Cross-Branch Lab Blocks
    external_lab_blocks: Dict[str, Set[Tuple[int, int]]] = {}
    if ext_ratio > 0:
        for lab in laboratories:
            ext_count = int(len(all_slots) * ext_ratio)
            if ext_count > 0:
                external_lab_blocks[lab.id] = set(rng.sample(all_slots, k=min(ext_count, len(all_slots))))

    # Course Assignments per section (optimizer-driven: faculty_id=None!)
    # Per section:
    # - 4 theory courses x 3 periods = 12 periods (whole section)
    # - 2 parallel batch practicals: B1 takes SUB_SYS_LAB (2h), B2 takes SUB_HW_LAB (2h),
    #   and B1 takes SUB_HW_LAB (2h), B2 takes SUB_SYS_LAB (2h) -> 4 periods/batch (total 16 periods/student)
    # Total sessions per section = 12 + 4 = 16 sessions (total 18-period equivalent load)
    assignments: List[CourseAssignment] = []
    for sec in sections:
        assignments.extend([
            CourseAssignment(f"ASG_{sec.id}_MATH", "SUB_MATH", sec.id, None, None, weekly_periods=3, block_size=1),
            CourseAssignment(f"ASG_{sec.id}_PY", "SUB_PY", sec.id, None, None, weekly_periods=3, block_size=1),
            CourseAssignment(f"ASG_{sec.id}_C1", "SUB_CORE1", sec.id, None, None, weekly_periods=3, block_size=1),
            CourseAssignment(f"ASG_{sec.id}_C2", "SUB_CORE2", sec.id, None, None, weekly_periods=3, block_size=1),
            CourseAssignment(f"ASG_{sec.id}_B1_SYS", "SUB_SYS_LAB", sec.id, f"{sec.id}_B1", None, weekly_periods=2, block_size=2),
            CourseAssignment(f"ASG_{sec.id}_B2_HW", "SUB_HW_LAB", sec.id, f"{sec.id}_B2", None, weekly_periods=2, block_size=2),
            CourseAssignment(f"ASG_{sec.id}_B1_HW", "SUB_HW_LAB", sec.id, f"{sec.id}_B1", None, weekly_periods=2, block_size=2),
            CourseAssignment(f"ASG_{sec.id}_B2_SYS", "SUB_SYS_LAB", sec.id, f"{sec.id}_B2", None, weekly_periods=2, block_size=2),
        ])

    return {
        "dataset_id": f"{scale_key}_seed{seed}",
        "scale_key": scale_key,
        "seed": seed,
        "time_config": time_config,
        "departments": departments,
        "classrooms": classrooms,
        "sections": sections,
        "batches": batches,
        "laboratories": laboratories,
        "subjects": subjects,
        "faculty": faculty_list,
        "faculty_eligibility": eligibility,
        "faculty_availability": availability,
        "external_lab_blocks": external_lab_blocks,
        "assignments": assignments,
    }


def save_dataset_metadata_json(dataset: Dict[str, Any], out_path: str) -> None:
    """Persists dataset summary & entities to JSON for reproducibility."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    serializable = {
        "dataset_id": dataset["dataset_id"],
        "scale_key": dataset["scale_key"],
        "seed": dataset["seed"],
        "counts": {
            "departments": len(dataset["departments"]),
            "sections": len(dataset["sections"]),
            "batches": len(dataset["batches"]),
            "faculty": len(dataset["faculty"]),
            "laboratories": len(dataset["laboratories"]),
            "subjects": len(dataset["subjects"]),
            "assignments": len(dataset["assignments"]),
        },
        "time_config": {
            "days": dataset["time_config"].days,
            "periods_per_day": dataset["time_config"].periods_per_day,
            "break_periods": sorted(dataset["time_config"].break_periods),
        },
        "sections": [asdict(s) for s in dataset["sections"]],
        "laboratories": [asdict(l) for l in dataset["laboratories"]],
        "faculty": [asdict(f) for f in dataset["faculty"]],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2)
