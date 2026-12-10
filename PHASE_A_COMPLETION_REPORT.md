# Phase A Completion Report — Correctness and Reliability

Phase A of `RESEARCH_UPGRADE_ROADMAP.md` has been completed, verified, and tested. No Phase B–F research features were started yet.

---

## 1. Files Modified

### Optimization Engine & Benchmark
- `optimizer/soft_constraints.py`
- `optimizer/evaluator.py`
- `optimizer/engine.py`
- `optimizer/preprocessor.py`
- `optimizer/hard_constraints.py`
- `optimizer/validator.py`
- `optimizer/baseline_greedy.py`
- `benchmark.py`

### Backend (FastAPI & Database Adapter)
- `backend/adapter.py`
- `backend/schemas.py`
- `backend/services/generator_service.py`
- `backend/services/timetable_service.py`
- `backend/api/v1/timetable.py`

### Frontend (React + TypeScript)
- `frontend/src/types/index.ts`
- `frontend/src/api/timetableApi.ts`
- `frontend/src/components/timetable/TimetableGrid.tsx`
- `frontend/src/components/layout/Navbar.tsx`
- `frontend/src/pages/DashboardPage.tsx`
- `frontend/src/pages/GeneratorPage.tsx`
- `frontend/src/pages/TimetableViewerPage.tsx`
- `frontend/src/pages/ReportsPage.tsx`

### Tests
- `tests/test_optimizer.py`
- `tests/test_api.py`

---

## 2. Bugs Fixed & Implementation Details

1. **Completed CP-SAT Objective (S4 & S7) and Fixed S4 Truncation (Task 1)**
   - **S4 (Weekly Workload Balance):** Implemented `add_s4_weekly_workload_balance_penalties()` in `optimizer/soft_constraints.py` using exact integer ceiling `target_max = ceil(total_load / |D|)` and penalizing `max(0, day_load - target_max)`. This eliminates fractional truncation (`int(abs(load - avg))`) in `optimizer/evaluator.py` and never penalizes faculty for days with zero sessions.
   - **S7 (Lab Fragmentation):** Implemented `add_s7_lab_fragmentation_penalties()` in `optimizer/soft_constraints.py` using coupled `z[s, d, p, l]` lab-occupancy variables to penalize idle gaps between the first and last lab session on a day (excluding official break periods), matching `ScheduleEvaluator`.
   - **Determinism:** Added `random_seed` support to `TimetableOptimizer.solve()`.

2. **Parallel Sub-Section Batch Practical Scheduling (Task 2)**
   - Fixed `DataPreprocessor.generate_sessions()` and `validate_inputs()` to use `Batch.student_count` instead of `Section.student_count` when `batch_id` is set.
   - Fixed `HardConstraintBuilder.add_h1_section_non_overlap()`, `TimetableValidator.validate()`, and `GreedyBaselineScheduler.schedule()` so whole-section sessions block the entire section, same-batch sessions cannot overlap, and distinct batches of the same section can run practicals in parallel.
   - **Critical Bug Caught During Testing:** In `SoftConstraintBuilder.add_s8_section_gap_penalties()`, `sum(busy_terms) == b_var` (where `b_var` is a `BoolVar`) implicitly forbade parallel batches (`sum == 2`). Fixed to `sum(busy_terms) >= 1` reified on `b_var`.

3. **Manual Editing Validation Against Actual Run Config (Task 3)**
   - Fixed `TimetableService.edit_timetable_entry()` to load the `config_id` from `TimetableModel -> OptimizationRunModel` and the timetable's `academic_term` before validating with `TimetableValidator`.

4. **Department Timetable Grid Overwrite (Task 4)**
   - Updated `TimetableGrid.tsx` so `cellMap` stores `TimetableGridCell[]` per `(day, period)` slot, rendering multiple sections' classes (and parallel batches) cleanly without overwriting earlier cells.

5. **Academic Term Filtering End-to-End (Task 5)**
   - Added `academic_term` and `academic_year_id` filtering to `DatabaseAdapter.load_optimizer_inputs()`, `GeneratorService.generate_timetable()`, `TimetableService` view/analytics/benchmark methods, and `/api/v1/timetable/*` endpoints.
   - Removed the hardcoded `"2026-2027 ODD"` term from `GeneratorService` and added term selectors to `GeneratorPage.tsx` and `TimetableViewerPage.tsx`.

6. **Removed Hardcoded Frontend Metrics & Misleading Labels (Task 6)**
   - Added `GET /api/v1/timetable/latest/analytics` and `GET /api/v1/timetable/benchmark`.
   - Updated `Navbar.tsx`, `DashboardPage.tsx`, `GeneratorPage.tsx`, and `ReportsPage.tsx` to display live backend data, show `"No timetable generated"` when empty, and report raw violation counts alongside weighted penalty scores.

---

## 3. Verification Results

### A. Full Pytest Suite (`python -m pytest -v`)
- **Result:** **23 passed, 0 failed** in `13.32s`.
  - `tests/test_api.py`: 8 passed (CRUD, generation, view retrieval, conflict rejection, valid edit, non-default time grid & multi-term isolation, live analytics & benchmark endpoints).
  - `tests/test_database.py`: 3 passed.
  - `tests/test_optimizer.py`: 12 passed (H1–H13, infeasibility, `MODEL_INVALID`, S4/S7 objective-evaluator consistency & sensitivity, parallel batch practicals & capacity).

### B. Frontend Production Build (`cd frontend && npm run build`)
- **Result:** `tsc -b && vite build` succeeded cleanly in `2.64s`.

### C. Updated Benchmark Output (`python benchmark.py`, `random_seed=42`)
```text
==========================================================================================
Performance Metric                 | CP-SAT (OR-Tools)        | Greedy Baseline         
------------------------------------------------------------------------------------------
Solver/Algorithm Status            | OPTIMAL                  | FEASIBLE                
Hard Violations (Validator)        | 0                        | 0                       
Scheduled Sessions                 | 64/64                    | 64/64                   
Execution Time                     | 590.24 ms (0.5902s)      | 0.00 ms (0.000000s)     
------------------------------------------------------------------------------------------
TOTAL WEIGHTED PENALTY SCORE       | 0                        | 425                     
------------------------------------------------------------------------------------------
 COMPONENT BREAKDOWN: [Raw Violations Count | Weighted Penalty (Raw x Weight)]
  - S1 Faculty Gaps (w=8)          | 0 raw  -> 0   pts        | 4 raw  -> 32  pts       
  - S2 Consecutive Load >3 (w=6)   | 0 raw  -> 0   pts        | 0 raw  -> 0   pts       
  - S3 Faculty Overload >4 (w=5)   | 0 raw  -> 0   pts        | 10 raw  -> 50  pts      
  - S4 Workload Variance (w=3)     | 0 raw  -> 0   pts        | 30 raw  -> 90  pts      
  - S5 Subject Day Cluster (w=7)   | 0 raw  -> 0   pts        | 33 raw  -> 231 pts      
  - S6 Undesirable Slots (w=2)     | 0 raw  -> 0   pts        | 0 raw  -> 0   pts       
  - S7 Lab Fragmentation (w=4)     | 0 raw  -> 0   pts        | 4 raw  -> 16  pts       
  - S8 Student Section Gaps (w=6)  | 0 raw  -> 0   pts        | 1 raw  -> 6   pts       
==========================================================================================
Optimization Result: CP-SAT reduces timetable penalties by 100.0% compared to Greedy.
```
*Note:* Because S4 and S7 are now included inside CP-SAT's objective, CP-SAT eliminated all 8 soft-constraint penalties (`0` vs `425`) on this 4-section dataset. Larger, tighter datasets (Phase E) will produce non-zero Pareto tradeoffs.

---

## 4. Remaining Limitations (Addressed in Phases C–F)
1. **Explainable Infeasibility Diagnostics:** Over-constrained inputs currently return `INFEASIBLE` without identifying the specific bottleneck resource (planned for Phase C).
2. **Minimal-Perturbation Rescheduling:** No automated disruption-minimizing rescheduler yet (planned for Phase D).
3. **Large-Scale & Multi-Algorithm Benchmarking:** Only tested on the 4-section synthetic dataset against Greedy; generic-room CP-SAT, Genetic Algorithm, and 4→60 section scalability experiments are planned for Phase E.
4. **Full CRUD & Exports:** `PUT`/`DELETE` academic entity endpoints, PDF/Excel exports, and Docker/PostgreSQL compose are planned for Phase F.
