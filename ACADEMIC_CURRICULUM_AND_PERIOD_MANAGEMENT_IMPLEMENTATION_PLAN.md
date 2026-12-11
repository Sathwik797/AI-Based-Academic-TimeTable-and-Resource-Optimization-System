# Academic Curriculum & Weekly Period Management — Implementation Plan

**Date:** 2026-12-10  
**Status:** **Read-Only Planning Deliverable — Awaiting Explicit Approval**  
**Recommended Approach:** **Approach C — Hybrid Architecture** (retain global `SubjectModel` + `CourseAssignmentModel`, add `CurriculumModel` & `CurriculumSubjectModel` + weekly capacity & bulk-apply workflows).

---

## 1. Architecture Evaluation (Approaches A, B, and C)

| Criterion | Approach A (Extend Existing Only) | Approach B (Full Curriculum Rewrite) | Approach C (Hybrid — **Recommended**) |
| :--- | :--- | :--- | :--- |
| **Database Design** | Minimal (`regulation` on `AcademicYear`); no template table | Replaces `CourseAssignment` with `Curriculum` + `Allocation` | Additive `CurriculumModel` + `CurriculumSubjectModel`; `CourseAssignmentModel` preserved |
| **Data Duplication** | High (must re-enter subjects/periods for every section) | Low | Low (templates define defaults once; shared `SubjectModel` reused) |
| **Implementation Complexity** | Low | High (rewrites adapter, validator, editor, P0.1–P0.5) | **Medium** (additive tables + service + UI) |
| **Maintainability** | Poor at multi-branch scale | Good long-term, high short-term churn | **High** (clean separation: catalog → curriculum → section contract) |
| **Scalability** | Weak for 4+ branches × 4 years | Strong | **Strong** (bulk apply across all sections of a year/branch) |
| **Optimizer Compatibility** | 100% | Breaks `CourseAssignment` & `TimetableEntryModel.assignment_id` | **100%** (optimizer & P0.1–P0.5 contracts untouched) |
| **Migration Risks** | Very low | High (FK rewrite on published `timetables`) | **Very Low** (nullable `curriculum_subject_id` on `course_assignments`) |
| **Existing Preservation** | Preserved | High regression risk | **100% preserved** |
| **Admin Experience** | Tedious manual per-section entry | Clean | **Clean** (branch/reg/year/sem filter + defaults + overrides + capacity bar) |

**Why Approach C:** It delivers full Regulation/Branch/Year/Semester curriculum templates, default periods, section overrides, and shared-subject reuse **without** disrupting `DatabaseAdapter`, `TimetableOptimizer`, `TimetableEntryModel.assignment_id`, or Codex's `P0.1–P0.5` invariants.

---

## 2. Database Relationships (Current vs. Proposed Hybrid)

### Current Relationships
`DepartmentModel` → `AcademicYearModel (dept, year, sem, term)` → `SectionModel` → `CourseAssignmentModel (subject_id, section_id, batch_id, faculty_id, weekly_periods, block_size)` ← `SubjectModel (global)`.

### Proposed Additive Relationships (Hybrid)
1. **`CurriculumModel (`curricula`)`:**
   - `id`, `department_id` (FK `departments.id`), `regulation` (`String(32)`, e.g. `"R23"`), `year_number` (`Integer`), `semester` (`Integer`), `name` (`String(128)`), `is_active` (`Boolean`).
   - `UniqueConstraint("department_id", "regulation", "year_number", "semester", name="uq_curriculum_dept_reg_yr_sem")`.
2. **`CurriculumSubjectModel (`curriculum_subjects`)`:**
   - `id`, `curriculum_id` (FK `curricula.id`), `subject_id` (FK `subjects.id`), `default_weekly_periods` (`Integer`), `default_block_size` (`Integer`, default `1`), `is_parallel_batch` (`Boolean`, default `False`), `requires_faculty` (`Boolean`, default `True`), `activity_kind` (`String(32)`, e.g. `"THEORY" | "PRACTICAL" | "ACTIVITY"`).
   - `UniqueConstraint("curriculum_id", "subject_id", name="uq_curriculum_subject")`.
3. **Additive Columns on Existing Models:**
   - `AcademicYearModel`: `regulation` (`String(32)`, nullable, default `None` for legacy rows).
   - `CourseAssignmentModel`: `curriculum_subject_id` (FK `curriculum_subjects.id`, nullable), `is_overridden` (`Boolean`, default `False`, nullable=False).

---

## 3. Frontend Design Plan (Integrated into `AcademicPage.tsx`)

- **Evaluation (Separate Page vs. Separate Tabs vs. Unified Interface):**
  - A **Unified Curriculum & Period Allocation Tab** inside `AcademicPage.tsx` (alongside existing `Sections & Classrooms`, `Faculty & Availability`, `Shared Laboratories`, and `Curriculum Subjects` master) is recommended over a separate sidebar page. It preserves the existing `slate-900` navy sidebar and `indigo-600` violet accent while keeping the workflow in one place:
    1. **Top Filter Bar:** Cascading selectors for `Department/Branch` → `Regulation` → `Study Year` → `Semester` → `Target Section(s) / Apply Scope`.
    2. **Curriculum Template Panel:** Displays only subjects mapped to that `(Branch, Regulation, Year, Sem)`, with inline editable `default_weekly_periods`, `default_block_size`, `requires_faculty`, and `Add Subject from Catalog` / `Remove` actions, plus a **"Apply Curriculum to Sections"** bulk button.
    3. **Section Period Allocation & Capacity Panel:** Shows per-section `CourseAssignment` rows with inline `weekly_periods` & `block_size` editors, `Overridden` vs. `From Curriculum` badge, faculty mode (`Auto` / `Pinned`), and a live **Weekly Capacity Bar** (`Allocated / Available / Remaining`, e.g., `36 / 36` or `30 / 30`), accounting for parallel batches (`whole_periods + max(batch_periods)`).
    4. **Published Protection Banner:** Locked rows show a shield badge and return `409 Conflict` if edited while an active published timetable depends on them.

---

## 4. Example API Contracts

1. **`POST /api/v1/academic/curricula`**
   ```json
   { "id": "CUR_CSE_R23_Y1_S2", "department_id": "DEP_CSE", "regulation": "R23", "year_number": 1, "semester": 2, "name": "CSE R23 I-II" }
   ```
2. **`POST /api/v1/academic/curricula/{curriculum_id}/subjects`**
   ```json
   { "id": "CS_CSE_DS", "subject_id": "SUB_CS23AES201", "default_weekly_periods": 4, "default_block_size": 1, "is_parallel_batch": false, "requires_faculty": true }
   ```
3. **`POST /api/v1/academic/curricula/{curriculum_id}/apply`** (Bulk Apply to Sections)
   ```json
   { "section_ids": ["SEC_CSE_A", "SEC_CSE_B"], "overwrite_non_overridden": true }
   ```
   Response: `{ "created": 18, "updated": 0, "skipped_overridden": 2, "skipped_published_locked": 0, "warnings": [] }`
4. **`GET /api/v1/academic/sections/{section_id}/period-summary?config_id=CONFIG_DEFAULT`**
   Response: `{ "section_id": "SEC_CSE_A", "teachable_capacity": 36, "whole_section_periods": 32, "parallel_batch_periods": 4, "effective_student_periods": 36, "remaining_periods": 0, "is_over_allocated": false }`

---

## 5. Phased Implementation Roadmap (Integrated After P0 & P1)

> **Roadmap Placement:** Integrate right after **P0** (correctness/transaction coordinator) and **P1** (completed CRUD) as **Phase P1.5 / Curriculum Foundation** (or alongside **P2** Phase D DB wiring), so **P3** (Sequential Generation) and **P4** (SVCE DB Import) immediately benefit from clean `CSE R23 I-II` curriculum templates!

### Phase CP-1 — Curriculum Schema, Migration & Published-Assignment Update Guard
1. **Existing functionality:** `SubjectModel`, `AcademicYearModel`, `CourseAssignmentModel`, `PUT /course-assignments/{id}`.
2. **Confirmed missing:** `CurriculumModel`, `CurriculumSubjectModel`, `regulation`, `curriculum_subject_id`, `is_overridden`, and published-timetable guard on `update_course_assignment()`.
3. **Root cause & refs:** `backend/models.py#L115-L205`, `backend/services/academic_service.py#L365-L380`.
4. **Proposed solution:** Add `CurriculumModel`, `CurriculumSubjectModel`, nullable `regulation` on `AcademicYearModel`, nullable `curriculum_subject_id` + `is_overridden` on `CourseAssignmentModel`; add P0.3/P0.4 published-timetable lock check inside `update_course_assignment()`.
5. **DB schema changes:** 2 new tables (`curricula`, `curriculum_subjects`) + 3 additive columns.
6. **Migration strategy:** Single additive Alembic revision (`op.create_table`, `op.add_column` with server defaults); existing `academic_timetable.db` rows preserved with `curriculum_subject_id=NULL, is_overridden=False`.
7. **Backend/API changes:** CRUD endpoints for `/curricula` and `/curricula/{id}/subjects` + `409` guard on `PUT /course-assignments/{id}`.
8. **Optimizer/Validator:** None required (reads `CourseAssignmentModel` via `DatabaseAdapter` unchanged).
9. **Frontend:** None in CP-1 (types only if desired).
10. **Files:** `backend/models.py`, `alembic/versions/*`, `backend/schemas.py`, `backend/services/academic_service.py`, `backend/api/v1/academic.py`.
11. **Dependencies:** **P0.2** (Alembic URL unification & FK pragma), **P0.3/P0.4** (published lock helper), **P1** (CRUD base).
12. **Regression risks:** Legacy assignments with `curriculum_subject_id=NULL` must remain editable when unpublished.
13. **Tests:** Migration upgrade/downgrade test, curriculum CRUD tests, `409` guard test when updating `weekly_periods` of a published assignment.
14. **Acceptance criteria:** Alembic upgrades cleanly on backup of `academic_timetable.db`; published assignment updates return `409`.
15. **Complexity:** **Low–Medium**.

### Phase CP-2 — Weekly Capacity Calculator & Bulk Curriculum Application API
1. **Existing functionality:** `TimeGridConfig` stored in `ConstraintConfigurationModel`, `DataPreprocessor.validate_inputs()`.
2. **Confirmed missing:** Pre-generation section capacity summary (`available`, `allocated`, `remaining`, over-allocation detection) and bulk curriculum-to-section apply endpoint.
3. **Root cause & refs:** No capacity endpoint in `backend/api/v1/academic.py`; `CourseAssignment` creation is one-by-one.
4. **Proposed solution:** Add `CurriculumService.get_section_period_summary()` (using `whole + max(batch)` formula) and `CurriculumService.apply_curriculum_to_sections()` (skipping `is_overridden=True` and published-locked sections, validating over-allocation before committing).
5. **DB schema:** None (uses CP-1 tables).
6. **Migration:** None.
7. **Backend/API:** `GET /academic/sections/{id}/period-summary`, `POST /academic/curricula/{id}/apply`.
8. **Optimizer/Validator:** None (pre-generation validation complements `H1`/`H5`).
9. **Frontend:** API client methods in `academicApi.ts`.
10. **Files:** `backend/services/academic_service.py` (or `curriculum_service.py`), `backend/api/v1/academic.py`, `backend/schemas.py`, `frontend/src/api/academicApi.ts`.
11. **Dependencies:** CP-1, P0.6 (`TimeGridConfig` resolution).
12. **Regression risks:** Incorrect batch summing could falsely flag `CHE/CE LAB` (`2×2h` parallel) as `8` instead of `4` periods.
13. **Tests:** Parallel batch capacity math test, over-allocation warning/rejection test, idempotent bulk apply test (preserving `is_overridden=True` and skipping published sections).
14. **Acceptance criteria:** Capacity summary matches SVCE `36/36` periods accurately; bulk apply creates zero duplicate assignments.
15. **Complexity:** **Medium**.

### Phase CP-3 — Unified Frontend Curriculum & Period Allocation UI
1. **Existing functionality:** `AcademicPage.tsx` (`Subjects` and `Course Assignments` tabs).
2. **Confirmed missing:** Branch/Regulation/Year/Semester cascade selectors, curriculum template editor, inline `weekly_periods`/`block_size` edit, capacity bar, bulk apply modal.
3. **Root cause & refs:** `frontend/src/pages/AcademicPage.tsx`.
4. **Proposed solution:** Add a `Curriculum & Periods` tab in `AcademicPage.tsx` with cascading filters, inline period/block editing (`academicApi.updateCourseAssignment`), live capacity progress bar, bulk apply button, and `409` lock indicators.
5. **DB / Backend / Optimizer:** None.
6. **Frontend changes:** `frontend/src/types/index.ts`, `frontend/src/api/academicApi.ts`, `frontend/src/pages/AcademicPage.tsx`.
7. **Files:** Above 3 frontend files.
8. **Dependencies:** CP-1, CP-2.
9. **Regression risks:** Breaking existing `Sections`, `Faculty`, `Labs`, `Subjects` tabs; mitigate by keeping existing tabs intact.
10. **Tests:** `npm run build` (`tsc -b && vite build`) + manual UI verification across empty/populated/over-allocated/published states.
11. **Acceptance criteria:** Admin can create `CSE R23 I-II`, edit subject periods, bulk-apply to `CSE-A..G`, override one section, and see live `36/36` capacity without errors.
12. **Complexity:** **Medium**.

### Phase CP-4 — SVCE Template Validation & End-to-End Regression Gate
1. **Existing functionality:** `INSTITUTION_REFERENCE_DATASET.json`, `test_phase_p1_crud.py`.
2. **Proposed solution:** Verify end-to-end flow on an isolated test DB: define SVCE `CSE R23 I-II` curriculum (`36` periods), bulk-apply to `CSE-A..G`, apply `CSE-E` override (`CHE=3, DA=3`), verify `0` over-allocation, and confirm joint CP-SAT generation still succeeds (`217/217`, `0` violations).
3. **Dependencies:** CP-1–CP-3, P2 (for `co_faculty_ids` & `requires_faculty=False` DB wiring).
4. **Tests:** Full `pytest` suite + frontend build.
5. **Complexity:** **Low**.

---

## 6. Recommended Conclusion

**Approach C (Hybrid Architecture)** integrated right after **P0** and **P1** (alongside **P2**) is the cleanest, lowest-risk path: it preserves the proven `optimizer/` core and P0 invariants while giving administrators full Branch/Regulation/Year/Semester curriculum templates, inline weekly period controls, parallel-batch-aware capacity checks, and safe published-timetable protection.

**Stopping here per instructions — awaiting your review and explicit approval before any implementation.**
