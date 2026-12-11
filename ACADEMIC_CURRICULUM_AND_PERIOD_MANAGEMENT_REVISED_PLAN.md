# Academic Curriculum & Weekly Period Management — Revised Implementation Plan

**Date:** 2026-12-10  
**Status:** **Approved in Principle — Waiting for P0 Integrated Acceptance Gate Completion & Explicit Authorization Before CP-1**  
**Approved Architecture:** **Approach C — Hybrid Architecture** (retaining `SubjectModel` and `CourseAssignmentModel`, introducing `CurriculumModel` & `CurriculumSubjectModel` templates).  
**Approved Implementation Order:** `P0 completion → CP-1 → CP-2 → CP-3 → P2 → CP-4 → P3 → P4 → P5 → P6 → P7`  
**Supersedes:** [ACADEMIC_CURRICULUM_AND_PERIOD_MANAGEMENT_IMPLEMENTATION_PLAN.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/ACADEMIC_CURRICULUM_AND_PERIOD_MANAGEMENT_IMPLEMENTATION_PLAN.md)

---

## 1. Summary of Revisions Made from Original Plan

| Area | Original Plan | Revised Plan (This Document) |
| :--- | :--- | :--- |
| **1. Parallel Batch Capacity** | Treated `whole + max(batch)` as section capacity | Strictly a **theoretical lower bound** (never proof of feasibility); adds non-blocking warnings for shared faculty, mixed block durations, and half-day fragmentation |
| **2. Override Semantics** | Single `is_overridden: bool` | **Field-level override tracking** (`overridden_fields_json`) + explicit reset-to-default; `faculty_id` edits do not lock period defaults |
| **3. Update Propagation** | Unspecified template-to-section sync | **Explicit Preview (`dry_run=true`) & Apply (`dry_run=false`) only**; never silent automatic propagation |
| **4. Bulk Application** | Simple `/apply` endpoint | Full dry-run diff, branch/reg/year/sem compatibility check, idempotency, no implicit deletions, P0.4 lock + P0.3 published-schedule guard |
| **5. Revision & History** | No revision tracking | Lightweight monotonic `revision` integer on `CurriculumModel` + `applied_curriculum_revision` on `CourseAssignmentModel`; published schedules remain immutable |
| **6. P2 Dependencies** | Included `activity_kind` & `is_parallel_batch` | **Removed redundant fields**; single authoritative source per property (`SubjectModel`, `BatchModel`, P2 `requires_faculty`/`co_faculty_ids`); split pre-P2 (`CP-1..CP-3`) vs. post-P2 (`CP-4`) |
| **7. Published Protection** | Broad lock on published assignments | Reuses P0.3/P0.4: harmless metadata edits allowed; scheduling-relevant mutations return structured `409 Conflict` |
| **8. Testing** | 4 basic test groups | Expanded 13-scenario test matrix + mandatory fresh SVCE `CSE-A..G` isolated re-execution & independent validation |

---

## 2. Revised Database Design & Authoritative Sources

### 2.1 Single Authoritative Source per Scheduling Property
- **Subject Type & Lab Type:** `SubjectModel.subject_type` (`THEORY` | `PRACTICAL`) and `SubjectModel.required_lab_type` *(no `activity_kind` column)*.
- **Batch Membership:** `BatchModel` + `CourseAssignmentModel.batch_id` *(no `is_parallel_batch` boolean replacing batches)*.
- **Faculty Requirement & Co-Teaching:** `CourseAssignmentModel.requires_faculty` and `co_faculty_ids` *(added in P2)*.
- **Lab Room Allocation Mode:** `allocate_lab_rooms` solver/config flag *(added in P0.6 / P2)*.

### 2.2 New & Updated ORM Tables
1. **`curricula` (`CurriculumModel`):**
   - `id` (`PK`), `department_id` (`FK -> departments.id`), `regulation` (`String(32)`, e.g. `"R23"`), `year_number` (`Integer`), `semester` (`Integer`), `name` (`String(128)`), `revision` (`Integer`, default `1`, nullable=False), `is_active` (`Boolean`, default `True`).
   - `UniqueConstraint("department_id", "regulation", "year_number", "semester", name="uq_curriculum_dept_reg_yr_sem")`.
2. **`curriculum_subjects` (`CurriculumSubjectModel`):**
   - `id` (`PK`), `curriculum_id` (`FK -> curricula.id`, `ON DELETE CASCADE`), `subject_id` (`FK -> subjects.id`), `default_weekly_periods` (`Integer`), `default_block_size` (`Integer`, default `1`), `applies_to_all_batches` (`Boolean`, default `False` — *template expansion rule only: when `True`, bulk-apply expands across existing `BatchModel` rows of each target section*), `default_requires_faculty` (`Boolean`, default `True` — *consumed post-P2*).
   - `UniqueConstraint("curriculum_id", "subject_id", name="uq_curriculum_subject")`.
3. **Additive Columns on Existing Tables:**
   - `academic_years`: `regulation` (`String(32)`, nullable, default `None`).
   - `course_assignments`:
     - `curriculum_subject_id` (`FK -> curriculum_subjects.id`, `ON DELETE SET NULL`, nullable)
     - `overridden_fields_json` (`Text`, default `"[]"`, nullable=False — stores JSON list of overridden fields from `{"weekly_periods", "block_size", "requires_faculty"}`)
     - `applied_curriculum_revision` (`Integer`, nullable)

### 2.3 Distinction of Academic Concepts
- **Regulation (`R23`):** Syllabus ruleset.
- **Study Year & Semester (`Year 1, Sem 2`):** Progression level.
- **Academic Term (`2026-2027 ODD`):** Calendar offering (`AcademicYearModel`).
- **Curriculum (`CUR_CSE_R23_Y1_S2`):** Reusable template for `(department, regulation, year, semester)`.
- **Curriculum Revision (`revision=1, 2, ...`):** Monotonic counter incremented on template edits; published `Timetable` / `TimetableEntry` rows stay bound to their `CourseAssignment` snapshot and P0.1 persisted `session_id`, never altered retroactively.

---

## 3. Parallel Batch Capacity & Feasibility Rules

Let `T = len(days) * (periods_per_day - len(break_periods))` be weekly teachable slots (e.g. `36` for SVCE 6-day, `30` for 5-day).

1. **Provable Lower Bound (Hard-Reject Pre-Check Only):**
   - `whole_section_periods = sum(a.weekly_periods for a in asgs if a.batch_id is None)`
   - `max_batch_periods = max((sum(a.weekly_periods for a in asgs if a.batch_id == b.id) for b in section_batches), default=0)`
   - `lower_bound = whole_section_periods + max_batch_periods`
   - **Hard reject (`400`) only when `lower_bound > T`** (or `whole_section_periods + batch_k_periods > T` for any batch `k`), as no valid `H1`/`H12` schedule can exist.
2. **Non-Blocking Feasibility Warnings (Never False-Reject):**
   - Warn if `whole_section_periods + sum(all_batch_periods) > T` **and** two batches share eligible/pinned faculty (`H2` prevents parallel execution).
   - Warn if `block_size == 3` sessions exceed available contiguous 3-period half-days, or `block_size == 2` blocks leave uncombinable odd periods in half-days.
   - **Rule:** Only CP-SAT (`TimetableOptimizer.solve()`) proves actual scheduling feasibility under `H1–H12`, `H14–H15`, and availability.

---

## 4. Revised API Contracts

1. **Curriculum CRUD:**
   - `GET / POST / PUT / DELETE /api/v1/academic/curricula` (and `/curricula/{id}/subjects`)
   - Editing `CurriculumSubject` increments parent `CurriculumModel.revision` and **does not** mutate existing `CourseAssignment` rows.
2. **Safe Bulk Preview & Apply (`P0.4` Lock + `P0.3` Guard):**
   - `POST /api/v1/academic/curricula/{curriculum_id}/apply`
   - Body: `{ "section_ids": ["SEC_CSE_A", "SEC_CSE_B"], "dry_run": true }`
   - Validates every section's `(department_id, year_number, semester, regulation)` matches the curriculum (rejecting cross-branch mismatches with `400`).
   - Returns per-section action plan: `to_create`, `to_update_default`, `skipped_overridden`, `skipped_published_locked`, `warnings` (never deletes existing assignments, never overwrites `faculty_id`/`co_faculty_ids`, never touches `overridden_fields_json` fields).
   - When `dry_run: false`, runs inside the P0.4 serialized transaction coordinator.
3. **Assignment Update & Reset to Default:**
   - `PUT /api/v1/academic/course-assignments/{id}`: Reuses P0.3/P0.4 guard (`409` if referenced by active published timetable). Records modified default fields in `overridden_fields_json` (ignoring `faculty_id` changes).
   - `POST /api/v1/academic/course-assignments/{id}/reset-to-curriculum`: Body `{ "fields": ["weekly_periods", "block_size"] }` — restores from linked `CurriculumSubject` and clears from `overridden_fields_json` (blocked with `409` if published-locked).
4. **Section Period & Capacity Summary:**
   - `GET /api/v1/academic/sections/{section_id}/period-summary?config_id=...`
   - Returns `teachable_capacity`, `whole_section_periods`, `per_batch_periods`, `lower_bound_student_periods`, `remaining_lower_bound`, `feasibility_warnings`, and `is_lower_bound_exceeded`.

---

## 5. Revised Frontend Workflows (`AcademicPage.tsx`)

Integrated as a unified **Curriculum & Periods** tab inside `AcademicPage.tsx` (preserving the `slate-900` navy sidebar and `indigo-600` violet accent):
1. **Cascade Filter Bar:** `Department/Branch` → `Regulation` → `Study Year` → `Semester`.
2. **Curriculum Template Table:** Lists only subjects in that `(Branch, Regulation, Year, Sem)` with inline `default_weekly_periods`, `default_block_size`, `applies_to_all_batches`, and `Add Subject from Master` / `Remove` (`409` if locked).
3. **Preview & Bulk Apply Modal:** Select target sections in that `(Branch, Year, Sem)` → click **Preview Apply** (`dry_run=true`) → inspect exact diff (`Create`, `Update`, `Skip Overridden`, `Locked by Published Timetable`) → click **Confirm Apply** (`dry_run=false`).
4. **Section Period Allocation & Lower-Bound Capacity Bar:** Displays section assignments with inline `weekly_periods`/`block_size` edit, `Overridden` pill + `Reset to Default` button, `Published Lock` shield badge, and `Lower-Bound Capacity` bar + non-blocking feasibility warnings.

---

## 6. Revised Implementation Order & P0/P2 Dependencies

**Placement in Master Roadmap:**  
`P0 (Correctness & Transactions)` → `P1 (Completed)` → **`CP-1` & `CP-2` & `CP-3` (Curriculum Foundation)** → `P2 (Co-Teaching, DA/LIB, Lab-Alloc Flag)` → **`CP-4` (Post-P2 Curriculum Integration & SVCE End-to-End Validation)** → `P3 (Sequential Generation)` → `P4–P7`.

| Subphase | Scope | Depends On | Complexity |
| :--- | :--- | :--- | :--- |
| **`CP-1`** | `CurriculumModel`, `CurriculumSubjectModel`, `regulation`, `overridden_fields_json`, `revision`, Alembic migration, curriculum CRUD, `PUT /course-assignments/{id}` P0.3/P0.4 guard + reset endpoint | **P0.2, P0.3, P0.4, P1** | **Medium** |
| **`CP-2`** | Lower-bound capacity summary endpoint + warnings, `POST /curricula/{id}/apply` (`dry_run` preview + P0.4 transactional apply) | **CP-1, P0.6** | **Medium** |
| **`CP-3`** | Unified `Curriculum & Periods` tab in `AcademicPage.tsx` (cascade filters, inline editors, preview/apply modal, capacity bar, reset buttons) | **CP-1, CP-2** | **Medium** |
| **`CP-4`** | Wire `default_requires_faculty` (`DA`/`LIB`) & co-teaching preservation into curriculum apply + fresh isolated SVCE `CSE-A..G` generation & independent validation | **CP-3 + P2** | **Low–Medium** |

### Migration Strategy
- Additive Alembic migration on backup-verified DB (`PRAGMA foreign_keys=ON` via P0.2): creates `curricula` and `curriculum_subjects`, adds nullable `regulation` on `academic_years`, adds `curriculum_subject_id=NULL`, `overridden_fields_json="[]"`, `applied_curriculum_revision=NULL` on `course_assignments`. Zero legacy data or published timetables are modified.

---

## 7. Expanded Testing & Acceptance Criteria

### Required Test Suite (`tests/test_curriculum_management.py`)
1. Cross-branch curriculum application rejection (`400` when applying `CSE` curriculum to `ECE` section, or mismatched year/sem/regulation).
2. Shared subjects (`MA23ABS201` / `SUB_MATH`) with different `default_weekly_periods` across `CSE` and `ECE` curricula.
3. Multiple regulations (`R20` vs `R23`) and semesters (`Sem 3` vs `Sem 5`) isolated cleanly.
4. Default propagation + field-level override preservation (`weekly_periods` overridden while `block_size` still updates, `faculty_id` preserved, reset-to-default works).
5. Bulk apply `dry_run=true` preview accuracy + transactional rollback on mid-batch error (`dry_run=false`).
6. Duplicate `(section_id, batch_id, subject_id)` prevention during bulk apply and manual creation.
7. Parallel batches sharing faculty: `whole + max(batch) <= T` triggers warning (not false rejection) and CP-SAT enforces `H2`.
8. Post-P2 (`CP-4`): `requires_faculty=False` (`DA`/`LIB`) and `co_faculty_ids` (`BEEE`/`EEEWS`) preserved across curriculum apply.
9. Legacy data preservation: existing assignments with `curriculum_subject_id=NULL` and historical published timetables remain intact after migration and curriculum edits.
10. Published timetable protection: scheduling-relevant updates/resets return `409`; harmless metadata edits (`CurriculumModel.name`, `SubjectModel.name`) succeed.
11. Concurrent curriculum bulk-apply + timetable publication under P0.4 lock (no lost updates or conflicting publishes).
12. Existing joint-generation regression (`pytest` full suite passes).
13. **Fresh SVCE `CSE-A` through `CSE-G` Validation (`CP-4`):** Re-run isolated SVCE curriculum setup → bulk apply → `CSE-E` override → joint CP-SAT generation + independent `TimetableValidator` check (no historical `217/217` result assumed without fresh execution).

### Acceptance Criteria
- All 13 test scenarios + existing test suite pass; `npm run build` passes.
- `academic_timetable.db` upgrades cleanly without losing existing records or published timetables.

---

## 8. Mandatory Implementation Safeguards (Approved Gate Requirements)

1. **Stale-Preview Protection (`409 Conflict`):** `POST /api/v1/academic/curricula/{id}/apply` with `dry_run=true` returns `expected_curriculum_revision` and an `assignment_state_hash` (or preview token) over target sections' assignments and publication state; `dry_run=false` must supply these values and reject outdated previews with **`409 Conflict`** inside the P0.4 lock.
2. **Archive Instead of Destructive Deletion:** Curricula that have been applied to sections or referenced historically must be archived (`is_active = False` / `archived_at`) rather than hard-deleted, preserving auditability.
3. **Immutable Historical Assignment Snapshots:** Published `Timetable` / `TimetableEntry` records must preserve immutable assignment requirements (persisting/snapshotting scheduled `weekly_periods`, `block_size`, `subject_id`, `section_id`, `batch_id`, `faculty_ids` rather than relying solely on `CurriculumModel.revision`).
4. **Strict `weekly_periods` & `block_size` Validation:** Validate `weekly_periods > 0`, `block_size > 0`, `weekly_periods % block_size == 0`, and grid compatibility (e.g., `block_size` fits within at least one contiguous non-break segment of `TimeGridConfig`).
5. **Preserve Legacy Duplicate Assignments:** Do not auto-delete or merge existing legacy duplicate assignments (such as `SEC_CSE_3A` `SUB_MATH` in `academic_timetable.db`); verify legitimate multi-assignment scenarios (e.g., distinct batches or distinct components) before enforcing uniqueness.
6. **Missing Batch Configuration Protection:** When `applies_to_all_batches=True` and a target section has `0` `BatchModel` rows, explicitly reject or report `missing_batches` in preview/apply — **never** silently convert batch practicals into whole-section (`batch_id=None`) practicals.
7. **Pre-P2 Feature Guard (`CP-1`–`CP-3`):** Reject/block setting `default_requires_faculty=False` or co-teaching assignments during `CP-1`–`CP-3` until **P2** completes and wires `requires_faculty` / `co_faculty_ids` into `backend/` and `optimizer/`.
8. **Safeguard Regression Tests:** Add automated tests covering stale-preview `409` rejection, curriculum archiving, immutable historical snapshots after template edits, grid-incompatible `block_size` rejection, legacy duplicate preservation, missing-batch rejection on expansion, and pre-P2 `requires_faculty=False` guard.

---

**Waiting for explicit authorization after the P0 integrated acceptance gate is completed before starting CP-1.**
