# Research Upgrade Roadmap: AI-Based Academic Timetable and Resource Optimization System

This roadmap outlines the incremental engineering and research upgrades required to elevate the current MVP into a technically defensible B.Tech Major Project and IEEE conference paper submission.

**Core Principles:**
- Preserve the OR-Tools CP-SAT constraint-programming architecture (no unnecessary ML/DL/RL/GNN/Redis/Celery).
- Every research claim must be backed by reproducible experiments and independent validation.

---

## Phase A — Correctness and Existing Implementation Fixes

**Goal:** Eliminate silent mismatches, hardcoded UI data, and missing validation wiring in the existing codebase.

### Tasks
1. **Fix `ScheduleEvaluator` S4 Calculation & Determinism**
   - **Files:** `optimizer/evaluator.py`, `optimizer/engine.py`, `benchmark.py`
   - **Approach:** Replace `int(abs(load - avg_load))` in `ScheduleEvaluator.evaluate()` with exact scaled integer L1 deviation (`sum(|D * load_d - total_load|)` or unrounded float/scaled int) so fractional deviations are not truncated to `0`. Add optional `random_seed: Optional[int] = None` to `TimetableOptimizer.solve()` (`solver.parameters.random_seed`) and record `num_workers`, `random_seed`, and `time_limit_seconds` in `OptimizationResult` and `benchmark.py`.
   - **Tests:** Unit test verifying deterministic output with fixed `random_seed` and exact S4 penalty calculation.
   - **Measurable Outcome:** 100% reproducible CP-SAT benchmark runs; zero discrepancy between raw and weighted penalty math.
   - **Research Relevance:** Reproducibility is mandatory for IEEE experimental tables.

2. **Fix Manual-Edit Config Loading & Department View Grid Overwrite**
   - **Files:** `backend/services/timetable_service.py`, `frontend/src/components/timetable/TimetableGrid.tsx`, `frontend/src/pages/TimetableViewerPage.tsx`
   - **Approach:** In `TimetableService.edit_timetable_entry()`, look up the parent `TimetableModel -> OptimizationRunModel -> config_id` and pass `config_id` to `DatabaseAdapter.load_optimizer_inputs(db, config_id=...)` so manual edits validate against the actual `TimeGridConfig` used to generate the timetable. In `TimetableGrid.tsx`, support multiple cells per `(day, period)` slot (for Department-wide view) instead of overwriting `cellMap` keys.
   - **Tests:** API test generating a timetable with a custom break period and verifying `PUT /entries/{id}` rejects moves into that custom break.
   - **Measurable Outcome:** Zero false-negatives during manual edit validation; Department view displays all sections without silent cell loss.

3. **Remove Hardcoded UI Metrics & Misleading Status Labels**
   - **Files:** `backend/api/v1/timetable.py`, `backend/schemas.py`, `frontend/src/pages/DashboardPage.tsx`, `frontend/src/pages/GeneratorPage.tsx`, `frontend/src/pages/ReportsPage.tsx`, `frontend/src/components/layout/Navbar.tsx`
   - **Approach:** Add a `GET /api/v1/timetable/latest/analytics` endpoint returning live `faculty_workload`, `lab_utilization`, `academic_term`, and `is_valid` from the latest `OptimizationRunModel`. Update `DashboardPage`, `Navbar`, and `GeneratorPage` to render actual API values (removing hardcoded `/ 64`, static chart arrays, and static `"Zero Hard Clashes"` badges when no valid timetable exists). Update `ReportsPage` to fetch from a live benchmark endpoint or clearly label historical runs.
   - **Tests:** API integration test for `/latest/analytics`; `npm run build` verification.
   - **Measurable Outcome:** 100% of dashboard KPIs, charts, and status badges reflect live database state.

---

## Phase B — Complete CP-SAT Objective and Parallel Batch Scheduling

**Goal:** Implement all 8 soft constraints inside CP-SAT and properly support sub-section batch parallelism (H1 & H8).

### Tasks
1. **Implement S4 (Weekly Workload Balance) and S7 (Lab Utilization/Fragmentation) in CP-SAT**
   - **Files:** `optimizer/soft_constraints.py`, `optimizer/evaluator.py`, `optimizer/engine.py`
   - **Approach:**
     - **S4:** For each faculty $f$ with total weekly load $L_f$ and $|D|$ days, define `dev[f, d] >= |D| * day_load[f, d] - L_f` and `dev[f, d] >= L_f - |D| * day_load[f, d]`, and add `(w_weekly_workload_balance / |D|)` or scaled integer weight to the objective (matching `ScheduleEvaluator`).
     - **S7:** Penalize idle gaps between lab sessions on the same day in the same lab (mirroring `ScheduleEvaluator.s7_fragmentation` using `z[s, d, p, l]` active indicators).
     - Expose `s6_undesirable_slots` in `TimeGridConfig` / `SoftConstraintBuilder` so S6 is configurable, not hardcoded.
   - **Tests:** Unit tests verifying CP-SAT `objective_value` equals `ScheduleEvaluator.evaluate(schedule).total_weighted_penalty` when all weights are enabled.
   - **Measurable Outcome:** Exact 1:1 alignment between CP-SAT internal objective value and independent `ScheduleEvaluator` score.
   - **Research Relevance:** Eliminates unmodeled objective terms; enables true multi-objective sensitivity analysis.

2. **Parallel Sub-Section Batch Practical Scheduling (H1 & H8)**
   - **Files:** `optimizer/models.py`, `optimizer/preprocessor.py`, `optimizer/hard_constraints.py`, `optimizer/validator.py`, `optimizer/baseline_greedy.py`, `backend/adapter.py`
   - **Approach:**
     - Load `BatchModel` into `DataPreprocessor` and `SchedulableSession` so batch assignments use `batch.student_count` (H8) instead of `section.student_count`.
     - Update **H1** in `hard_constraints.py`, `validator.py`, and `baseline_greedy.py`:
       - Whole-section sessions (`batch_id is None`) conflict with *all* sessions of that `section_id`.
       - Batch-specific sessions (`batch_id = b`) conflict with whole-section sessions and sessions of the *same* `batch_id = b`, while allowing distinct batches ($b_1 \ne b_2$) of the same section to run concurrently in separate labs with separate faculty.
   - **Tests:** Unit test where Section `CSE-3A` (60 students) is split into `Batch-1` (30) and `Batch-2` (30) with two 30-seat labs (`LAB_SYS`, `LAB_HW`), proving both batches schedule simultaneously without H1 or H8 violations.
   - **Measurable Outcome:** Supports realistic engineering college lab batching and increases effective weekly timetable capacity.
   - **Research Relevance:** Models hierarchical resource contention (section vs. batch vs. shared lab).

---

## Phase C — Explainable Infeasibility Diagnosis

**Goal:** Transform `INFEASIBLE` solver failures into actionable, human-readable bottleneck diagnostics using CP-SAT assumption literals.

### Tasks
1. **CP-SAT Assumption-Based Bottleneck Extraction**
   - **Files:** `optimizer/hard_constraints.py`, `optimizer/engine.py`, `backend/schemas.py`, `backend/services/generator_service.py`, `frontend/src/pages/GeneratorPage.tsx`
   - **Approach:**
     - Add an optional `diagnose_infeasibility: bool = True` mode in `TimetableOptimizer.solve()`.
     - When the initial solve returns `INFEASIBLE`, build a diagnostic CP-SAT model where soft-relaxed assumption booleans (`model.AddAssumptions([...])`) guard key resource groups:
       - Per-faculty availability & load limits
       - Per-section weekly slot capacity
       - Per-lab-type weekly capacity
     - Call `solver.SufficientAssumptionsForInfeasibility()` (OR-Tools native MUS-like extraction) to identify the exact minimal conflicting entity/constraint group (e.g., `"Lab type SYSTEMS_LAB over-subscribed: 24h required vs 20h available"` or `"Faculty FAC_GRACE capacity exceeded"`).
     - Return `infeasibility_diagnostics: List[str]` in `OptimizationResult` and `GenerationResponse`, and display it in `GeneratorPage.tsx`.
   - **Dependencies:** Native to `ortools>=9.x` (`CpModel.AddAssumptions`, `CpSolver.SufficientAssumptionsForInfeasibility`).
   - **Tests:** Unit tests for 3 distinct infeasibility causes (faculty overload, lab capacity bottleneck, unavailable-slot starvation) verifying the exact culprit ID is reported.
   - **Measurable Outcome:** 100% of tested infeasible cases return specific, accurate root-cause explanations instead of a generic `"INFEASIBLE"` string.
   - **Research Relevance:** **Core IEEE contribution** — Explainable Constraint Optimization for Academic Timetabling.

---

## Phase D — Minimal-Perturbation Rescheduling

**Goal:** Support dynamic mid-semester disruptions (e.g., faculty leave or lab maintenance) while minimizing changes to the already-published timetable.

### Tasks
1. **Perturbation-Minimizing CP-SAT Rescheduler**
   - **Files:** `optimizer/rescheduler.py` (new), `optimizer/engine.py`, `backend/services/timetable_service.py`, `backend/api/v1/timetable.py`, `backend/schemas.py`, `frontend/src/pages/ManualEditorPage.tsx`
   - **Approach:**
     - Given a `baseline_schedule: List[ScheduledSlot]` and a disruption (e.g., updated faculty unavailability or lab outage), construct the standard H1–H13 CP-SAT model.
     - Add a primary perturbation term: for each session $s$ previously at $(d_0, p_0)$ (and lab $l_0$), define `changed[s] = 1 - x[s, d_0, p_0]` (plus lab change indicator if practical).
     - Minimize `W_perturbation * sum(changed[s]) + soft_penalties`, returning the modified schedule, `moved_sessions_count`, and a diff list (`old_slot -> new_slot`).
     - Expose `POST /api/v1/timetable/reschedule` and a UI workflow.
   - **Tests:** Integration test simulating a sudden 1-day faculty unavailability on a valid 64-session schedule and verifying `moved_sessions_count` is minimal (e.g., $\le 4$ sessions moved instead of full regeneration) with 0 hard violations.
   - **Measurable Outcome:** Quantifiable Hamming-distance preservation ($> 90\%$ of existing slots unchanged under single-faculty disruption).
   - **Research Relevance:** Addresses dynamic university timetabling (*Minimal Perturbation Problem*), a recognized IEEE research track.

---

## Phase E — Experimental Benchmarking and Scalability

**Goal:** Produce reproducible, multi-algorithm, multi-scale empirical evidence suitable for an IEEE Results & Discussion section.

### Tasks
1. **Generic Room-Allocation Baseline (Variable-Reduction Ablation)**
   - **Files:** `experiments/generic_room_model.py` (new)
   - **Approach:** Implement an alternative CP-SAT model that treats regular classrooms as decision variables (like generic room-allocation systems) and compare decision-variable count, constraint count, and solve time against our Fixed-Classroom formulation on identical datasets.
   - **Expected Outcome:** Empirical proof of variable/constraint reduction (e.g., $O(|S| \cdot |D| \cdot |P| \cdot |R|)$ avoided) and faster convergence.

2. **Metaheuristic Baseline (Genetic Algorithm / Simulated Annealing)**
   - **Files:** `experiments/ga_baseline.py` (new)
   - **Approach:** Implement a standard penalty-guided Genetic Algorithm (pure Python, no external ML libraries) using the exact same `SchedulableSession` inputs, `TimetableValidator`, and `ScheduleEvaluator`.
   - **Tests:** Automated check that GA outputs are validated by `TimetableValidator`.

3. **Multi-Scale Synthetic Generator & Experiment Runner**
   - **Files:** `experiments/scale_generator.py` (new), `experiments/run_experiments.py` (new), `experiments/results/` (CSV/JSON outputs)
   - **Approach:** Generate deterministic seeded college datasets at 4–5 scales:
     - **S (Small):** 2 depts, 4 sections, 8 faculty, 2 labs (~64 sessions)
     - **M (Medium):** 4 depts, 12 sections, 24 faculty, 5 labs (~210 sessions)
     - **L (Large):** 6 depts, 24 sections, 48 faculty, 10 labs (~430 sessions)
     - **XL (College-Wide):** 8 depts, 40+ sections, 80+ faculty, 16 labs (~750+ sessions)
   - Run CP-SAT (Fixed-Room), CP-SAT (Generic-Room), Greedy, and GA across 5 seeds each; log runtime, feasibility rate, hard violations, raw & weighted S1–S8 penalties, and optimality gap to CSV.
   - **Research Relevance:** Directly generates the comparative tables and scalability plots needed for an IEEE conference paper.

---

## Phase F — Application Completion and Deployment

**Goal:** Complete full-stack usability, academic CRUD, reporting exports, and reproducible deployment.

### Tasks
1. **Academic Year / Term Filtering & Full CRUD**
   - **Files:** `backend/adapter.py`, `backend/api/v1/academic.py`, `backend/services/academic_service.py`, `frontend/src/pages/AcademicPage.tsx`
   - **Approach:** Add `academic_year_id` / `academic_term` filtering to `DatabaseAdapter.load_optimizer_inputs()` and `/timetable/generate`. Add `PUT`/`DELETE` endpoints for academic entities and UI forms for creating/editing entities.

2. **PDF & Excel Timetable Export**
   - **Files:** `backend/services/export_service.py` (new), `backend/api/v1/reports.py` (new), `frontend/src/pages/ReportsPage.tsx`
   - **Dependencies:** `openpyxl`, `reportlab`
   - **Approach:** Generate downloadable `.xlsx` and `.pdf` reports for Section, Faculty, and Lab timetables, plus Optimization Summary.

3. **Docker & PostgreSQL Deployment**
   - **Files:** `Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `.env.example`, `README.md`
   - **Approach:** Containerize FastAPI, React/Nginx, and PostgreSQL with Alembic auto-migration on startup.
   - **Tests:** End-to-end smoke test against PostgreSQL container.
