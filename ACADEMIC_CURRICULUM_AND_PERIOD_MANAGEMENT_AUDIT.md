# Academic Curriculum & Weekly Period Management — Technical Audit

**Date:** 2026-12-10  
**Scope:** Read-only architectural audit of `backend/`, `optimizer/`, `frontend/`, `alembic/`, and `academic_timetable.db` against Requirement 1 (*Configurable Weekly Subject Periods*) and Requirement 2 (*Branch-Wise, Year-Wise & Semester-Wise Curriculum Management*).  
**Workspace Note:** Inspection was performed while `PHASE_P0_CORRECTNESS_IMPLEMENTATION_PLAN.md` is pending approval (`git` repo not initialized; `academic_timetable.db` at Alembic `52a81d0ff471`). No files or database records were modified.

---

## 1. Executive Summary

1. **Weekly Period Requirements (Requirement 1):** The backend database (`CourseAssignmentModel`) and REST API (`PUT /api/v1/academic/course-assignments/{id}`) **already store and update** `weekly_periods` and `block_size`, and `academicApi.updateCourseAssignment()` exists in the frontend API client. However, the UI (`AcademicPage.tsx`) exposes **no Edit control** for assignments, **no weekly capacity calculator**, **no bulk section application**, **no curriculum-level defaults**, and `AcademicService.update_course_assignment()` **fails to guard against modifying assignments referenced by active published timetables**.
2. **Branch / Year / Semester Curriculum (Requirement 2):** `SubjectModel` is a **flat global catalog** (`code` unique, no `department_id`, `regulation`, `year_number`, or `semester`). `AcademicYearModel` models `(department_id, year_number, semester, academic_term)`, and `CourseAssignmentModel` binds subjects to sections, so curriculum structure exists only **indirectly** through existing section assignments. There is **no** Regulation entity, **no** reusable Curriculum Template, and **no** filtered Curriculum view.

---

## 2. Current Implementation & Code Evidence

| Area | Current State | Evidence (File / Symbol) |
| :--- | :--- | :--- |
| **Subject Master** | Global table (`id`, `code` unique, `name`, `subject_type`, `required_lab_type`); no branch/year/sem/regulation | [models.py#L115-L126](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py#L115-L126) |
| **Academic Year** | `(department_id, year_number, semester, academic_term)` with unique constraint `uq_academic_year_term`; no `regulation` | [models.py#L39-L54](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py#L39-L54) |
| **Weekly Periods & Blocks** | Stored per `(subject_id, section_id, batch_id)` in `CourseAssignmentModel.weekly_periods` and `block_size` | [models.py#L185-L205](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py#L185-L205) |
| **Session Decomposition** | `num_blocks = weekly_periods // block_size` creates `SchedulableSession` units | [preprocessor.py#L148-L180](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/optimizer/preprocessor.py#L148-L180) |
| **Backend Assignment Update** | `PUT /api/v1/academic/course-assignments/{id}` validates divisibility & duplicates, **but lacks published-timetable lock check** | [academic_service.py#L365-L380](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/services/academic_service.py#L365-L380) |
| **Adapter Loading** | Loads `CourseAssignmentModel` scoped by `AcademicYearModel` (`academic_term` / `academic_year_id`) | [adapter.py#L113-L235](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/adapter.py#L113-L235) |
| **Frontend Subject & Assignment UI** | `Subjects` tab shows global list; `Assignments` tab has Create + Delete only (no Edit, no capacity bar, no bulk apply, no branch/year/sem filter) | [AcademicPage.tsx#L530-L715](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/frontend/src/pages/AcademicPage.tsx#L530-L715) |

---

## 3. Answers to Investigation Questions

### 3.1 Requirement 1 — Configurable Weekly Subject Periods
1. **Does DB store weekly periods?** Yes — `CourseAssignmentModel.weekly_periods` and `block_size`.
2. **Where are frequency & duration defined?** `weekly_periods` and `block_size` on `CourseAssignmentModel`; session frequency is implicitly `weekly_periods // block_size`.
3. **How does the optimizer convert them?** `DataPreprocessor.generate_sessions()` splits each assignment into `weekly_periods // block_size` atomic `SchedulableSession`s of `duration = block_size`.
4. **Does backend support updating?** Yes (`PUT /api/v1/academic/course-assignments/{id}`), though `academicApi.updateCourseAssignment()` is unused in UI.
5. **Frontend, backend, or both?** **Both** — frontend lacks inline edit, capacity indicator, and bulk apply; backend lacks curriculum defaults, section-capacity pre-check, bulk-apply endpoint, and published-timetable guard on `update_course_assignment()`.
6. **Can we reuse `CourseAssignmentModel`?** **Yes.** Keeping `CourseAssignmentModel` as the scheduling contract avoids duplicating optimizer/adapter/entry relationships (`TimetableEntryModel.assignment_id`).
7. **Defaults vs. overrides:** Store defaults on a `CurriculumSubject` record and link `CourseAssignmentModel.curriculum_subject_id` (nullable) + `is_overridden: bool`.
8. **Weekly capacity with parallel batches:** Whole-section sessions (`batch_id=None`) consume `weekly_periods` from the section's `teachable_periods`. Batch-specific sessions (`batch_id != None`) run in parallel across batches; thus a section's student-facing weekly load is `sum(whole_section_periods) + max_over_batches(batch_periods)` (assuming disjoint batches run concurrently, e.g., `CHE LAB` for `B1` + `CE LAB` for `B2` = `4` student periods, not `8`!).
9. **Changes affecting published timetables:** Under P0.3/P0.4 invariants, `update_course_assignment()` must return `409 Conflict` if `TimetableEntryModel` rows in an active published timetable reference that assignment (unless explicitly unpublishing/regenerating).
10. **Required changes:** Additive curriculum tables + `CourseAssignmentModel` link columns, capacity & bulk-apply endpoints, `update_course_assignment` published guard, and unified UI.

### 3.2 Requirement 2 — Branch, Year & Semester Curriculum Management
1. **Current subject associations:** None directly on `SubjectModel`; only indirect via `CourseAssignmentModel -> SectionModel -> AcademicYearModel -> DepartmentModel`.
2. **Global vs. department-specific:** `SubjectModel` is global (`code` unique).
3. **Does DB support branch/semester curriculum separation?** Only for sections that already have `CourseAssignment` rows; empty/new semesters have no curriculum definition.
4. **Can frontend filtering alone solve it?** **No.** Filtering `subjects` without a curriculum mapping cannot show which subjects belong to `CSE - II Year - Sem 3 - R23`, nor store regulation-specific default `weekly_periods` / `block_size`.
5. **Is a dedicated curriculum mapping needed?** **Yes** — `CurriculumModel` + `CurriculumSubjectModel` (referencing the existing `SubjectModel` master).
6. **Regulation representation:** `regulation` field (e.g., `R20`, `R23`) on `CurriculumModel` (and optional `regulation` on `AcademicYearModel`), with `UniqueConstraint("department_id", "regulation", "year_number", "semester")`.
7. **Applying templates without duplicates:** Bulk-apply checks `(section_id, batch_id, subject_id)` and upserts/skips existing non-overridden rows, respecting P1's duplicate guard.
8. **Shared subjects across departments:** Reused via `SubjectModel` (`MA23ABS201` referenced by both `CSE` and `ECE` `CurriculumSubject` rows), preserving global `FacultyEligibilityModel` without duplicating subject codes.
9. **Preserving existing data & published timetables:** Additive Alembic migration (`curriculum_subject_id` nullable on `course_assignments`); existing assignments and published `timetables` remain 100% valid with `curriculum_subject_id = NULL`.

---

## 4. Architectural Gaps Summary

1. **Missing Curriculum Hierarchy & Regulation Context:** No `Curriculum` / `CurriculumSubject` model linking `(Department, Regulation, Year, Semester)` → `Subject` + default periods/blocks.
2. **Missing Weekly Capacity Validation:** No pre-generation check comparing section student-facing periods against `len(days) * (periods_per_day - len(break_periods))` (e.g. `30` or `36`).
3. **Missing Published-Schedule Guard on `update_course_assignment()`:** `delete_course_assignment` blocks with `409`, but `update_course_assignment` can currently mutate `weekly_periods`/`block_size` of a published assignment.
4. **Missing Bulk Operations & UI Controls:** No bulk curriculum-to-sections apply, no inline `weekly_periods`/`block_size` editor, and no branch/year/semester curriculum filter in `AcademicPage.tsx`.
