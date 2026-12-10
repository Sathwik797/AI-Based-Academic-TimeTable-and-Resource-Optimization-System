# SVCE Timetable Scope Correction & Validation Report

**Date:** 2026-11-25  
**Scope Correction:** Removed physical laboratory room allocation and lab-capacity constraints (`H6`, `H7`, `H8`) from the SVCE timetable-generation path while preserving all academic timetable constraints (`H1–H5`, `H9–H12`, co-teaching, `DA`/`LIB` reservations, and `5`/day, `30`/week, `1` free/day faculty workload limits).

---

## 1. Root Cause of Prior Level 2 Infeasibility & Removed Constraints

- **Why Level 2 Was Previously `INFEASIBLE`:** The prior run treated physical laboratory rooms (`CHEM_LAB`, `ENG_LAB`, `EEE_WORKSHOP`, `CP_LAB`) as scarce optimization resources with `1` placeholder room each for `CHEM_LAB` and `ENG_LAB`. Because `H9`/`H12` prohibits crossing Period `3` lunch, `1` lab room can host at most `2` non-overlapping `2`-hour blocks/day × `6` days = `12` blocks/week, whereas `7` sections require `14` blocks/week (`14 > 12`).
- **What Was Removed (`allocate_lab_rooms=False`):**
  - `DataPreprocessor.validate_inputs()` skips lab room suitability/capacity checks (`[models/preprocessor]`).
  - `HardConstraintBuilder` skips creating `y[s, lab]` / `z[s, d, p, lab]` lab-room variables and skips `add_h6_h7_h8_shared_lab_allocation()`.
  - `TimetableValidator` skips physical lab-room double-booking and numeric capacity checks (`capacity_validation_status = "NOT_APPLICABLE"`).
  - Existing default behavior (`allocate_lab_rooms=True`) remains intact for all existing tests and workflows.

---

## 2. Preserved Academic Timetable Constraints (All Active)

All `12` requested academic timetable constraints remain strictly enforced:
1. Section & split-batch non-overlap (`H1`)
2. Global faculty non-overlap across all `7` sections (`H2`), including `Dr T Sujan Kumar` (`NSS`)
3. Faculty eligibility (`H3`) and availability (`H4`)
4. Actual SVCE PDF faculty-subject mappings (`35` faculty, `10` subjects + `DA`/`LIB`)
5. Simultaneous two-faculty co-teaching (`BEEE` & `EEEWS`, `[H3-CO]`)
6. `DA` & `LIB` no-faculty section reservations (`requires_faculty=False`, `[H5-NOFAC]`)
7. Fixed lunch break at Period `3` (`H12` — **no** lunch-crossing labs)
8. Required consecutive laboratory periods (`3` for `DS LAB` & `EEEWS`, `2` for `CHE LAB` & `CE LAB` & `NSS`, `H9`)
9. Maximum `5` faculty teaching periods/day (`H-WORKLOAD-DAY`)
10. Maximum `30` faculty teaching periods/week (`H-WORKLOAD-WEEK`)
11. Minimum `1` free teaching period per working day (`H-FREE-PERIOD`)
12. Fixed classroom allocation per section (`7201`, `7203–7208`, `H10`)

---

## 3. Regression & Validation Results

### 3.1 Automated Test Suite
- Command: `python -m pytest -v`
- Result: **`57 passed, 1 warning in 40.09s`** (`0` failures, `0` skipped), including `test_8_practical_sessions_without_physical_lab_room_allocation` in [test_phase_d_extensions.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/tests/test_phase_d_extensions.py).

### 3.2 Level 1 (`CSE-A`) & Level 2 (`CSE-A` through `CSE-G` Joint Run)
Executed via [run_svce_validation.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/run_svce_validation.py) and persisted to isolated `experiments/results/svce_validation.db` (`academic_timetable.db` and `REFERENCE_DATASET.json` untouched):

| Metric | Level 1 (`CSE-A`) | Level 2 (`CSE-A` through `CSE-G` Joint) |
| :--- | :--- | :--- |
| **CP-SAT Status** | **`FEASIBLE`** (`30.0s` limit) | **`FEASIBLE`** (`60.0s` limit) |
| **Execution Time** | `30.4550s` | `62.7553s` (first feasible at `8.6125s`) |
| **Sessions Scheduled** | **`31 / 31` (`100.0%`)** | **`217 / 217` (`100.0%`)** |
| **Unscheduled Sessions** | **`0`** | **`0`** |
| **Independent Validator** | **`is_valid = True`** (`0` hard violations) | **`is_valid = True`** (`0` hard violations) |
| **Lab Room / Capacity Status** | `NOT_APPLICABLE` | `NOT_APPLICABLE` |
| **Soft Penalty (`ScheduleEvaluator`)** | `13` (`s4=3, s6=2`) | `92` (`s4=12, s5=4, s6=14`; `S1,S2,S3,S7,S8 = 0`) |
| **Export File** | [svce_level1_cse_a.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/results/svce_level1_cse_a.json) | [svce_level2_all_sections.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/results/svce_level2_all_sections.json) |

### 3.3 Cross-Section Conflict Resolution Highlights (Level 2)
- **`NSS` (`Dr T Sujan Kumar`, `14` periods/wk):** Scheduled across `7` completely non-overlapping slots (`CSE-A`: Fri `[5,6]`, `CSE-B`: Sat `[4,5]`, `CSE-C`: Tue `[4,5]`, `CSE-D`: Mon `[5,6]`, `CSE-E`: Thu `[5,6]`, `CSE-F`: Wed `[4,5]`, `CSE-G`: Tue `[1,2]`), resolving the PDF's `SAT 5-6` 4-way clash.
- **Co-Teaching (`BEEE` & `EEEWS`):** All `7` sections' co-teaching pairs (`M Bala Murali`, `P Sreenivasulu`, `M Kalpana` shared across sections) scheduled with `0` clashes.
- **Zero Unscheduled Sessions / Zero Conflicts:** All `217` sessions across `CSE-A` through `CSE-G` are scheduled with `0` hard-constraint violations.
