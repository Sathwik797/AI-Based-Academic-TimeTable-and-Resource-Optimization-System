# Reference Dataset Preparation Report

**Date:** 2026-11-25  
**Dataset Prepared:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json)  
**Test Plans:** [LEVEL_1_SINGLE_SECTION_TEST_PLAN.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/LEVEL_1_SINGLE_SECTION_TEST_PLAN.md), [LEVEL_2_FULL_YEAR_TEST_PLAN.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/LEVEL_2_FULL_YEAR_TEST_PLAN.md)

> [!IMPORTANT]
> `academic_timetable.db` and `REFERENCE_DATASET.json` were **not** modified. Level 3 (complete branch) was **excluded** as requested. The optimizer has **not** been executed yet.

---

## 1. Prepared Dataset Summary

- **Scope:** `I-II CSE` (`CSE-A` through `CSE-G`, `7` sections) for Level 1 (`CSE-A` only) and Level 2 (all `7` sections together).
- **Time Grid:** `6` days (`MON–SAT`), `7` periods/day (`9.50–3.40`), lunch break at Period `3` (`12.20–1.10`), `36` teachable periods/week per section.
- **Classrooms:** `7` fixed classrooms (`7201`, `7203–7208`), `1`-to-`1` per section.
- **Subjects:** `10` official subjects (`5` theory, `4` practical, `1` `NSS`) + `2` non-faculty grid entries (`DA`, `LIB`).
- **Faculty:** `35` unique faculty members extracted from the `7` `ALLOTED FACULTIES` tables (preserving shared assignments across sections and normalizing `M KALPANNA` / `M KALPANA`).
- **Batches:** `14` split-lab batches (`2` per section) for parallel `CHE / CE LAB` (`block_size=2`).

---

## 2. PDF-Specific Issues & Constraint Mapping

| PDF Issue | Optimizer Constraint / Schema Mapping | Action / Flag |
| :--- | :--- | :--- |
| **1. `DS LAB` & `EEEWS` = 3 consecutive periods** | `CourseAssignment.block_size = 3`; `DataPreprocessor.get_valid_start_periods(3)` yields `[0, 4]` (`H9`, `H11`, `H12`) | Directly supported by existing `H9` / `H12` without modifying constraints. |
| **2. `CHE / CE LAB` = 2-period split-batch** | `Batch` (`B1`, `B2`) + `block_size = 2`; `H1` allows distinct batches in the same section to run concurrently in `CHEM_LAB` and `ENG_LAB` | Directly supported by existing batch-level `H1` & `H6–H8`. |
| **3. Lunch-straddling `CHE/CE LAB` (`p2 + p4`)** | Observed in `CSE-B` (Wed), `CSE-D` (Sat), `CSE-E` (Thu), `CSE-F` (Mon), `CSE-G` (Tue, Fri). `H9`/`H12` forbids `p=2` start for `duration=2` because `p=3` is a break. | **Flagged:** Do not weaken `H9`/`H12`. Optimizer will schedule `CHE/CE LAB` in `[0,1]`, `[1,2]`, `[4,5]`, or `[5,6]` unless break-straddling is explicitly requested later. |
| **4. Co-teaching pairs (`BEEE`, `EEEWS`)** | `CourseAssignment.faculty_id` and `HardConstraintBuilder.w[s, f]` support **1** faculty per session (`H5`), not simultaneous pairs (`f1` AND `f2`). | **Flagged:** Preserved as `co_faculty_ids` in `INSTITUTION_REFERENCE_DATASET.json`. Do not treat `f1` and `f2` as interchangeable; requires confirmation (primary-only vs. future co-teaching constraint). |
| **5. `DA` (`2/wk`) & `LIB` (`1/wk`) have no faculty** | `H5` requires `sum(w[s, f]) == 1` (at least 1 eligible faculty per session). | **Flagged:** Stored separately in `non_faculty_grid_slots` without inventing faculty. Requires confirmation (omit from CP-SAT vs. model as no-faculty reservation). |

---

## 3. Unresolved PDF Ambiguities Requiring User Confirmation Before Running

1. **Missing Lab Inventory & Capacities:** Only `2` `CP_LAB` venues are named (`VII BLOCK GROUND FLOOR`, `IX BLOCK IV FLOOR`); `CHEM_LAB`, `ENG_LAB`, and `EEE_WORKSHOP` room counts/capacities are absent (`null` in JSON).
2. **Missing Student Counts:** Section and batch sizes are absent (`null` in JSON), needed for `H7` (`lab.capacity >= s.student_count`).
3. **Missing Faculty Limits:** `max_daily_periods`, `max_weekly_periods`, and unavailable slots are not in the PDF (`H14–H16`).
4. **`NSS` Overlap:** `Dr T Sujan Kumar` is listed for all `7` sections, but `CSE-B, D, E, G` all schedule `NSS` at `SAT 5-6` (`H2` would forbid this if modeled as 1 single instructor).
5. **Minor Grid Count Differences:** `CSE-E` shows `CHE=3, DA=3` (vs. `4, 2`), and `CSE-F` totals `34` periods (`DS=3, BEEE=3` vs. `4, 4`).

---

**Next Step:** Awaiting your approval and clarification on the 5 unresolved items above before creating the separate validation SQLite database and running Level 1 and Level 2 optimization.
