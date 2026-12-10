# Phase E — Experimental Benchmarking and Scalability Evaluation Report

**Project:** AI-Based Academic Timetable and Resource Optimization System  
**Date:** 2026-11-25  
**Scope:** Reproducible experimental evaluation of CP-SAT vs. Greedy baseline across synthetic college scales, resource contention stress sweeps, soft-constraint ablation, weight sensitivity, and explainable infeasibility / partial scheduling.

---

## 1. Experimental Setup & Reproducibility

All experiments were executed in a single controlled environment and persisted as deterministic artifacts under `experiments/`:

- **Hardware & OS:** `Windows-10-10.0.19045-SP0`, `8` logical CPU cores, `15.73 GB` RAM
- **Runtime & Solver:** Python `3.11.0`, Google OR-Tools `9.15.6755`, `psutil 7.2.1`, `matplotlib 3.11.0`
- **Solver Configuration:** `num_workers = 4`, uniform `time_limit_seconds = 30.0` (Suites 1–3) and `20.0` (Suite 4), deterministic random seeds `[42, 101, 202]`
- **Reproducibility Artifacts:**
  - Dataset generator: [scale_generator.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/scale_generator.py)
  - Experiment runner: [run_experiments.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/run_experiments.py)
  - Plot generator: [generate_plots.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/generate_plots.py)
  - Dataset metadata: `experiments/datasets/*_seed42.json`
  - Raw results: `experiments/results/environment.json`, `scalability_runs.csv`, `scalability_summary.csv`, `scalability_summary.json`, `stress_sweeps.csv`, `ablation_and_weights.csv`, `infeasibility_partial.csv`, `infeasibility_partial.json`

---

## 2. Synthetic Dataset Design & Assumptions

Four deterministic synthetic college scales were generated:

| Scale Key | Label | Departments | Sections | Faculty | Sys Labs | HW Labs | Sessions |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `small_2s_10f` | Small | 2 | 2 | 10 | 1 | 1 | 32 |
| `medium_8s_25f` | Medium | 3 | 8 | 25 | 2 | 2 | 128 |
| `large_20s_60f` | Large | 4 | 20 | 60 | 4 | 4 | 320 |
| `xlarge_40s_100f` | Extra Large | 5 | 40 | 100 | 8 | 8 | 640 |

**Assumptions:**
- 5 days/week, 7 periods/day with period `3` as break (6 teachable periods/day = 30 teachable periods/week).
- Each section has `16` schedulable sessions (`12` theory 1h + `4` parallel batch 2h practicals = `20` session-periods/section).
- Default faculty limits: `max_daily_periods = 4`, `max_weekly_periods = 18`, `min_daily_free_periods = 1`, eligibility pool size `3` per subject, and `5%` external cross-branch lab block ratio.
- **Note on Validity:** All datasets are **synthetic**. Results characterize algorithmic behavior on structured synthetic instances and do **not** claim empirical validation on real-world institutional timetable data.

---

## 3. Experiment 1: Scalability & CP-SAT vs. Greedy Baseline

Each scale was evaluated over `3` seeds (`42, 101, 202`) with a uniform `30.0s` CP-SAT solver time limit:

| Scale (Sessions) | Solver | Feasible Runs | Time Mean (s) | Time Median (s) | Time Std (s) | Time Min–Max (s) | First Feasible Mean (s) | Penalty Mean ± Std | Completeness Mean (%) | Peak `tracemalloc` (MB) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Small (32) | **CP-SAT** | 3/3 | 1.2829 | 1.3175 | 0.0858 | 1.1852–1.3460 | 1.0908 | **0.0 ± 0.0** | **100.0%** | 0.4503 |
| Small (32) | **Greedy** | 3/3 | **0.0098** | 0.0098 | 0.0013 | 0.0085–0.0110 | 0.0098 | 213.33 ± 8.39 | **100.0%** | 0.0390 |
| Medium (128) | **CP-SAT** | 3/3 | 26.6456 | 25.1170 | 5.6390 | 21.9285–32.8914 | 14.7880 | **0.0 ± 0.0** | **100.0%** | 5.1290 |
| Medium (128) | **Greedy** | 3/3 | **0.0553** | 0.0501 | 0.0091 | 0.0499–0.0658 | 0.0553 | 877.67 ± 24.19 | **100.0%** | 0.1563 |
| Large (320) | **CP-SAT** | 0/3 (`UNKNOWN`) | 85.8477 | 89.9036 | 9.6595 | 74.8216–92.8180 | — | — | 0.0% | 28.8933 |
| Large (320) | **Greedy** | 0/3 (`INCOMPLETE`) | **0.2452** | 0.2057 | 0.0735 | 0.1999–0.3300 | — | 2186.33 ± 96.00 | 99.17% | 0.3973 |
| Extra Large (640) | **CP-SAT** | 0/3 (`UNKNOWN`) | 225.9481 | 225.7545 | 9.4340 | 216.6124–235.4774 | — | — | 0.0% | 109.8820 |
| Extra Large (640) | **Greedy** | 0/3 (`INCOMPLETE`) | **0.8043** | 0.7766 | 0.0713 | 0.7510–0.8853 | — | 4275.33 ± 148.54 | 99.22% | 0.8850 |

**Key Observations:**
1. **Quality Advantage of CP-SAT:** On Small and Medium scales, CP-SAT achieves `0.0` weighted soft penalty (`OPTIMAL`, `0` hard violations, `100%` completeness), eliminating `213.33` (Small) and `877.67` (Medium) penalty points incurred by the Greedy baseline.
2. **Speed vs. Completeness Trade-off:** Greedy executes in `< 1s` across all scales (`0.0098s` to `0.8043s`), but fails to produce a complete feasible schedule on Large (`99.17%`) and Extra Large (`99.22%`) instances.
3. **Model Construction Bottleneck at Large/Extra Large Scales:** On Large (`320` sessions) and Extra Large (`640` sessions), CP-SAT returned `UNKNOWN` within the `30.0s` solver search limit. Total wall time (`85.85s` and `225.95s`) exceeded `30.0s` because Python-side CP-SAT variable/constraint construction scales super-linearly before `solver.Solve()` begins.

![Scalability Runtime Comparison](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/plots/scalability_runtime_comparison.png)
![Scalability Quality and Completeness](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/plots/scalability_quality_and_completeness.png)

---

## 4. Experiment 2: Resource Contention Stress Sweeps (`medium_8s_25f`, seed=42)

| Sweep Type | Parameter | Value | CP-SAT Status | CP-SAT Time (s) | CP-SAT Penalty | CP-SAT Lab Util (%) | Greedy Status | Greedy Comp (%) | Greedy Penalty |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Shared Lab Count | `labs_per_type` | `1` | `UNKNOWN` | 36.5764 | — | — | `INCOMPLETE` | 90.62% | 768 |
| Shared Lab Count | `labs_per_type` | `2` | `OPTIMAL` | 26.9865 | 0 | 16.0 | `FEASIBLE` | 100.0% | 859 |
| Shared Lab Count | `labs_per_type` | `3` | `OPTIMAL` | 20.7338 | 0 | 10.67 | `FEASIBLE` | 100.0% | 854 |
| Shared Lab Count | `labs_per_type` | `4` | `OPTIMAL` | 23.6242 | 0 | 8.0 | `FEASIBLE` | 100.0% | 880 |
| Faculty Eligibility | `eligibility_pool_size` | `1` | `OPTIMAL` | 23.3190 | 0 | 16.0 | `FEASIBLE` | 100.0% | 867 |
| Faculty Eligibility | `eligibility_pool_size` | `2` | `OPTIMAL` | 24.6791 | 0 | 16.0 | `FEASIBLE` | 100.0% | 867 |
| Faculty Eligibility | `eligibility_pool_size` | `3` | `OPTIMAL` | 26.3577 | 0 | 16.0 | `FEASIBLE` | 100.0% | 859 |
| Faculty Eligibility | `eligibility_pool_size` | `5` | `OPTIMAL` | 30.4430 | 0 | 16.0 | `FEASIBLE` | 100.0% | 864 |
| Cross-Branch Contention | `external_block_ratio` | `0.0` | `OPTIMAL` | 29.7920 | 0 | 16.0 | `FEASIBLE` | 100.0% | 855 |
| Cross-Branch Contention | `external_block_ratio` | `0.10` | `FEASIBLE` | 36.2314 | 14 | 16.0 | `FEASIBLE` | 100.0% | 863 |
| Cross-Branch Contention | `external_block_ratio` | `0.25` | `UNKNOWN` | 36.2864 | — | — | `INCOMPLETE` | 98.44% | 867 |
| Cross-Branch Contention | `external_block_ratio` | `0.40` | `UNKNOWN` | 36.4915 | — | — | `INCOMPLETE` | 91.41% | 692 |

**Key Observations:**
- **Lab Contention Threshold:** With `1` lab per type, 8 sections (32 practical blocks) exceed single-lab capacity or cause severe bottlenecks (`UNKNOWN` in 30s for CP-SAT; `90.62%` for Greedy). Adding a second lab per type restores `OPTIMAL` `0`-penalty scheduling.
- **Eligibility Branching Factor:** Increasing `eligibility_pool_size` from `1` to `5` increases CP-SAT solve time from `23.32s` to `30.44s` due to the larger faculty-selection search space.
- **Cross-Branch Contention:** Up to `10%` external lab blocking remains feasible (`14` penalty), while `25%–40%` external blocking causes CP-SAT to time out (`UNKNOWN`) and Greedy to drop sessions (`98.44%`, `91.41%`).

![Stress Sweeps](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/plots/stress_sweeps.png)

---

## 5. Experiment 3: Soft-Constraint Ablation & Weight Sensitivity (`medium_8s_25f`, seed=42)

| Group | Config | Status | Time (s) | Solver Obj | Evaluator (Active) | Match | Default Penalty | Shifted Raw Metric |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| Ablation | `baseline_all` | `OPTIMAL` | 27.7284 | 0.0 | 0 | `True` | 0 | All `0` |
| Ablation | `no_s1_faculty_gaps` | `OPTIMAL` | 23.3071 | 0.0 | 0 | `True` | 216 | `s1_faculty_gaps = 27` |
| Ablation | `no_s2_consecutive` | `OPTIMAL` | 25.4137 | 0.0 | 0 | `True` | 0 | All `0` |
| Ablation | `no_s3_daily_overload` | `OPTIMAL` | 27.0981 | 0.0 | 0 | `True` | 0 | All `0` |
| Ablation | `no_s4_weekly_balance` | `OPTIMAL` | 21.0643 | 0.0 | 0 | `True` | 108 | `s4_workload_variance = 36` |
| Ablation | `no_s5_subject_dist` | `OPTIMAL` | 32.8489 | 0.0 | 0 | `True` | 133 | `s5_subject_distribution_excess = 19` |
| Ablation | `no_s6_undesirable` | `OPTIMAL` | 29.1858 | 0.0 | 0 | `True` | 12 | `s6_undesirable_slots = 6` |
| Ablation | `no_s7_lab_frag` | `OPTIMAL` | 28.0851 | 0.0 | 0 | `True` | 20 | `s7_lab_fragmentation = 5` |
| Ablation | `no_s8_section_gaps` | `OPTIMAL` | 31.5113 | 0.0 | 0 | `True` | 144 | `s8_section_gaps = 24` |
| Profile | `faculty_first` | `OPTIMAL` | 28.1149 | 0.0 | 0 | `True` | 0 | All `0` |
| Profile | `student_first` | `OPTIMAL` | 26.7423 | 0.0 | 0 | `True` | 0 | All `0` |
| Profile | `minimal_gaps` | `FEASIBLE` | 36.8438 | 13.0 | 10 | `False` | 10 | `s6=3, s7=1` |

**Key Observations:**
- Disabling `S1`, `S4`, `S5`, `S6`, `S7`, or `S8` individually caused immediate degradation in that exact metric (`s1=27`, `s4=36`, `s5=19`, `s6=6`, `s7=5`, `s8=24`), confirming each term actively optimizes schedule quality.
- `S2` and `S3` stayed `0` even when disabled on this instance because hard daily limits (`max_daily_periods=4`) already constrained consecutive/daily load.
- **Consistency Note:** CP-SAT `objective_value` matched `ScheduleEvaluator` on `11/12` configurations. On `minimal_gaps` (`FEASIBLE`, hit 30s limit), CP-SAT reported `13.0` while `ScheduleEvaluator` computed `10` (`s6=3*2 + s7=1*4`), a `3`-point discrepancy in an intermediate non-optimal solution.

![Ablation and Weight Sensitivity](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/plots/ablation_and_weights.png)

---

## 6. Experiment 4: Infeasibility Diagnostics & Partial Scheduling (`medium_8s_25f`, seed=42, 20s limit)

| Scenario | Strict Status | Strict Time (s) | Proven Infeasible | Diag Items & Categories | Partial Status | Partial Scheduled | Hard Violations |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| `feasible_baseline` | `OPTIMAL` | 23.9016 | — | `0` items | `FEASIBLE` | `128/128 (100.0%)` | `0` |
| `infeasible_zero_labs` | `MODEL_INVALID` | 0.0018 | `False` | `32` (`LABORATORY_CONSTRAINT`) | `MODEL_INVALID` | `0/128 (0.0%)` | — |
| `infeasible_tight_weekly_cap` | `INFEASIBLE` | 17.3215 | `True` | `1` (`TIME_CONFIGURATION`) | `FEASIBLE` | `83/128 (64.84%)` | `0` |
| `infeasible_zero_eligibility` | `MODEL_INVALID` | 0.0021 | `False` | `64` (`FACULTY_ELIGIBILITY`) | `MODEL_INVALID` | `0/128 (0.0%)` | — |
| `infeasible_heavy_external_blocks` | `INFEASIBLE` | 5.2569 | `True` | `5` (`LABORATORY_CONSTRAINT;SECTION_CONFLICT`) | `OPTIMAL` | `97/128 (75.78%)` | `0` |
| `infeasible_faculty_unavailability` | `INFEASIBLE` | 5.7590 | `True` | `23` (`FACULTY_AVAILABILITY;SECTION_CONFLICT`) | `FEASIBLE` | `48/128 (37.50%)` | `0` |

**Key Observations:**
- Structural input errors (`zero_labs`, `zero_eligibility`) are caught in `~0.002s` during preprocessing (`MODEL_INVALID`) with exact diagnostic counts (`32` and `64`).
- Solver-level infeasibilities (`tight_weekly_cap`, `heavy_external_blocks`, `faculty_unavailability`) are proven infeasible with actionable root-cause categories, and `allow_partial=True` recovers valid partial timetables (`64.84%`, `75.78%`, `37.50%`) with **`0` hard constraint violations**.

![Infeasibility and Partial Recovery](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/plots/infeasibility_partial_recovery.png)

---

## 7. Regression Verification

After the final code edit (adding `_FirstSolutionTimerCallback` to [engine.py](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/optimizer/engine.py)), the full test suite was executed:

- Command: `python -m pytest -v`
- Result: **`49 passed, 1 warning in 28.54s`** (`0` failures, `0` skipped).

---

## 8. Limitations & Conclusions

1. **Conclusions:** CP-SAT delivers provably optimal (`0`-penalty, `100%` complete, `0`-violation) schedules on Small and Medium synthetic instances where Greedy incurs `213–878` soft penalty points, and Phase C diagnostics + partial scheduling reliably explain infeasibility and recover valid partial schedules (`0` hard violations).
2. **Scalability Limitation:** On Large (`320` sessions) and Extra Large (`640` sessions) instances, Python-side CP-SAT model construction (`~55s` and `~195s`) plus a `30.0s` search limit yields `UNKNOWN`. Future optimization work should prune/vectorize model construction or apply hierarchical/departmental decomposition.
3. **Evaluator Alignment Limitation:** One intermediate `FEASIBLE` solution (`minimal_gaps`) showed a `3`-point difference between CP-SAT `objective_value` (`13.0`) and `ScheduleEvaluator` (`10`); this edge case should be audited in future work.
