# Production-Readiness Audit & Implementation Roadmap

**System:** AI-Based Academic Timetable & Resource Optimization System  
**Stack:** FastAPI, SQLAlchemy ORM, Alembic, Pydantic, Google OR-Tools CP-SAT, React + TypeScript + Tailwind CSS v4  
**Date:** 2026-12-07  
**Audit Scope:** Read-only inspection of `optimizer/`, `backend/`, `alembic/`, `frontend/`, `tests/`, `academic_timetable.db`, `INSTITUTION_REFERENCE_DATASET.json`, and Phase D/E reports. **No code or database files were modified.**

---

## 1. Executive Summary

The core optimization engine (`optimizer/`) is mature and verified (`57` passing pytest tests, plus proven `100%` conflict-free SVCE `CSE-A` (`31/31`) and joint `CSE-A..G` (`217/217`) schedules in `experiments/results/svce_validation.db`). However, **the web application (`backend/` + `frontend/` + `academic_timetable.db`) lags behind the optimizer**:

1. **Academic CRUD is incomplete:** Only `GET`/`POST` exist for most entities (`DELETE` exists only for `faculty-eligibility`); there is no `PUT`/`DELETE` for faculty workload limits, availability slots, subjects, sections, or duplicate course assignments.
2. **Phase D features are not wired to the web stack:** Co-teaching (`co_faculty_ids`), no-faculty reservations (`requires_faculty=False` for `DA`/`LIB`), and optional lab-room allocation (`allocate_lab_rooms=False`) work in `optimizer/` and CLI scripts, but have **no** database columns, adapter logic, API schemas, or UI controls.
3. **Sequential section-wise generation (`CSE-A` → `CSE-B` → ... → `CSE-G`) is not yet supported:** `DatabaseAdapter.load_external_commitments()` currently scopes only by `academic_year_id`, not `section_id`, and lacks transaction-safe publishing locks.
4. **Live DB (`academic_timetable.db`) still holds demo data** (`4` sections + `1` duplicate `SUB_MATH` assignment), not the SVCE `CSE-A..G` dataset.
5. **Exports (PDF/Excel/CSV/Print), Authentication/RBAC, and Large-Scale (`20+` sections) model-building optimization** are missing.

---

## 2. Current Architecture Overview

- **Optimizer Core (`optimizer/`):** `DataPreprocessor`, `HardConstraintBuilder`, `SoftConstraintBuilder`, `TimetableOptimizer`, `TimetableValidator`, `ScheduleEvaluator`, `InfeasibilityDiagnoser`, `GreedyBaselineScheduler`.
- **Database & Adapter (`backend/`):** 15-table SQLAlchemy schema ([models.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py)), Alembic migrations (`alembic/versions/`), and [DatabaseAdapter](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/adapter.py) translating ORM rows into `optimizer.models`.
- **REST API (`backend/api/v1/`):** Modular FastAPI routers under `/api/v1/academic/*` ([academic.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/api/v1/academic.py)) and `/api/v1/timetable/*` ([timetable.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/api/v1/timetable.py)), backed by [AcademicService](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/services/academic_service.py), [GeneratorService](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/services/generator_service.py), and [TimetableService](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/services/timetable_service.py).
- **Frontend (`frontend/src/`):** React 19 + TypeScript + Tailwind CSS v4 + Recharts across 6 pages (`DashboardPage`, `AcademicPage`, `GeneratorPage`, `TimetableViewerPage`, `ManualEditorPage`, `ReportsPage`).

---

## 3. Feature Status Matrix

| Feature Area | Status | Notes |
| :--- | :--- | :--- |
| CP-SAT Core (`H1–H13`, `S1–S8`, Workload, Diagnostics, Partial) | **Implemented** | Verified by `57` pytest tests |
| Phase D Optimizer (`co_faculty_ids`, `requires_faculty=False`, `allocate_lab_rooms=False`) | **Implemented (Optimizer Only)** | Verified in `optimizer/` & `run_svce_validation.py`; **Missing** in `backend/` & `frontend/` |
| Academic Data CRUD (`GET`/`POST` + Faculty UI + Eligibility Add/Revoke) | **Partially Implemented** | Missing `PUT`/`DELETE` for 9/10 entities, Availability UI, and Setup forms |
| Cross-Branch Commitment Locking (`academic_year_id`) | **Implemented** | `DatabaseAdapter.load_external_commitments()` |
| Sequential Section-Wise Generation (`CSE-A` → `CSE-G`) | **Missing** | Needs `section_id` scoping, co-teaching commitment loading, & publish locking |
| SVCE `CSE-A..G` Live DB Integration | **Missing** | Validated in `svce_validation.db`; live `academic_timetable.db` still has demo data |
| Timetable Viewing (Section / Faculty / Lab / Dept) | **Implemented** | `TimetableViewerPage.tsx` + `TimetableService` (single-faculty cell display only) |
| Timetable Export (PDF / Excel / CSV / Print) | **Missing** | No export endpoints or UI print/download buttons |
| Authentication & Role-Based Access (`Admin` / `Faculty`) | **Missing** | All API routes & UI pages are unauthenticated |
| Large-Scale CP-SAT (`20+` / `40+` sections) | **Partially Implemented** | `UNKNOWN` at 30s limit on 320/640 sessions due to Python model-build time |

---

## 4. Evidence from Actual Files, Functions, Routes & Tables

### 4.1 Academic CRUD Audit (`backend/api/v1/academic.py` & `frontend/src/pages/AcademicPage.tsx`)
| Entity | API Create | API Read | API Update | API Delete | Frontend UI |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Departments | `POST /departments` | `GET /departments` | Missing | Missing | Read-only (dropdowns) |
| Academic Years | `POST /academic-years` | `GET /academic-years` | Missing | Missing | Read-only (dropdowns) |
| Classrooms | `POST /classrooms` | `GET /classrooms` | Missing | Missing | Read-only table |
| Sections | `POST /sections` | `GET /sections` | Missing | Missing | Read-only table |
| Laboratories | `POST /laboratories` | `GET /laboratories` | Missing | Missing | Read-only table |
| Subjects | `POST /subjects` | `GET /subjects` | Missing | Missing | Read-only table |
| Faculty | `POST /faculty` | `GET /faculty` | **Missing** (cannot edit workload) | Missing | Create + Read (`AcademicPage.tsx`) |
| Faculty Eligibility | `POST /faculty-eligibility` | `GET /faculty-eligibility` | N/A | `DELETE /faculty-eligibility/{id}` | Create + Revoke (`×`) |
| Faculty Availability | `POST /faculty-availability` | `GET /faculty-availability` | Missing | **Missing** | **Missing completely** |
| Course Assignments | `POST /course-assignments` | `GET /course-assignments` | **Missing** | **Missing** | Create + Read only |

### 4.2 Sequential Generation & Phase D Evidence
- `DatabaseAdapter.load_external_commitments()` ([adapter.py#L47-L88](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/adapter.py#L47-L88)) filters `TimetableModel.is_published == True` and skips `exclude_academic_year_id`, reading `effective_fac_id = e.faculty_id or e.assignment.faculty_id`. It has **no** `exclude_section_ids` filter and **no** co-teaching `co_faculty_ids` support.
- `CourseAssignmentModel` ([models.py#L185-L205](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py#L185-L205)) and `TimetableEntryModel` ([models.py#L249-L267](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/models.py#L249-L267)) store only a single `faculty_id` and lack `requires_faculty`.
- `OptimizationTriggerRequest` ([schemas.py#L218](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/backend/schemas.py#L218)) has `academic_year_id`, not `section_id` or `allocate_lab_rooms`.

### 4.3 Live Database & Performance Evidence
- `academic_timetable.db` contains `4` demo sections (`CSE 3A/3B`, `ECE 3A/3B`), `0` batches, `None` faculty workload limits, and duplicate `('SEC_CSE_3A', None, 'SUB_MATH')` (`ASG_CSE3A_MTH` + `ASG_1795620793328`).
- Phase E benchmarks ([EXPERIMENTAL_BENCHMARK_REPORT.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/EXPERIMENTAL_BENCHMARK_REPORT.md)): `small_2s_10f` = `1.28s`, `medium_8s_25f` = `26.65s`, `large_20s_60f` = `85.85s` (`UNKNOWN` at 30s limit), `xlarge_40s_100f` = `225.95s` (`UNKNOWN`), and `minimal_gaps` showed a `3`-point `FEASIBLE` objective vs. evaluator difference (`13.0` vs `10`).

---

## 5. Critical Gaps and Risks

1. **Data Integrity Risk:** Lack of `DELETE` on `course_assignments` and `PUT` on `faculty` prevents admins from removing duplicate assignments or updating workload limits (`5`/day, `30`/week) via the UI.
2. **Race Condition in Sequential Publishing:** Without DB-level transaction locking / unique published-scope constraints, two concurrent `/timetable/generate` requests for `CSE-B` and `CSE-C` could read stale published commitments and create a faculty double-booking.
3. **Silent Data Loss if SVCE Is Imported Today:** Without Phase D DB/API wiring (`co_faculty_ids`, `requires_faculty`, `allocate_lab_rooms`), `BEEE`/`EEEWS` co-teaching and `DA`/`LIB` reservations cannot be represented in `academic_timetable.db`.
4. **Unprotected Endpoints:** Anyone on the network can mutate academic data or overwrite published timetables without authentication.

---

## 6. Recommended Implementation Phases

### Phase P1 — Complete Academic Data CRUD & Availability Management
- **Objective:** Full Create/Read/Update/Delete for all academic entities, especially faculty workload limits (`PATCH /faculty/{id}`), availability slots (`POST`/`DELETE /faculty-availability`), and duplicate course assignment removal (`DELETE /course-assignments/{id}`).
- **Existing Components to Reuse:** `AcademicService`, `backend/api/v1/academic.py`, `academicApi.ts`, `AcademicPage.tsx`.
- **Files Likely to Change:** `backend/schemas.py`, `backend/services/academic_service.py`, `backend/api/v1/academic.py`, `frontend/src/api/academicApi.ts`, `frontend/src/pages/AcademicPage.tsx`.
- **DB Changes:** Add `UniqueConstraint("section_id", "batch_id", "subject_id")` (or explicit validation check) to prevent duplicate assignments.
- **Backend/API Changes:** Add `PUT`/`PATCH` and `DELETE` endpoints for `faculty`, `faculty-availability`, `course-assignments`, `subjects`, `sections`, `classrooms`, `laboratories`, `departments`, `academic-years`, with referential-integrity guards (`409 Conflict` if referenced by published timetables).
- **Frontend Changes:** Add Faculty Availability grid/modal, Faculty workload edit modal, Course Assignment delete/edit actions, and Create/Edit/Delete forms for Sections, Classrooms, Labs, and Subjects.
- **Tests to Add:** CRUD + `404`/`409` tests in `tests/test_api.py` for faculty workload updates, availability add/delete, and duplicate assignment prevention/deletion.
- **Acceptance Criteria:** Admin can manage all 10 academic entities end-to-end from `AcademicPage.tsx` without touching SQLite directly.
- **Dependencies & Risks:** None; low risk if `409` guards protect active timetables.

### Phase P2 — Phase D DB, Adapter, API & UI Integration
- **Objective:** Persist and expose `co_faculty_ids`, `requires_faculty`, and `allocate_lab_rooms` across SQLAlchemy, FastAPI, and React.
- **Existing Components to Reuse:** `optimizer/` Phase D extensions, `DatabaseAdapter`, `TimetableService`, `GeneratorPage.tsx`, `TimetableGrid.tsx`.
- **Files Likely to Change:** `backend/models.py`, `alembic/versions/`, `backend/schemas.py`, `backend/adapter.py`, `backend/services/generator_service.py`, `backend/services/timetable_service.py`, `frontend/src/pages/AcademicPage.tsx`, `frontend/src/pages/GeneratorPage.tsx`, `frontend/src/components/timetable/TimetableGrid.tsx`.
- **DB Changes:** Alembic migration adding `co_faculty_ids_json` (or `course_assignment_co_faculty` / `timetable_entry_faculty` association tables) and `requires_faculty` (`Boolean`, default `True`) on `course_assignments`, plus `allocate_lab_rooms` (`Boolean`, default `True`) on `optimization_runs`.
- **Backend/API Changes:** Update `DatabaseAdapter.load_optimizer_inputs()`, `load_external_commitments()`, `GeneratorService.generate_timetable()`, and `TimetableService._build_grid_cell()` / `edit_timetable_entry()` to preserve all co-teaching faculty (`faculty_ids` & `faculty_names`) and handle `requires_faculty=False`.
- **Frontend Changes:** Co-faculty multi-select + `requires_faculty` toggle in `AcademicPage.tsx`; `allocate_lab_rooms` toggle in `GeneratorPage.tsx`; multi-faculty display in `TimetableGrid.tsx`.
- **Tests to Add:** API roundtrip tests for co-teaching persistence, `DA`/`LIB` persistence, and `allocate_lab_rooms=False` generation via `/api/v1/timetable/generate`.
- **Acceptance Criteria:** SVCE `CSE-A` (`BEEE`, `EEEWS`, `DA`, `LIB`) can be configured and generated through the REST API and viewed in the React UI.
- **Dependencies & Risks:** Depends on P1 for clean assignment editing; requires Alembic migration compatibility with both SQLite and PostgreSQL.

### Phase P3 — Sequential Section-Wise Generation & Transaction-Safe Publishing
- **Objective:** Support generating and publishing one section at a time (`CSE-A` → `CSE-B` → ... → `CSE-G`) while locking all previously published sections and their faculty commitments, alongside existing joint generation.
- **Existing Components to Reuse:** `DatabaseAdapter.load_external_commitments()`, `TimetableModel.is_published`, `TimetableOptimizer` (`external_faculty_blocks`).
- **Files Likely to Change:** `backend/models.py`, `alembic/versions/`, `backend/schemas.py`, `backend/adapter.py`, `backend/services/generator_service.py`, `backend/services/timetable_service.py`, `backend/api/v1/timetable.py`, `frontend/src/pages/GeneratorPage.tsx`.
- **DB Changes:** Add `section_id` (`ForeignKey("sections.id")`, nullable) to `timetables` and `generation_mode` (`"joint"` | `"sequential_section"`) to `optimization_runs`.
- **Backend/API Changes:**
  - Extend `OptimizationTriggerRequest` with `section_id: Optional[str] = None`, `publish: bool = False`, and `confirm_regenerate: bool = False`.
  - Update `DatabaseAdapter.load_optimizer_inputs()` and `load_external_commitments()` to filter by `section_id` when sequential mode is used, loading **all** other published sections' faculty (including co-teaching faculty!) in the same `academic_term` as `external_faculty_blocks`.
  - Add `POST /api/v1/timetable/{timetable_id}/publish` wrapped in a serialized DB transaction (`BEGIN IMMEDIATE` on SQLite / `SELECT ... FOR UPDATE` on PostgreSQL) that re-runs `TimetableValidator` against the latest published commitments right before flipping `is_published=True`, returning `409 Conflict` on concurrent clashes or unconfirmed regeneration.
- **Frontend Changes:** Section selector (`All Sections (Joint)` vs. `Single Section (Sequential)`), draft preview vs. explicit **Publish / Confirm** button, and published-section lock indicator in `GeneratorPage.tsx`.
- **Tests to Add:** Sequential `CSE-A` → `CSE-B` → `CSE-C` integration tests, faculty clash prevention across sections even with different subjects, co-teaching reservation across sections, regeneration authorization check, and concurrent publish conflict test.
- **Acceptance Criteria:** Generating `CSE-A`..`CSE-G` sequentially produces 7 immutable published timetables with `0` cross-section faculty conflicts, while joint generation continues to pass all existing tests.
- **Dependencies & Risks:** Depends on P2 (for co-teaching commitments). Risk: sequential order can make later sections infeasible if greedy choices in earlier sections exhaust a shared faculty's daily/weekly budget — `InfeasibilityDiagnoser` should surface cross-section commitments clearly.

### Phase P4 — Safe SVCE Institutional Database Migration / Import
- **Objective:** Cleanly migrate `academic_timetable.db` from demo data to the verified SVCE `I-II CSE` (`CSE-A`–`CSE-G`) dataset with backup and rollback.
- **Existing Components to Reuse:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json), [run_svce_validation.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/run_svce_validation.py).
- **Files Likely to Change:** New CLI script `backend/import_svce.py` (no schema change).
- **DB Changes:** None (uses P1–P3 schema).
- **Migration & Rollback Plan:**
  1. Snapshot `academic_timetable.db` → `academic_timetable.db.pre_svce.bak` (and `pg_dump` if PostgreSQL).
  2. Export current demo tables to JSON backup.
  3. Run idempotent transactional import of SVCE `DEP_CSE`, `AY_CSE_Y1_S2`, `CR_7201..7208`, `SEC_CSE_A..G`, `14` batches, `10` subjects + `DA`/`LIB`, `35` exact PDF faculty (`5`/day, `30`/week, `1` free/day), eligibilities, and `105` course assignments (`faculty_id` / `co_faculty_ids` / `requires_faculty`).
  4. Rollback: restore `.bak` file or `DELETE` SVCE term rows in reverse FK order.
- **Tests to Add:** Idempotent import test on an in-memory/temp SQLite DB + full Level 1 & Level 2 API generation test.
- **Acceptance Criteria:** Web app at `http://127.0.0.1:5173` displays and generates all 7 SVCE sections with `0` duplicate assignments.
- **Dependencies & Risks:** Depends on P2 (and P3 for sequential SVCE workflow).

### Phase P5 — Timetable Exports & Print Support
- **Objective:** Add downloadable PDF, Excel (`.xlsx`), and CSV exports plus print-ready layout for Section and Faculty timetables.
- **Existing Components to Reuse:** `TimetableService.get_section_timetable()`, `get_faculty_timetable()`, `TimetableViewerPage.tsx`, `TimetableGrid.tsx`.
- **Files Likely to Change:** `backend/api/v1/timetable.py`, `backend/services/export_service.py` (new), `frontend/src/api/timetableApi.ts`, `frontend/src/pages/TimetableViewerPage.tsx`, `frontend/src/index.css` (`@media print`).
- **Backend/API Changes:** `GET /api/v1/timetable/{view_type}/{entity_id}/export?format=csv|xlsx|pdf` using `csv`, `openpyxl`, and `reportlab`/`weasyprint` (or browser print + server CSV/XLSX/PDF).
- **Frontend Changes:** Export buttons (`CSV`, `Excel`, `PDF`, `Print`) in `TimetableViewerPage.tsx`; print CSS hiding sidebar/navbar.
- **Tests to Add:** API export response tests (`200`, `Content-Type`, non-empty payload, co-teaching & `DA`/`LIB` labels preserved).
- **Acceptance Criteria:** Both section-wise and faculty-wise timetables export cleanly with faculty names, subject codes, practical block spans, and `DA`/`LIB` slots.
- **Dependencies & Risks:** Depends on P2 for multi-faculty display.

### Phase P6 — Authentication & Role-Based Access Control (Admin & Faculty)
- **Objective:** Secure write/generation/publish routes for `Admin` and provide read-only timetable/availability views for `Faculty`.
- **Files Likely to Change:** `backend/models.py`, `alembic/versions/`, `backend/auth.py` (new), `backend/api/v1/auth.py` (new), `backend/api/v1/academic.py`, `backend/api/v1/timetable.py`, `backend/api/v1/editor.py`, `backend/main.py` (restrict CORS), `frontend/src/pages/LoginPage.tsx` (new), `frontend/src/context/AuthContext.tsx` (new).
- **Design:**
  - `UserModel(id, email, hashed_password, role ['ADMIN'|'FACULTY'], faculty_id FK nullable, is_active)`.
  - Passwords hashed with `bcrypt` (`passlib`/`pwdlib`); stateless JWT access tokens (`HS256` with env `SECRET_KEY`, short expiry + refresh or HTTP-only cookie).
  - `require_admin` dependency on all `POST`/`PUT`/`PATCH`/`DELETE` academic, generate, publish, and manual-edit routes; `require_authenticated` (or `FACULTY` self-scope) on `GET` timetable/availability routes.
- **Tests to Add:** `401 Unauthorized` without token, `403 Forbidden` for `FACULTY` calling admin routes, login/password hashing tests.
- **Acceptance Criteria:** No unauthenticated mutation possible; CORS restricted to configured frontend origins.
- **Dependencies & Risks:** Independent of P1–P5, best added after core workflows stabilize so tests don't require auth boilerplate during early feature work (or toggleable in test fixtures).

### Phase P7 — Optimizer Performance, Evaluator Alignment & Ops Hardening
- **Objective:** Reduce Python-side CP-SAT model construction overhead for `20+` / `40+` sections, resolve the `minimal_gaps` `3`-point objective/evaluator discrepancy, and add production logging, backups, and health monitoring.
- **Existing Components to Reuse:** `optimizer/hard_constraints.py`, `optimizer/soft_constraints.py`, `optimizer/evaluator.py`, `experiments/run_experiments.py`.
- **Improvements (Without Weakening Hard Constraints):**
  1. Pre-index sessions by `(section_id, batch_id)`, `(faculty_id)`, and `(lab_type)` in `HardConstraintBuilder` instead of `O(sessions * days * periods)` nested loops (eliminating quadratic scans that caused `~55s` on Large and `~195s` on Extra Large).
  2. Only create `u[s, d, p, f]` variables when a session has `>1` eligible faculty (for pinned/single-faculty sessions, `u == x` directly, cutting Boolean variable count by `~50–70%`!).
  3. Audit `SoftConstraintBuilder` S4/S7 vs `ScheduleEvaluator` on `minimal_gaps` (`13.0` vs `10`).
  4. Add structured JSON logging, `/api/v1/health` DB ping, automated SQLite/PostgreSQL backup script, and `gunicorn`/`uvicorn` worker config.
- **Tests to Add:** Benchmark regression test verifying Large (`20` sections) model-build time `< 5s` and `ScheduleEvaluator` exact match on `minimal_gaps`.
- **Acceptance Criteria:** `20`-section build + solve succeeds within budget; `100%` objective-evaluator parity; structured logs & health check active.

---

## 7. Dependencies Between Phases

`P1 (CRUD)` → `P2 (Phase D DB/API/UI)` → `P3 (Sequential Generation)` → `P4 (SVCE DB Import)`  
`P2` → `P5 (Exports)`  
`P1–P5` → `P6 (Auth & RBAC)` (can also be parallelized, cleaner after API routes stabilize)  
`P7 (Performance & Ops)` is independent and can run after `P3`/`P4`.

---

## 8. Summary of Database & API Changes

- **New Columns/Tables:** `course_assignments.requires_faculty`, `course_assignment_co_faculty` (or JSON), `timetable_entry_faculty` (or JSON), `timetables.section_id`, `optimization_runs.generation_mode`, `optimization_runs.allocate_lab_rooms`, `users` table (P6).
- **New Endpoints:** `PUT`/`PATCH`/`DELETE` on `/api/v1/academic/*`; `POST /api/v1/timetable/{id}/publish`; `GET /api/v1/timetable/{view_type}/{id}/export`; `/api/v1/auth/login` & `/me`.

---

## 9. Summary of Frontend Changes

- `AcademicPage.tsx`: Faculty workload edit, Availability slot manager, Co-faculty & `requires_faculty` fields, Course Assignment delete/edit, Sections/Labs/Subjects CRUD forms.
- `GeneratorPage.tsx`: Joint vs. Sequential section selector, `allocate_lab_rooms` toggle, Draft vs. Publish workflow.
- `TimetableViewerPage.tsx` & `TimetableGrid.tsx`: Multi-faculty display + `CSV`/`Excel`/`PDF`/`Print` actions.
- `LoginPage.tsx` & route guards (P6).

---

## 10. Testing & Acceptance Criteria

Every phase requires passing `python -m pytest -v` (current `57` tests + new unit/API/migration/concurrency tests), `cd frontend && npm run build`, and `0` hard-constraint violations from `TimetableValidator`.

---

## 11. Performance & Deployment Recommendations

- **Optimization:** Eliminate `u[s, d, p, f]` for pinned/co-taught fixed-team sessions (`u` is only needed when faculty choice is free) + pre-index session lookups.
- **Database:** Use PostgreSQL in production (`SELECT ... FOR UPDATE` for sequential publish locking); keep SQLite with `BEGIN IMMEDIATE` for single-node local use.
- **Deployment:** Reverse proxy (Nginx) serving built `frontend/dist` and proxying `/api` to `uvicorn`/`gunicorn`; externalize `DATABASE_URL`, `SECRET_KEY`, and `CORS_ORIGINS` via `.env`.

---

## 12. Estimated Complexity

| Phase | Complexity |
| :--- | :--- |
| **P1:** Academic Data CRUD & Availability UI | **Medium** |
| **P2:** Phase D DB/API/UI Integration | **Medium** |
| **P3:** Sequential Section-Wise Generation & Publish Locking | **High** |
| **P4:** Safe SVCE Institutional DB Migration | **Low** |
| **P5:** Timetable Exports & Print | **Low–Medium** |
| **P6:** Authentication & RBAC | **Medium** |
| **P7:** Optimizer Model-Build Optimization & Ops Hardening | **Medium–High** |

---

## 13. Recommended Implementation Order

1. **Phase P1** — Academic Data CRUD & Availability UI *(start here)*
2. **Phase P2** — Phase D DB, Adapter, API & UI Integration
3. **Phase P3** — Sequential Section-Wise Generation & Transaction-Safe Publishing
4. **Phase P4** — Safe SVCE Institutional Database Import
5. **Phase P5** — Timetable Exports & Print
6. **Phase P6** — Authentication & Role-Based Access Control
7. **Phase P7** — Optimizer Performance & Ops Hardening

---

## 14. Final Production-Readiness Checklist

- [ ] Full CRUD + referential guards on all 10 academic entities
- [ ] Co-teaching, `DA`/`LIB`, and `allocate_lab_rooms` wired end-to-end
- [ ] Sequential section-wise generation (`CSE-A` → `CSE-G`) with immutable published locking
- [ ] Live DB migrated cleanly to SVCE `CSE-A..G` with verified rollback backup
- [ ] Section & Faculty timetable exports (CSV, Excel, PDF, Print)
- [ ] Admin & Faculty JWT authentication + RBAC + restricted CORS
- [ ] Model-build optimization + objective/evaluator parity + structured logging/backups
- [ ] Full backend + frontend + concurrency regression suite passing

---

**Awaiting your review and explicit approval before starting Phase P1.**
