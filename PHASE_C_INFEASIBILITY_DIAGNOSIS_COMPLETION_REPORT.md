# Phase C Completion Report — Explainable Infeasibility Diagnosis & Safe Partial Scheduling

Phase C has been implemented, integrated across the optimizer, FastAPI backend, and React frontend, and verified with automated tests.

---

## 1. Architecture and Diagnostic Approach

To avoid generic `"INFEASIBLE"` messages without inventing causes or weakening hard constraints, Phase C introduces a **two-layer evidence-based diagnostic architecture** in `optimizer/diagnostics.py` (`InfeasibilityDiagnoser`):

1. **Layer 1 — Structural Input & Capacity Analysis:**
   - Pre-solve (`validate_inputs()`): Detects `MODEL_INVALID` conditions (missing eligibility, no compatible lab meeting capacity, invalid time grid / all-break periods) and maps them to `DiagnosticItem`s.
   - Post-infeasibility capacity checks (`_run_structural_capacity_checks()`): Computes exact arithmetic bounds on section slot capacity, continuous block windows vs. breaks, shared lab-type capacity (accounting for `external_lab_blocks`), and per-faculty effective teachable capacity (accounting for breaks, availability, `max_daily_periods`, `max_weekly_periods`, and `min_daily_free_periods`).
2. **Layer 2 — CP-SAT Assumption-Literal Core Extraction (`_run_cpsat_assumption_core()`):**
   - Builds an assumption-guarded diagnostic `CpModel` using `model.AddAssumptions(assumptions)` and extracts a minimal conflicting subset via `solver.SufficientAssumptionsForInfeasibility()`.
   - Assumption literals guard:
     - Per-session completeness (`assume_sess_<id>`)
     - Per-faculty availability & cross-branch blocks (`assume_avail_<fac_id>`)
     - Per-faculty workload & free-period limits (`assume_workload_<fac_id>`)
     - Per-laboratory non-overlap & external lab blocks (`assume_lab_<lab_id>`)
   - Maps returned solver assumption indices back to actual academic entities (`faculty_ids`, `section_ids`, `subject_ids`, `laboratory_ids`, `session_ids`).

### Solver Outcome Separation
`TimetableOptimizer.solve()` (`optimizer/engine.py`) handles all 5 statuses distinctly:
- `OPTIMAL` / `FEASIBLE`: Validated by `TimetableValidator`. Distinguished as complete (`is_partial=False`) or partial (`is_partial=True`).
- `INFEASIBLE`: Triggers `InfeasibilityDiagnoser.diagnose_infeasibility()` (`is_proven_infeasible=True`).
- `UNKNOWN`: Solver timeout — **never** labeled `INFEASIBLE`; returns `is_proven_infeasible=False` with a timeout summary.
- `MODEL_INVALID`: Returns pre-solve `diagnose_pre_solve_errors()` without claiming infeasibility of a valid model.

---

## 2. Diagnostic Categories Implemented (`DiagnosticCategory`)

| Category | What Is Diagnosed |
|---|---|
| `FACULTY_ELIGIBILITY` | Subject has 0 eligible faculty, or pinned faculty is not eligible. |
| `FACULTY_AVAILABILITY` | Faculty unavailable slots or cross-branch commitments reduce capacity below required periods. |
| `FACULTY_WORKLOAD` | `max_daily_periods`, `max_weekly_periods`, or `min_daily_free_periods` (excluding breaks) cannot be satisfied. |
| `FACULTY_CONFLICT` | Competing section requirements / faculty contention in CP-SAT core. |
| `SECTION_CONFLICT` | Section weekly period requirement exceeds available non-break slots, or session cannot fit in H1-constrained grid. |
| `LABORATORY_CONSTRAINT` | No compatible lab / insufficient capacity, or shared lab + external lab blocks over-subscribed. |
| `TIME_CONFIGURATION` | Invalid days/periods, all-break grids, or breaks splitting days so consecutive `block_size`-period practicals cannot fit. |

---

## 3. Partial Timetable Generation (`allow_partial`)

- **Default Mode (`allow_partial=False`):** H13 is strictly enforced (`sum(x) == 1`). Over-constrained inputs return `INFEASIBLE` + `DiagnosisReport`.
- **Best-Effort Mode (`allow_partial=True`):**
  - `HardConstraintBuilder` introduces `scheduled[s.id] in {0, 1}` with `sum(x) == scheduled[s.id]`, `sum(w) == scheduled[s.id]`, and `sum(y) == scheduled[s.id]`.
  - **All hard constraints (H1–H12 + daily/weekly workload & free-period limits) remain 100% enforced** on all scheduled sessions.
  - Objective adds `10000 * duration * (1 - scheduled[s.id])` so CP-SAT maximizes scheduled teaching periods first and minimizes S1–S8 soft penalties second.
  - `TimetableValidator.validate(..., allow_partial=True)` verifies 0 hard violations on scheduled sessions and rejects duplicate session IDs.
  - Every unscheduled session is recorded in `diagnosis_report.unscheduled_sessions` (`UnscheduledSessionInfo`) with an evidence-based reason.
  - *(Also fixed a bug in `HardConstraintBuilder.create_variables()` where `w_var == 1` on legacy pinned sessions prevented partial mode from leaving pinned sessions unscheduled.)*

---

## 4. Database, API, and Frontend Changes

- **Backend Schemas & Services (`backend/schemas.py`, `backend/services/generator_service.py`, `backend/services/timetable_service.py`):**
  - Added `allow_partial: bool = False` to `OptimizationTriggerRequest`.
  - Added `is_partial`, `scheduled_sessions_count`, `unscheduled_sessions_count`, and `diagnosis_report` to `GenerationResponse` and `DashboardAnalyticsResponse`.
  - Stored `diagnosis_report` and `is_partial` inside `OptimizationRunModel.validation_report_json` (backward-compatible with existing database records).
  - Exposed `validation_report_json` on `OptimizationRunRead`.
- **Frontend (`frontend/src/types/index.ts`, `frontend/src/pages/GeneratorPage.tsx`, `frontend/src/pages/ReportsPage.tsx`):**
  - Added **"Allow Partial Timetable (Best-Effort Mode)"** toggle on `GeneratorPage.tsx`.
  - Added a structured **Diagnostics & Unscheduled Sessions** panel displaying status, `PARTIAL TIMETABLE` / `PROVEN INFEASIBLE` badges, scheduled vs. unscheduled counts, diagnostic items (`PROVEN` vs. `CONTRIBUTING_FACTOR`), affected entities, suggested corrective actions, and an inspectable list of unscheduled sessions.
  - Added Optimization Run Diagnostics history to `ReportsPage.tsx`.

---

## 5. Verification Results

### Full Pytest Suite (`python -m pytest -v`)
- **Result:** **49 passed, 0 failed** in `27.59s`:
  - `tests/test_api.py`: 8 passed
  - `tests/test_database.py`: 3 passed
  - `tests/test_optimizer.py`: 12 passed
  - `tests/test_phase_b_architecture.py`: 11 passed
  - `tests/test_phase_c_diagnostics.py`: **15 passed** (covering all 15 Phase C diagnostic, partial-scheduling, `UNKNOWN` timeout, `MODEL_INVALID`, and API integration scenarios).

### Frontend Production Build (`cd frontend && npm run build`)
- **Result:** `tsc -b && vite build` succeeded cleanly in `1.42s`.

---

## 6. Limitations and Known False-Positive / Diagnostic Risks

1. **Non-Uniqueness of Infeasibility Cores:** `SufficientAssumptionsForInfeasibility()` returns *one* minimal sufficient subset of assumptions, not necessarily *all* possible ways to repair an over-constrained problem. When multiple bottlenecks exist simultaneously, fixing the reported core may reveal a secondary bottleneck.
2. **Coarse-Grained Assumption Grouping:** Assumptions are grouped at the entity level (per session, per faculty, per lab) rather than per individual `(day, period)` slot to keep diagnostic solve times fast (< 5s).
3. **Diagnostic Solver Timeout:** The diagnostic model has a 5-second budget; on very large instances (Phase E scale), if the diagnostic solve itself times out, Layer 1 structural checks and a `CONTRIBUTING_FACTOR` fallback are returned.
4. **Partial Mode Unscheduled Reasons:** `explain_unscheduled_sessions()` provides entity-level resource explanations based on valid starts, eligible faculty, and lab types rather than running a per-session counterfactual solve.
