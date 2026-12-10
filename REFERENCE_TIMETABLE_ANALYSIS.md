# Institution Reference Timetable Analysis

**Date:** 2026-11-25  
**Source Analyzed:** Institution Reference Timetable PDF (`CSE-A` through `CSE-G`, `YEAR & SEM: I-II`, `W.E.F: 19-2-2024`)  
**Comparison Target:** [REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/REFERENCE_DATASET.json)

> [!IMPORTANT]
> This document is **analysis only**. No live database records, `REFERENCE_DATASET.json`, backend, frontend, or optimizer files were modified, and timetable generation was **not** executed.

---

## 1. Working Days, Periods, Timings, and Breaks

| Attribute | Observed in Institution PDF |
| :--- | :--- |
| **Working Days** | **6 days/week:** `MON`, `TUE`, `WED`, `THU`, `FRI`, `SAT` |
| **Periods per Day** | **7 time columns** (50 minutes each): `9.50–10.40`, `10.40–11.30`, `11.30–12.20`, `12.20–1.10`, `1.10–2.00`, `2.00–2.50`, `2.50–3.40` |
| **Lunch / Break** | **Period 3 (`12.20–1.10`)** labeled `B R E A K` across all 6 days |
| **Short Breaks** | None explicitly marked between periods |
| **Teachable Periods** | `6` periods/day × `6` days = **`36` teachable periods/week** |
| **Effective Date** | `W.E.F: 19-2-2024` |

---

## 2. Sections, Academic Year, Subjects, Faculty, and Labs

### 2.1 Sections & Classrooms (`YEAR & SEM: I-II`, Branch: `CSE`)
| Section | Fixed Room No | Year In-Charge | Listed Lab Venue |
| :--- | :---: | :--- | :--- |
| `CSE-A` | `7201` | `D Shahin` | *(blank)* |
| `CSE-B` | `7203` | `D Shahin` | *(blank)* |
| `CSE-C` | `7204` | `D Shahin` | `CP LAB: VII BLOCK GROUND FLOOR` |
| `CSE-D` | `7205` | `D Shahin` | *(blank)* |
| `CSE-E` | `7206` | `D Shahin` | `CP LAB: IX BLOCK IV FLOOR` |
| `CSE-F` | `7207` | `D Shahin` | *(blank)* |
| `CSE-G` | `7208` | `D Shahin` | *(blank)* |

*(Note: Room `7202` is skipped in the PDF; `CLASS TEACHER` and `Counselling` fields are blank across all 7 sections.)*

### 2.2 Subjects (`ALLOTED FACULTIES` Table + Grid Slots)
1. **Theory Subjects (5):**
   - `EE23AES101` — Basic Electrical & Electronics Engineering (`BEEE`)
   - `EG23AHS101` — Communicative English (`CE`)
   - `CS23AES201` — Data Structures/Core (`DS`)
   - `MA23ABS201` — Differential Equations & Vector Calculus (`DEVC`)
   - `CH23ABS101` — Engineering Chemistry (`CHE`)
2. **Laboratory / Practical Subjects (4):**
   - `EG23AHS102` — Communicative English Lab (`CE LAB`, paired with `CHE LAB` as `CHE / CE LAB`)
   - `CH23ABS102` — Engineering Chemistry Lab (`CHE LAB`, paired with `CE LAB` as `CHE / CE LAB`)
   - `CS23AES202` — Data Structures Lab/Core Lab (`DS LAB`)
   - `EE23AES102` — Electrical and Electronics Engineering Workshop (`EEEWS LAB` / `EEEWS`)
3. **Co-Curricular / Activity Slots (3):**
   - `CH23ABS106` — NSS/NCC/Scouts & Guides/Community Service (`NSS`, `2` periods/week)
   - `DA` — Doubt/Activity/Departmental Activity (`2` periods/week in grid; not in faculty table)
   - `LIB` — Library (`1` period/week in grid; not in faculty table)

---

## 3. Shared Faculty & Laboratory Usage Across Sections

### 3.1 Shared Faculty Detected in `I-II CSE`
| Faculty Member | Subject(s) | Sections Taught | Observations |
| :--- | :--- | :--- | :--- |
| **Dr M Vikram** | `DS`, `DS LAB` | `CSE-A`, `CSE-B` | `DS LAB` on `WED 0-2` (A) & `SAT 0-2` (B) — non-overlapping |
| **Dr R Suresh** | `DS`, `DS LAB` | `CSE-C`, `CSE-D` | `DS LAB` on `THU 0-2` (C) & `TUE 0-2` (D) — non-overlapping |
| **D Shahin** | `DS`, `DS LAB` | `CSE-E`, `CSE-F` | `DS LAB` on `MON 0-2` (E) & `FRI 0-2` (F) — non-overlapping |
| **Dr M Kalyan Kumar** | `CE`, `CE LAB` | `CSE-B`, `CSE-F` | Shared across 2 sections |
| **Dr K Roja** | `CHE`, `CHE LAB` | `CSE-B`, `CSE-F` | Shared across 2 sections |
| **M Bala Murali** | `BEEE`, `EEEWS` | `CSE-A`, `CSE-B` | Co-teaching partner (`/` notation) |
| **P Sreenivasulu** | `BEEE`, `EEEWS` | `CSE-D`, `CSE-E` | Co-teaching partner (`/` notation) |
| **M Kalpanna / M Kalpana** | `BEEE`, `EEEWS` | `CSE-F`, `CSE-G` | Co-teaching partner (spelling differs between F & G) |
| **Dr T Sujan Kumar** | `NSS` | `CSE-A` through `CSE-G` (all 7) | **Overlap:** `CSE-B`, `CSE-D`, `CSE-E`, `CSE-G` all schedule `NSS` at `SAT 5-6` simultaneously |

### 3.2 Shared Laboratory Usage
- At least **two distinct CP Labs** are referenced (`VII BLOCK GROUND FLOOR` for `CSE-C` and `IX BLOCK IV FLOOR` for `CSE-E`), indicating multiple computing labs serve the `7` sections.
- In `I-II CSE`, `DS LAB` (`3` periods/section) runs on different days across `CSE-A` (`WED`), `CSE-B` (`SAT`), `CSE-C` (`THU`), `CSE-D` (`TUE`), `CSE-E` (`MON`), `CSE-F` (`FRI`), `CSE-G` (`THU` — concurrent with `CSE-C` on `THU 0-2`, requiring at least `2` computing labs).

---

## 4. Consecutive Lab Periods & Scheduling Rules

1. **3-Period Consecutive Labs (`DS LAB`, `EEEWS LAB`):**
   - Both `DS LAB` and `EEEWS` occupy **`3` consecutive periods**: either morning block (`0, 1, 2` = `9.50–12.20`) or afternoon block (`4, 5, 6` = `1.10–3.40`).
2. **2-Period Parallel Split-Batch Labs (`CHE / CE LAB`):**
   - Scheduled **twice per week** (`2` periods each = `4` periods/week) so two student batches alternate between Chemistry Lab and Communicative English Lab.
   - **Lunch-Straddling Pattern:** In `CSE-B` (Wed), `CSE-D` (Sat), `CSE-E` (Thu), `CSE-F` (Mon), and `CSE-G` (Tue, Fri), `CHE / CE LAB` is placed at periods `2` (`11.30–12.20`) and `4` (`1.10–2.00`), **spanning across the `12.20–1.10` lunch break**.
3. **2-Period `NSS` Block:** Always placed in afternoon periods `5–6` (`2.00–3.40`).
4. **Same Faculty for Theory & Lab:** For `DS`, `CE`, `CHE`, and `BEEE/EEEWS`, the same faculty member(s) who teach a section's theory course also handle its corresponding lab.

---

## 5. Comparison with `REFERENCE_DATASET.json`

| Dimension | Institution PDF (`I-II CSE`) | `REFERENCE_DATASET.json` |
| :--- | :--- | :--- |
| **Working Days** | **6 days** (`MON–SAT`) | **5 days** (`MON–FRI`) |
| **Periods / Day** | `7` slots (`6` teachable + `1` break at index `3`) | `7` slots (`6` teachable + `1` break at index `3`) |
| **Teachable Periods / Week** | `36` | `30` |
| **Sections in 1 Year** | `7` (`CSE-A` to `CSE-G`) | `8` (`CSE 3A–3D` + `ECE 3A–3D`) |
| **Academic Years Covered** | `1` (`Year 1 Sem 2` only) | `4` (`CSE Y1–Y4` + `ECE Y3`) |
| **Practical Block Sizes** | **Mixed:** `block_size=3` (`DS LAB`, `EEEWS`) and `block_size=2` (`CHE/CE LAB`, `NSS`) | **Uniform:** `block_size=2` for all labs |
| **Lunch-Straddling Labs** | Allowed in PDF (`p2 + p4` across break `p3`) | Not permitted (blocks must be strictly contiguous without crossing break) |
| **Co-Teaching Faculty** | `BEEE`/`EEEWS` list 2 faculty (`A / B`) | Single `faculty_id` per assignment/session |
| **Faculty Selection** | Pre-assigned per section in table | Automatic (`faculty_id: null`, selected from eligibility pool) |

---

## 6. Missing Information, Inconsistencies, and Assumptions

### 6.1 Missing Information in the PDF
- **Other Academic Years & Branches:** Only `I-II CSE` is in this PDF; Years II, III, IV and other branches (e.g., ECE) are absent, so cross-year faculty/lab contention cannot be measured from this PDF alone.
- **Lab Room Inventory & Capacities:** Blank `VENUE:LAB:` on 5 of 7 sections; no lab names/capacities for Chemistry Lab, English Lab, or EEE Workshop.
- **Section & Batch Student Counts:** Not listed in the PDF.
- **Faculty Workload Limits & Unavailabilities:** `max_daily_periods`, `max_weekly_periods`, and unavailable slots are not specified.
- **`DA` and `LIB` Ownership:** Appear in every section's grid (`2` + `1` periods/week) with no subject code or faculty in `ALLOTED FACULTIES`.

### 6.2 Inconsistencies in the PDF
- **Simultaneous `NSS` Assignment:** `Dr T Sujan Kumar` is listed for `NSS` in all 7 sections, yet `CSE-B`, `CSE-D`, `CSE-E`, and `CSE-G` all schedule `NSS` at `SAT 5-6`.
- **Naming/Formatting Variations:** `M Kalpanna` (`CSE-F`) vs. `M Kalpana` (`CSE-G`); `EEEWS LAB` vs. `EEEWS` / `EEE WS`; `CSE-C` grid has `<td colspan=2/>` alignment artifacts in `2.00-2.50` / `2.50-3.40`.
- **Lunch-Straddling `CHE / CE LAB`:** Occurs in 6 of 14 `CHE / CE LAB` instances; current optimizer `H9` treats breaks as hard boundaries (`[0,1]`, `[1,2]`, `[4,5]`, `[5,6]` only).

### 6.3 Required Modeling Assumptions (If Imported Later)
- Treat `DA` and `LIB` as fixed-room section sessions without a scarce faculty constraint (or assign a departmental coordinator/library resource), or omit them if modeling only credited courses.
- Model `BEEE / EEEWS` co-teaching pairs (`A / B`) as a primary instructor (or split into two linked sessions) since `CourseAssignmentModel` maps one faculty per session.
- Model `NSS` on `SAT 5-6` either with multiple eligible NSS coordinators or as a section-level fixed/shared slot.
- Either restrict `CHE / CE LAB` to non-break-crossing pairs (`[0,1]`, `[1,2]`, `[4,5]`, `[5,6]`) or explicitly decide later whether break-straddling should be supported.

---

## 7. Recommendations for Preparing 3-Level Test Data

1. **Level 1 — Single Section (`CSE-A`, `I-II`):**
   - Use `TimeGridConfig(days=[0,1,2,3,4,5], periods_per_day=7, break_periods=[3])` (`36` teachable periods).
   - Include `5` theory subjects (`DEVC: 5`, `DS: 4`, `CHE: 4`, `BEEE: 4`, `CE: 3` or exact PDF counts), `2` 3-period labs (`DS LAB`, `EEEWS`), `2` batches for `CHE / CE LAB` (`block_size=2`), and `NSS` (`block_size=2`).
   - Leave `faculty_id=None` and populate `faculty_eligibilities` from the PDF's faculty pool to test automatic selection.
2. **Level 2 — 7–8 Sections in One Academic Year (`CSE-A` through `CSE-G`, `7` sections):**
   - Directly model all `7` sections (`7201`, `7203–7208`) from this PDF under `AY_CSE_Y1_S2`.
   - Define explicit lab rooms matching demand: `2–3` `CP_LAB` (`DS LAB`), `2` `CHEM_LAB`, `2` `ENG_LAB`, `2` `EEE_WORKSHOP`.
   - Preserve the shared faculty from the PDF (`Dr M Vikram`, `Dr R Suresh`, `D Shahin`, `Dr M Kalyan Kumar`, `Dr K Roja`) as eligible across sections so global non-overlap is tested realistically.
3. **Level 3 — All Academic Years of One Branch (`CSE` Years I–IV):**
   - Anchor Year I (`CSE-A..G`) on the real curriculum from this PDF, and add Years II, III, and IV (`2–4` sections per year) sharing the same `CP_LAB`s and senior CSE faculty pool (`D Shahin`, `Dr M Vikram`, `Dr R Suresh`, `G Sandeep Kumar Reddy`) across years.
   - Keep `faculty_id=None` on assignments and set explicit `max_daily_periods=4`, `max_weekly_periods=18` on all faculty.

---

**Status:** Awaiting your approval before creating or loading any updated dataset or running timetable generation.
