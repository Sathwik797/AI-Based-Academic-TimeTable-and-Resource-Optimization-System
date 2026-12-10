# Level 1 & Level 2 Generation Validation Report

**Date:** 2026-11-25  
**Dataset:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json)  
**Status:** **STOPPED AT PRE-EXECUTION GATE (NOT EXECUTED)**

> [!IMPORTANT]
> Per your instruction (*"If implementation changes are required for co-teaching or no-faculty reservations, stop and report them before changing optimizer code"* and *"Do not invent room counts or capacities"*), timetable generation was **not** executed, no separate validation database was created yet, and **no** existing files (`academic_timetable.db`, `REFERENCE_DATASET.json`, `optimizer/`, `backend/`, `frontend/`) were modified. Level 3 was **not** started.

---

## 1. Pre-Execution Gate Summary

| Approved Modeling Decision | Current Optimizer / Schema Support | Gate Status |
| :--- | :--- | :--- |
| **1. `CHE/CE` Lunch Non-Crossing** | Supported natively (`H9` & `H12` via `DataPreprocessor.get_valid_start_periods` forbid crossing `break_periods=[3]`). | **Ready** |
| **2. Co-Teaching (`BEEE`, `EEEWS`)** | **Not supported.** `CourseAssignment`, `SchedulableSession`, `HardConstraintBuilder.w[s, f]`, `add_h5_h13_complete_scheduling` (`sum(fac_vars) == 1`), `add_h2_faculty_non_overlap_global`, and `TimetableValidator` support only **1** faculty per session. | **BLOCKED — Code Change Required** |
| **3. No-Faculty Reservations (`DA`, `LIB`)** | **Not supported.** `DataPreprocessor.validate_inputs()` requires eligible faculty for every `CourseAssignment`, and `add_h5_h13_complete_scheduling` enforces `sum(fac_vars) == 1`. | **BLOCKED — Code Change Required** |
| **4. Missing Lab Counts & Capacities** | `HardConstraintBuilder.create_variables()` (`H6`, `H7`) requires `Laboratory` objects of matching `lab_type` with `lab.capacity >= s.student_count`. `CHEM_LAB`, `ENG_LAB`, `EEE_WORKSHOP` rooms/capacities and section/batch student counts are missing from the PDF. | **BLOCKED — Missing Data** |
| **5. Faculty Workload Limits** | Supported natively (`add_hard_faculty_workload_constraints` enforces `max_daily_periods`, `max_weekly_periods`, and `min_daily_free_periods=1`), but numeric limits are not specified in the PDF. | **Needs Confirmed Limits** |
| **6. `NSS` Shared Faculty (`Dr T Sujan Kumar`)** | Supported natively (`add_h2_faculty_non_overlap_global` prevents simultaneous `SAT 5-6` overlaps across `CSE-A..G`). | **Ready** |

---

## 2. Required Implementation Changes (Awaiting Approval)

Before Level 1 (`CSE-A`) and Level 2 (`CSE-A` through `CSE-G`) can be executed faithfully without approximating co-teaching or omitting `DA`/`LIB`, the following changes are required:

1. **Co-Teaching Support (`BEEE` & `EEEWS`):**
   - Extend `CourseAssignment` / `SchedulableSession` (and `CourseAssignmentModel` if persisted) with `co_faculty_ids: List[str]` (or secondary faculty list).
   - Update `HardConstraintBuilder` (`create_variables`, `add_h4`, `add_h2_faculty_non_overlap_global`, `add_hard_faculty_workload_constraints`) so all listed co-faculty members are simultaneously bound to the session's time slot `(d, p)`, blocked from other sessions at `(d, p)`, and counted toward their daily/weekly workload.
   - Update `TimetableValidator` to check non-overlap and availability for all co-teaching faculty.
2. **No-Faculty Section Reservations (`DA` & `LIB`):**
   - Add a `requires_faculty: bool = True` flag on `CourseAssignment` / `SchedulableSession` (or subject type).
   - When `requires_faculty=False`, skip faculty eligibility checks in `DataPreprocessor.validate_inputs()` and skip `sum(fac_vars) == 1` in `add_h5_h13_complete_scheduling()`, while still enforcing `add_h1_section_non_overlap()` and fixed classroom occupancy (`H10`).

---

## 3. Missing Information Required Before Lab-Capacity Validation

Without inventing values, the following inputs must be provided before `H6–H8` lab-capacity validation can be claimed:

1. **Laboratory Inventory & Capacities:**
   - Number of rooms and seating capacity for `CHEM_LAB` (`CH23ABS102`), `ENG_LAB` (`EG23AHS102`), and `EEE_WORKSHOP` (`EE23AES102`).
   - Total number of `CP_LAB` rooms (`CS23AES202`) and their capacities (PDF names only `VII BLOCK GROUND FLOOR` and `IX BLOCK IV FLOOR` without capacities).
2. **Section & Batch Student Counts:**
   - Student count per section (`CSE-A`..`CSE-G`) and per split batch (`B1`, `B2`) for `H7` (`lab.capacity >= student_count`).
3. **Faculty Workload Limits:**
   - Confirmed `max_daily_periods` and `max_weekly_periods` (e.g., `max_daily_periods=4`, `max_weekly_periods=18`, `min_daily_free_periods=1`).

---

## 4. Test Execution Results (Level 1 & Level 2)

| Metric | Level 1 (`CSE-A`) | Level 2 (`CSE-A`..`CSE-G`) |
| :--- | :--- | :--- |
| **Solver Status** | `NOT_EXECUTED` (blocked at pre-execution gate) | `NOT_EXECUTED` (blocked at pre-execution gate) |
| **Required / Scheduled Sessions** | `N/A` (pending implementation + missing data) | `N/A` (pending implementation + missing data) |
| **Completion Percentage** | `N/A` | `N/A` |
| **Solver / Total Execution Time** | `N/A` | `N/A` |
| **Faculty / Section / Lab / Workload / Break / Consecutive-Lab Conflicts** | `N/A` | `N/A` |
| **Independent Validator Results** | `N/A` | `N/A` |
| **Pass / Fail** | **BLOCKED — Awaiting Approval & Missing Data** | **BLOCKED — Awaiting Approval & Missing Data** |
