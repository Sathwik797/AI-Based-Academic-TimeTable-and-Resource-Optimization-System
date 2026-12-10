# Complete Original Requirements & Architecture Gap Analysis

This audit evaluates the actual current codebase (including all Phase A modifications) against the original requirements of the **AI-Based Academic Timetable & Resource Optimization System**. No code was modified during this audit.

---

## 1. Critical Architectural Gaps

### Gap 1: Faculty Preassignment vs. Optimizer-Driven Faculty Selection (CRITICAL)
- **Original Requirement:**
  - Admin enters which subjects each faculty member is eligible to teach (`FacultySubjectEligibility`).
  - Admin separately enters the subjects required by each section and their weekly periods.
  - **The optimizer must select an eligible faculty member for each subject-section session**, ensuring no simultaneous clashes and allowing different sections of the same subject to be taught by different faculty.
- **Current Implementation:**
  - `CourseAssignmentModel.faculty_id` (`backend/models.py#L193`) is `nullable=False`.
  - `CourseAssignment.faculty_id` (`optimizer/models.py#L103`) and `SchedulableSession.faculty_id` (`optimizer/models.py#L141`) are mandatory fixed `str` fields.
  - `HardConstraintBuilder` (`optimizer/hard_constraints.py`) has **no** faculty-assignment decision variable (e.g., `w[session, faculty]` or `f_assign[assignment, faculty]`).
  - `DataPreprocessor.validate_inputs()` (`optimizer/preprocessor.py#L45-L50`) only checks whether the *preassigned* `asg.faculty_id` is in `faculty_eligibility`.
- **Verdict:** **MAJOR ARCHITECTURAL GAP.** The system currently requires administrators to manually preassign `faculty_id` to every section-subject requirement. Preassignment is **not** equivalent to optimizer-driven faculty selection.

### Gap 2: College-Wide Faculty & Lab Conflict Prevention When Generating One Branch at a Time (CRITICAL)
- **Original Requirement:**
  - Timetables may be generated one branch/department at a time, while faculty and shared laboratories span across departments, branches, years, and sections.
- **Current Implementation:**
  - `AcademicYearModel` is scoped per `department_id` (`backend/models.py#L44`).
  - When `DatabaseAdapter.load_optimizer_inputs(db, academic_year_id=...)` (`backend/adapter.py#L70-L170`) filters by `academic_year_id`, it only loads sections and `CourseAssignmentModel` rows for that single branch/year.
  - `GeneratorService.generate_timetable()` (`backend/services/generator_service.py`) does **not** load existing published `TimetableEntryModel` commitments from *other* branches/years as blocked `(day, period)` slots for shared faculty or shared laboratories.
  - Additionally, `TimetableService.get_latest_timetable()` (`backend/services/timetable_service.py#L44-L49`) fetches only the single newest `TimetableModel` for a term, rather than aggregating or managing per-branch timetables.
- **Verdict:** **MAJOR ARCHITECTURAL GAP.** College-wide faculty and lab conflict freedom is **only** guaranteed when all branches of a term are generated together in a single `academic_term` run (`academic_year_id=None`). Generating branch-by-branch sequentially can double-book cross-department faculty (e.g., `FAC_GRACE`, `FAC_HENRY`) and shared labs (`LAB_SYS`, `LAB_HW`).

---

## 2. Comprehensive Audit of 20 Original Requirements

| # | Requirement | Current Implementation | Status | Evidence (File / Function / Test) | Required Correction |
|---|---|---|---|---|---|
| **1** | **Optimizer-driven faculty selection from eligibility** | `CourseAssignmentModel.faculty_id` is `NOT NULL`; optimizer takes fixed `faculty_id` per session and only validates eligibility pre-solve. | **NOT IMPLEMENTED** | `backend/models.py#L193`, `optimizer/models.py#L103`, `optimizer/preprocessor.py#L45-L50` | Make `faculty_id` nullable on `CourseAssignmentModel`/`CourseAssignment`; add `w[assignment/session, faculty]` decision variables in `HardConstraintBuilder` over eligible faculty; link `x` and `w` for H2 & H4. |
| **2** | **College-wide faculty conflict prevention (branch-by-branch)** | `add_h2_faculty_non_overlap_global` checks faculty across all sessions *within* one solver run; external published branch timetables are not imported as blocked slots. | **PARTIALLY IMPLEMENTED** | `optimizer/hard_constraints.py#L122-L139`, `backend/adapter.py#L70-L170`, `tests/test_optimizer.py::test_h2_faculty_non_overlap_global` | In `GeneratorService` / `DatabaseAdapter`, import published `TimetableEntryModel` slots from other branches in the same `academic_term` as pre-blocked faculty & lab unavailability. |
| **3** | **Section & parallel batch scheduling conflicts (H1)** | Whole-section sessions block all batches; distinct batches of the same section can run in parallel; same-batch overlap is blocked. | **FULLY IMPLEMENTED** | `optimizer/hard_constraints.py#L102-L130`, `optimizer/validator.py#L86-L115`, `tests/test_optimizer.py::test_parallel_batch_practicals_and_capacity` | None (also verify via API integration test with persisted `BatchModel` rows). |
| **4** | **Faculty eligibility enforcement (H3)** | Pre-solve validation rejects ineligible `(faculty_id, subject_id)` with `MODEL_INVALID`; `TimetableValidator` checks H3 post-solve. | **PARTIALLY IMPLEMENTED** | `optimizer/preprocessor.py#L45-L50`, `optimizer/validator.py#L122-L128`, `tests/test_optimizer.py::test_model_invalid_when_faculty_not_eligible` | Works for preassigned faculty; must be enforced via solver variable domains once Req #1 (optimizer faculty selection) is implemented. |
| **5** | **Faculty availability restrictions (H4)** | Unavailable `(day, period)` slots are pruned from `x[s, d, p]` domains and verified by `TimetableValidator`. | **FULLY IMPLEMENTED** | `optimizer/hard_constraints.py#L54-L58`, `optimizer/validator.py#L114-L120`, `tests/test_optimizer.py::test_h4_faculty_availability_enforced` | When Req #1 is added, availability pruning must depend on `(session, day, period, faculty)` instead of a fixed faculty. |
| **6** | **Faculty daily free-period requirement** | Soft constraint **S1** minimizes idle gaps between classes; **S3** penalizes `> 4` periods/day. There is **no hard constraint** guaranteeing a mandatory minimum number of free/prep periods per day per faculty. | **PARTIALLY IMPLEMENTED** | `optimizer/soft_constraints.py#L71-L130`, `optimizer/soft_constraints.py#L222-L243` | Clarify whether a *hard* daily minimum free-period rule (e.g., `day_load <= periods_per_day - min_free`) is required; if so, add configurable `max_periods_per_day` / `min_free_periods_per_day` in `HardConstraintBuilder`. |
| **7** | **Faculty daily and weekly workload limits** | Soft **S3** (`> 4`/day) and **S4** (`> ceil(L_f/|D|)`/day) exist. There are **no hard** `max_daily_hours` or `max_weekly_hours` limits per faculty (needed especially once optimizer selects faculty!). | **PARTIALLY IMPLEMENTED** | `optimizer/soft_constraints.py#L222-L283`, `backend/models.py#L136-L144` | Add `max_daily_periods` and `max_weekly_periods` to `FacultyModel`/`Faculty` and enforce as hard constraints when optimizer assigns faculty (Req #1). |
| **8** | **Weekly subject-period requirements (H5, H13)** | `CourseAssignment` decomposes `weekly_periods` into `SchedulableSession`s; `sum(x) == 1` enforces 100% completion. | **FULLY IMPLEMENTED** | `optimizer/preprocessor.py#L87-L115`, `optimizer/hard_constraints.py#L88-L100`, `tests/test_optimizer.py::test_synthetic_dataset_solve_and_zero_hard_violations` | None. |
| **9** | **Laboratory scheduling & consecutive lab periods (H6, H7, H8, H9)** | Shared labs allocated via `y[s, l]` and `z[s, d, p, l]`; continuous `duration = block_size` blocks; capacity uses `Batch.student_count` if batched. | **FULLY IMPLEMENTED** | `optimizer/hard_constraints.py#L60-L87`, `optimizer/hard_constraints.py#L141-L167`, `tests/test_optimizer.py::test_h6_shared_lab_non_overlap`, `test_h9_consecutive_practical_periods` | None. |
| **10** | **Fixed classrooms vs. shared lab collisions (H10)** | Regular classrooms are 1-to-1 unique on `SectionModel.fixed_classroom_id` (0 solver variables); shared labs have strict non-overlap. | **FULLY IMPLEMENTED** | `backend/models.py#L75`, `optimizer/validator.py#L176-L182`, `tests/test_database.py::test_section_fixed_classroom_unique_constraint`, `tests/test_optimizer.py::test_h10_fixed_classroom_invariance` | None. |
| **11** | **Fixed lunch and short breaks (H11, H12)** | `TimeGridConfig.break_periods: Set[int]` blocks any session from starting or spanning into break periods (`{3}` in default config, configurable per run). | **FULLY IMPLEMENTED** | `optimizer/preprocessor.py#L117-L131`, `tests/test_optimizer.py::test_h12_break_restrictions`, `tests/test_api.py::test_non_default_time_grid_manual_edit_and_multiple_academic_terms` | Frontend `GeneratorPage` currently sends hardcoded `break_periods: [3]`; expose break-period & days/periods configuration in the UI. |
| **12** | **Avoid repeated subjects on same day (S5)** | `add_s5_subject_distribution_penalties()` penalizes `> 1` theory session of the same subject in a section on the same day. | **FULLY IMPLEMENTED** | `optimizer/soft_constraints.py#L38-L69`, `optimizer/evaluator.py#L108-L112` | Add a dedicated unit test verifying S5 prevents same-day theory repetition when feasible. |
| **13** | **Common subjects across branches** | `SubjectModel` is global; `FAC_GRACE` (`SUB_MATH`) and `FAC_HENRY` (`SUB_PYTHON`) teach across CSE & ECE. However, no joint/combined-lecture grouping exists if two sections attend the *same* class together. | **PARTIALLY IMPLEMENTED** | `optimizer/dataset.py#L73-L108`, `backend/models.py#L117-L126` | Clarify if "common subjects" means different sections taking the same syllabus independently (supported) or combined joint lectures (not modeled). |
| **14** | **Manual timetable editing & immediate validation** | `PUT /api/v1/timetable/entries/{entry_id}` validates proposed changes against the run's actual `TimeGridConfig` via `TimetableValidator` and rejects clashes with `HTTP 409`. | **PARTIALLY IMPLEMENTED** | `backend/api/v1/editor.py`, `backend/services/timetable_service.py#L184-L320`, `tests/test_api.py::test_manual_timetable_edit_conflict_rejection` | Currently only edits `day`, `start_period`, `laboratory_id` (not `faculty_id`), and does not recalculate/return updated soft-constraint penalties after a valid edit. |
| **15** | **Regeneration of alternative valid timetables** | Re-running `/generate` with a different `random_seed` can produce an alternative timetable, but there is no explicit "exclude previous solution / diversify" constraint or UI seed/alternative control. | **PARTIALLY IMPLEMENTED** | `optimizer/engine.py#L87`, `backend/schemas.py#L220` | Add `exclude_schedule` / Hamming-distance diversification constraint and UI "Generate Alternative" button. |
| **16** | **Partial timetable generation & unscheduled-session explanations** | Hard constraint H13 forces all sessions or returns `INFEASIBLE` with no explanation; no partial-schedule fallback or MUS/assumption diagnosis exists yet. | **NOT IMPLEMENTED** | `optimizer/engine.py#L143-L151`, `optimizer/hard_constraints.py#L88-L100` | Implement Phase C (CP-SAT `AddAssumptions` + `SufficientAssumptionsForInfeasibility` bottleneck diagnostics) and optional partial best-effort mode clearly flagged as incomplete. |
| **17** | **User roles & authentication** | No user accounts, login, JWT authentication, or role-based access control (Admin vs. Faculty vs. Student). | **NOT IMPLEMENTED** | `backend/main.py` (no auth middleware or user model) | Add `User` model, JWT auth, and role guards if required for multi-user deployment. |
| **18** | **Academic-term handling** | Term scoping works in `DatabaseAdapter`, `GeneratorService`, `TimetableService`, `GeneratorPage`, and `TimetableViewerPage`. | **FULLY IMPLEMENTED** | `backend/adapter.py#L60-L170`, `backend/services/generator_service.py#L20-L50`, `tests/test_api.py::test_non_default_time_grid_manual_edit_and_multiple_academic_terms` | Also add term filtering to `DashboardPage` UI selector. |
| **19** | **Input and data management (CRUD)** | Backend has `GET`/`POST` for 10 entities (missing `PUT`/`DELETE`, missing `Batches` & `ConstraintConfig` routes). Frontend `AcademicPage` is **read-only** (no create/edit/delete forms). | **PARTIALLY IMPLEMENTED** | `backend/api/v1/academic.py#L35-L133`, `frontend/src/pages/AcademicPage.tsx` | Add `PUT`/`DELETE` endpoints + `Batches` CRUD + interactive create/edit/delete forms in `AcademicPage.tsx`. |
| **20** | **Reports & PDF/Excel exports** | Live `/benchmark` and `/latest/analytics` APIs and `ReportsPage` UI exist; **PDF and Excel downloadable exports** are not implemented. | **PARTIALLY IMPLEMENTED** | `backend/api/v1/timetable.py`, `frontend/src/pages/ReportsPage.tsx` | Implement Phase F `export_service.py` (`openpyxl` + `reportlab`) and download buttons in `ReportsPage.tsx`. |

---

## 3. Phase A Verification Check

| Phase A Item | Verification Result | Evidence | Notes / Caveats |
|---|---|---|---|
| **S4 weekly workload balancing** | **Verified** | `optimizer/soft_constraints.py#L247-L283`, `optimizer/evaluator.py#L96-L110`, `tests/test_optimizer.py::test_s4_and_s7_in_cpsat_objective_and_evaluator_consistency` | Exact `ceil(L_f / |D|)` formula matches between solver and evaluator; tested on tight 2-day instance. |
| **S7 laboratory fragmentation** | **Verified in code; Needs dedicated sensitivity test** | `optimizer/soft_constraints.py#L285-L334`, `optimizer/evaluator.py#L121-L128` | Integrated into `build_objective()` and aligned with `ScheduleEvaluator`, but no isolated S7-only weight-sensitivity unit test exists yet. |
| **Parallel batch scheduling (H1, H8)** | **Verified** | `optimizer/hard_constraints.py#L102-L130`, `optimizer/preprocessor.py#L62-L75`, `tests/test_optimizer.py::test_parallel_batch_practicals_and_capacity` | Confirmed parallel B1/B2 scheduling and S8 fix (`sum(busy_terms) >= 1`). |
| **Manual-edit validation vs. run config** | **Verified** | `backend/services/timetable_service.py#L244-L250`, `tests/test_api.py::test_non_default_time_grid_manual_edit_and_multiple_academic_terms` | Verified rejection of custom break (H12) and custom day-end (H11). |
| **Academic-term filtering** | **Verified** | `backend/adapter.py`, `backend/services/generator_service.py`, `tests/test_api.py::test_non_default_time_grid_manual_edit_and_multiple_academic_terms` | Verified 2026-2027 ODD vs. EVEN isolation. |
| **Live dashboard & benchmark data** | **Verified** | `backend/api/v1/timetable.py#L44-L62`, `frontend/src/pages/DashboardPage.tsx`, `ReportsPage.tsx`, `Navbar.tsx` | Hardcoded charts/metrics removed; `npm run build` passed. |
| **Zero weighted penalty legitimacy** | **Verified Genuine (with 1 config caveat)** | Reproduced `python -c ...` & `python benchmark.py`: CP-SAT `objective_value = 0.0`, `ScheduleEvaluator` S1–S8 all `0` (`total_weighted_penalty = 0`). | Genuine on the 4-section dataset (18 periods/section in 30 slots leaves enough slack for 0 penalties). **Caveat:** S6 `undesirable_slots` is still hardcoded to `{(4, 5), (4, 6)}` rather than read from `ConstraintConfigurationModel`. |

---

## 4. Detailed Required Changes

### A. Database Schema Changes (`backend/models.py` + Alembic migration)
1. `CourseAssignmentModel.faculty_id`: change to `nullable=True` (allows admin to leave faculty unassigned for CP-SAT selection, while still supporting optional pinned faculty if desired).
2. `FacultyModel`: add `max_daily_periods = Column(Integer, default=4, nullable=False)` and `max_weekly_periods = Column(Integer, default=18, nullable=False)` so optimizer-driven faculty assignment respects hard workload caps.
3. `ConstraintConfigurationModel`: include `undesirable_slots` inside `time_grid_json` (for configurable S6).
4. `TimetableModel`: add optional `academic_year_id` or `department_id` scope metadata if branch-wise timetables are stored alongside whole-term timetables.

### B. Optimizer Decision-Variable Changes (`optimizer/hard_constraints.py`, `optimizer/models.py`)
1. `CourseAssignment.faculty_id` & `SchedulableSession.faculty_id`: change to `Optional[str] = None`.
2. Add faculty-assignment variable for each session $s$ (or assignment $a$) and each eligible faculty $f \in \text{Eligible}(s.\text{subject})$:
   $$w_{s, f} \in \{0, 1\}, \quad \sum_{f \in \text{Eligible}(s)} w_{s, f} = 1$$
   *(Or if `s.faculty_id` is pinned, fix $w_{s, f_0} = 1$.)*
3. Add coupled time-faculty variable $u_{s, d, p, f} = x_{s, d, p} \land w_{s, f}$ (pruned by $f$'s `FacultyAvailability` and cross-branch blocked slots!).

### C. Hard & Soft Constraint Changes (`optimizer/hard_constraints.py`, `optimizer/soft_constraints.py`)
1. **H2 (Global Faculty Non-Overlap):** Sum $u_{s, d, p', f} \le 1$ across all sessions and include external published commitments as domain pruning on $u_{s, d, p, f}$.
2. **H3 & H4:** Enforced automatically by only creating $w_{s, f}$ for eligible faculty and pruning $u_{s, d, p, f}$ where $f$ is unavailable.
3. **New Hard Workload Caps:** Enforce `sum(duration * u[s, d, p, f]) <= f.max_daily_periods` and `<= f.max_weekly_periods` (and optional `min_free_periods_per_day`).
4. **Consistency across Soft Constraints (S1, S2, S3, S4):** Update `SoftConstraintBuilder` to read faculty busy indicators from $u_{s, d, p, f}$ instead of static `s.faculty_id`.
5. **S6:** Read `undesirable_slots` from `TimeGridConfig` instead of hardcoding `{(4, 5), (4, 6)}`.

### D. Backend/API Changes
1. `backend/adapter.py` & `backend/services/generator_service.py`:
   - Support `faculty_id=None` on `CourseAssignmentModel`.
   - When `academic_year_id` is passed (single-branch generation), query published `TimetableEntryModel` rows from **other** branches in the same `academic_term` and pass them as pre-blocked faculty & lab unavailability into the optimizer.
   - Persist the solver-selected `faculty_id` (either on `TimetableEntryModel.faculty_id` or resolved assignment) so `TimetableGridCell` shows the chosen faculty!
2. `backend/api/v1/academic.py`: Add `PUT`/`DELETE` routes, `Batches` CRUD, and `ConstraintConfiguration` CRUD.
3. `backend/api/v1/reports.py` + `backend/services/export_service.py`: Add PDF/Excel export endpoints.

### E. Frontend Changes
1. `AcademicPage.tsx`: Add create/edit/delete forms; make `faculty_id` optional ("Auto-assign by CP-SAT") when creating a `CourseAssignment`.
2. `GeneratorPage.tsx`: Add branch/academic-year selector alongside academic term, `break_periods` / `periods_per_day` configuration, and "Generate Alternative" option.
3. `TimetableViewerPage.tsx` & `DashboardPage.tsx`: Add academic-term filter to Dashboard; handle `TimetableEntry` with solver-selected faculty.

### F. Missing or Insufficient Tests
1. Dedicated unit test for **optimizer-driven faculty selection** (same subject taught by 2 different eligible faculty in 2 sections due to time clash).
2. Integration test for **sequential branch-by-branch generation** (CSE generated first, ECE generated second, verifying 0 clashes on shared faculty `FAC_GRACE` and shared `LAB_SYS`).
3. Dedicated unit tests for **S5 (same-day subject spread)** and **S7 (lab fragmentation weight sensitivity)**.
4. API tests for `PUT`/`DELETE` academic endpoints and `BatchModel` roundtrip through DB -> Optimizer -> DB.

---

## 5. Recommended Implementation Order

1. **Step 1 — Optimizer Faculty Selection & Workload Caps:** Update `CourseAssignment` (`faculty_id: Optional[str]`), add $w_{s, f}$ & $u_{s, d, p, f}$ in `HardConstraintBuilder` / `SoftConstraintBuilder` / `GreedyBaselineScheduler` / `TimetableValidator`, and update `TimetableEntryModel` to store `faculty_id`.
2. **Step 2 — Cross-Branch Conflict Prevention:** Update `DatabaseAdapter` & `GeneratorService` so single-branch generation imports already-published faculty & lab commitments from other branches in the same term.
3. **Step 3 — Phase C (Explainable Infeasibility Diagnosis):** Add CP-SAT `AddAssumptions` diagnostics (which now covers faculty-eligibility/load bottlenecks too).
4. **Step 4 — Phase D (Minimal-Perturbation Rescheduling)** & **Step 5 — Phase E (Multi-Scale Benchmarking: Fixed-Room vs. Generic-Room, CP-SAT vs. Greedy vs. GA)** for the IEEE paper.
5. **Step 6 — Phase F (Full Academic CRUD, Configurable Breaks/Undesirable Slots UI, PDF/Excel Exports, Docker/PostgreSQL)**.
