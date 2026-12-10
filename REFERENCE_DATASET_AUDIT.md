# Reference Dataset Audit & Preparation Report

**Date:** 2026-11-25  
**Target Database Audited:** `sqlite:///./academic_timetable.db` (read-only inspection; **no live database records were modified**)  
**Reference Dataset File:** [REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/REFERENCE_DATASET.json)  
**Builder / Validator Script:** [build_reference_dataset.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/build_reference_dataset.py)

> [!IMPORTANT]
> This report covers **auditing, dataset preparation, and structural pre-validation only**. Timetable generation (`TimetableOptimizer.solve()`) has **not** been executed on `REFERENCE_DATASET.json` and is **not** claimed as validated yet. No live database records were modified or deleted.

---

## 1. Audit of Existing Database (`academic_timetable.db`)

### 1.1 Table Counts
| Table | Count | Notes |
| :--- | :---: | :--- |
| `departments` | 2 | `DEP_CSE` (`CSE`), `DEP_ECE` (`ECE`) |
| `academic_years` | 2 | `AY_CSE_Y3_S5`, `AY_ECE_Y3_S5` (Year 3, Sem 5, `2026-2027 ODD` only) |
| `classrooms` | 4 | `CR_101`, `CR_102`, `CR_201`, `CR_202` (capacity `60` each) |
| `sections` | 4 | `SEC_CSE_3A`, `SEC_CSE_3B`, `SEC_ECE_3A`, `SEC_ECE_3B` (`50` students each) |
| `batches` | **0** | No practical batches configured |
| `laboratories` | 2 | `LAB_SYS` (`SYSTEMS_LAB`, cap 60), `LAB_HW` (`HARDWARE_LAB`, cap 60) |
| `subjects` | 9 | 6 `THEORY`, 3 `PRACTICAL` (`CS302L`, `EC301L`, `CS303L`) |
| `faculty` | 8 | 5 CSE, 3 ECE; all have `max_daily_periods=None`, `max_weekly_periods=None`, `min_daily_free_periods=1` |
| `faculty_eligibilities` | 20 | 1–3 eligible faculty per subject (`SUB_MATH` has only 1: `FAC_GRACE`) |
| `faculty_availabilities` | 9 | Unavailable slots for `FAC_ALICE` (2), `FAC_DAVID` (2), `FAC_GRACE` (3), `FAC_HENRY` (2) |
| `course_assignments` | 25 | 24 legacy pre-pinned (`faculty_id != None`), 1 unassigned (`faculty_id = None`) |
| `constraint_configurations` | 1 | `CONFIG_DEFAULT`: `days=[0,1,2,3,4]`, `periods_per_day=7`, `break_periods=[3]` |
| `optimization_runs` | 0 | No persisted runs |
| `timetables` | 0 | No persisted timetables |

### 1.2 Referential Integrity & Findings
- **Dangling Foreign Keys:** `0` invalid references (`INVALID_REFS: []`).
- **Duplicate Assignment Detected:**
  - `('SEC_CSE_3A', None, 'SUB_MATH')` appears **twice** with different IDs:
    1. `ASG_CSE3A_MTH` (`faculty_id='FAC_GRACE'`, `weekly_periods=4`, `block_size=1`)
    2. `ASG_1795620793328` (`faculty_id=None`, `weekly_periods=4`, `block_size=1`)
  - Because of this duplicate, `SEC_CSE_3A` has **`22` weekly periods** instead of **`18`** (`SEC_CSE_3B`, `SEC_ECE_3A`, `SEC_ECE_3B` each have `18` periods).
- **Pre-Pinned Faculty Assignments:** `24` of `25` assignments hardcode `faculty_id`, bypassing automatic optimizer-driven faculty selection.
- **Faculty Bottleneck (`SUB_MATH`):** Only `FAC_GRACE` is eligible for `MA301` (`SUB_MATH`), and she is assigned to all 4 sections (`16` valid periods + `4` duplicate periods = `20` periods/week) while also unavailable on Friday periods 4–6.
- **Missing Workload Caps:** All `8` faculty members have `max_daily_periods = None` and `max_weekly_periods = None`.
- **Insufficient Scale for Multi-Level Validation:** Only `4` sections exist in a single year (Year 3), with `0` batches and `0` Years 1, 2, or 4.

---

## 2. Clean Reference Dataset (`REFERENCE_DATASET.json`)

[REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/REFERENCE_DATASET.json) provides a clean, non-duplicate, structurally valid dataset supporting all three requested validation levels:

### 2.1 Three Testing Levels
| Level | Scope | Sections Included |
| :--- | :--- | :--- |
| **Level 1** | Single section | `SEC_CSE_3A` (`1` section, `2` batches) |
| **Level 2** | One academic year (7–8 sections) | `SEC_CSE_3A..3D` + `SEC_ECE_3A..3D` (`8` sections in Year 3, Sem 5) |
| **Level 3** | Complete branch (all years) | `SEC_CSE_1A..1B`, `2A..2B`, `3A..3D`, `4A..4B` (`10` sections across CSE Years 1–4) |

### 2.2 Key Design Properties
- **Automatic Faculty Selection:** All `112` `course_assignments` set `faculty_id: null` so the CP-SAT optimizer selects faculty from `faculty_eligibilities`.
- **Deliberate Shared Faculty (Global Conflict Testing):** `24` faculty (`16` CSE, `8` ECE; `max_daily_periods=4`, `max_weekly_periods=18`, `min_daily_free_periods=1`) with `2–4` eligible faculty per subject, including cross-year (`FAC_CSE_01..16`) and cross-department (`FAC_CSE_01`, `FAC_CSE_03`, `FAC_ECE_01`, `FAC_ECE_03`, `FAC_ECE_04`) eligibilities.
- **Practical Batches & 2-Period Blocks:** Every section (`50` students, fixed unique classroom of capacity `60`) is split into `Batch 1` (`25`) and `Batch 2` (`25`). Each section has `4` theory subjects (`4` periods/wk, `block_size=1`) and `2` practical subjects per batch (`2` consecutive periods/wk, `block_size=2`), totaling `24` assignment-periods/section (`20` sessions/section: `16` theory + `4` lab blocks).
- **Shared Laboratories:** `3` `SYSTEMS_LAB`, `2` `NETWORK_LAB`, `2` `HARDWARE_LAB` (capacity `35` each, accommodating `25`-student batches).
- **Time Grid (`CONFIG_REFERENCE`):** `days=[0,1,2,3,4]`, `periods_per_day=7`, `break_periods=[3]` (`30` teachable periods/week).

---

## 3. Structural Validation Before Generation (Step 4)

Verified via [build_reference_dataset.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/build_reference_dataset.py) and `DataPreprocessor.validate_inputs()`:

| Scope | Sections | Faculty Pool (Cap) | Active Subjects | Assignments | Weekly Periods | 2h Lab Blocks | Duplicates | Missing Eligibility |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Full Dataset** | 14 | 24 (432/wk) | 29 | 112 | 336 | 56 | **0** | **0** |
| **Level 1 (1 Section)** | 1 | 24 (432/wk) | 6 | 8 | 24 | 4 | **0** | **0** |
| **Level 2 (Year 3, 8 Sec)** | 8 | 24 (432/wk) | 11 | 64 | 192 | 32 | **0** | **0** |
| **Level 3 (CSE Branch, 10 Sec)** | 10 | 24 (432/wk) | 24 | 80 | 240 | 40 | **0** | **0** |

**Lab Demand vs. Weekly Lab Capacity** (`20` usable 2-period pairs/week per lab = `40` periods/week per lab):
- `HARDWARE_LAB` (`2` labs = `80` periods/wk cap): Full=`40`, Level 2=`32`, Level 3=`8`
- `NETWORK_LAB` (`2` labs = `80` periods/wk cap): Full=`24`, Level 1=`4`, Level 2=`16`, Level 3=`24`
- `SYSTEMS_LAB` (`3` labs = `120` periods/wk cap): Full=`48`, Level 1=`4`, Level 2=`16`, Level 3=`48`

**Optimizer Preprocessor Check:**
- `DataPreprocessor.validate_inputs()` returned `[]` (`0` structural errors).
- `DataPreprocessor.generate_sessions()` produced `280` schedulable sessions for the full `14`-section dataset.

---

## 4. Proposed Database Changes (Awaiting User Approval)

If you approve updating the live database `academic_timetable.db`:

1. **Remove (from existing DB):**
   - `course_assignments`: `ASG_1795620793328` (duplicate `(SEC_CSE_3A, None, SUB_MATH)` assignment).
2. **Update (if migrating existing rows rather than loading fresh):**
   - Set `faculty_id = NULL` on existing `course_assignments` to enable automatic faculty selection.
   - Set `max_daily_periods = 4`, `max_weekly_periods = 18` on existing `faculty` rows.
   - Add additional eligible faculty to `SUB_MATH` (`MA301`).
3. **Add (to support Levels 1, 2, and 3 from `REFERENCE_DATASET.json`):**
   - `3` additional `academic_years` (`AY_CSE_Y1_S1`, `AY_CSE_Y2_S3`, `AY_CSE_Y4_S7`)
   - `10` additional `sections` + `10` unique `classrooms` (`28` `batches` total across `14` sections)
   - `5` additional `laboratories` (`LAB_SYS_1..3`, `LAB_NET_1..2`, `LAB_HW_1..2`)
   - `20` additional `subjects`, `16` additional `faculty`, `faculty_eligibilities`, `course_assignments`, and `CONFIG_REFERENCE`.

---

## 5. Safe Loading Instructions (Do Not Run Without Approval)

1. **Back up the existing SQLite database first:**
   ```powershell
   Copy-Item academic_timetable.db academic_timetable.db.bak
   ```
2. **Load `REFERENCE_DATASET.json` into a separate validation DB (recommended) or into `academic_timetable.db` after approval** using a dedicated loader script that inserts records in dependency order (`departments` → `academic_years` → `classrooms` → `sections` → `batches` → `laboratories` → `subjects` → `faculty` → `faculty_eligibilities` → `faculty_availabilities` → `course_assignments` → `constraint_configurations`) inside a single transaction.
3. **Verify row counts** via `/api/v1/departments`, `/api/v1/sections`, `/api/v1/course-assignments` before triggering timetable generation for Level 1, Level 2, and Level 3.
