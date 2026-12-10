"""Reproducible experimental benchmarking suite (Phase E)."""

from __future__ import annotations

import csv
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import ortools
import psutil

from experiments.scale_generator import (
    SCALE_CONFIGS,
    generate_experimental_dataset,
    save_dataset_metadata_json,
)
from optimizer.baseline_greedy import GreedyBaselineScheduler
from optimizer.engine import SolverStatus, TimetableOptimizer
from optimizer.evaluator import ScheduleEvaluator
from optimizer.models import FacultyAvailability, SoftConstraintWeights

ROOT_DIR = Path(__file__).resolve().parent.parent
DATASETS_DIR = ROOT_DIR / "experiments" / "datasets"
RESULTS_DIR = ROOT_DIR / "experiments" / "results"

SEEDS = [42, 101, 202]
TIME_LIMIT_SECONDS = 30.0
NUM_WORKERS = 4


def _ensure_dirs() -> None:
    DATASETS_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _get_environment_metadata() -> Dict[str, Any]:
    mem = psutil.virtual_memory()
    return {
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "ortools_version": getattr(ortools, "__version__", "unknown"),
        "cpu_logical_cores": os.cpu_count(),
        "total_ram_gb": round(mem.total / (1024**3), 2),
        "seeds": SEEDS,
        "time_limit_seconds": TIME_LIMIT_SECONDS,
        "num_workers": NUM_WORKERS,
    }


def _rss_mb() -> float:
    return psutil.Process(os.getpid()).memory_info().rss / (1024**2)


def _compute_stats(values: List[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"mean": None, "median": None, "std": None, "min": None, "max": None}
    return {
        "mean": round(statistics.mean(values), 4),
        "median": round(statistics.median(values), 4),
        "std": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
        "min": round(min(values), 4),
        "max": round(max(values), 4),
    }


def _evaluate_schedule(dataset: Dict[str, Any], sessions: List[Any], schedule: List[Any], weights: SoftConstraintWeights) -> Dict[str, Any]:
    if not schedule:
        return {
            "s1_faculty_gaps": None,
            "s2_consecutive_workload": None,
            "s3_daily_overload": None,
            "s4_workload_variance": None,
            "s5_subject_distribution_excess": None,
            "s6_undesirable_slots": None,
            "s7_lab_fragmentation": None,
            "s8_section_gaps": None,
            "total_weighted_penalty": None,
        }
    evaluator = ScheduleEvaluator(dataset["time_config"], sessions, weights=weights)
    breakdown = evaluator.evaluate(schedule)
    return asdict(breakdown)


def _run_cpsat_once(
    dataset: Dict[str, Any],
    seed: int,
    time_limit: float = TIME_LIMIT_SECONDS,
    weights: Optional[SoftConstraintWeights] = None,
    allow_partial: bool = False,
    diagnose_infeasibility: bool = False,
) -> Dict[str, Any]:
    w = weights or SoftConstraintWeights()
    opt = TimetableOptimizer(
        time_config=dataset["time_config"],
        departments=dataset["departments"],
        sections=dataset["sections"],
        laboratories=dataset["laboratories"],
        subjects=dataset["subjects"],
        faculty=dataset["faculty"],
        faculty_eligibility=dataset["faculty_eligibility"],
        faculty_availability=dataset["faculty_availability"],
        assignments=dataset["assignments"],
        weights=w,
        batches=dataset["batches"],
        external_lab_blocks=dataset["external_lab_blocks"],
    )
    sessions = opt.preprocessor.generate_sessions()
    total_sessions = len(sessions)

    tracemalloc.start()
    t0 = time.perf_counter()
    res = opt.solve(
        time_limit_seconds=time_limit,
        num_workers=NUM_WORKERS,
        random_seed=seed,
        allow_partial=allow_partial,
        diagnose_infeasibility=diagnose_infeasibility,
    )
    wall_time = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    vr = res.validation_report
    has_sched = len(res.schedule) > 0
    completeness_pct = round((len(res.schedule) / total_sessions * 100.0) if total_sessions else 0.0, 2)

    active_eval = _evaluate_schedule(dataset, sessions, res.schedule, w) if has_sched else _evaluate_schedule(dataset, sessions, [], w)
    default_eval = _evaluate_schedule(dataset, sessions, res.schedule, SoftConstraintWeights()) if has_sched else _evaluate_schedule(dataset, sessions, [], SoftConstraintWeights())

    fac_loads = list(vr.faculty_workload.values()) if (vr and vr.faculty_workload) else []
    lab_utils = list(vr.lab_utilization.values()) if (vr and vr.lab_utilization) else []

    return {
        "result": res,
        "sessions": sessions,
        "sessions_count": total_sessions,
        "status": res.status.value,
        "is_feasible": res.status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE),
        "solve_time_seconds": round(res.solve_time_seconds, 4),
        "wall_time_seconds": round(wall_time, 4),
        "first_feasible_time_seconds": round(res.first_feasible_time_seconds, 4) if res.first_feasible_time_seconds is not None else None,
        "peak_tracemalloc_mb": round(peak_bytes / (1024**2), 3),
        "rss_mb": round(_rss_mb(), 2),
        "scheduled_count": len(res.schedule),
        "unscheduled_count": res.unscheduled_count,
        "completeness_pct": completeness_pct,
        "is_valid": vr.is_valid if vr else False,
        "hard_violations": vr.hard_violations_count if vr else None,
        "objective_value": round(res.objective_value, 4) if res.objective_value is not None else None,
        "active_eval": active_eval,
        "default_eval": default_eval,
        "faculty_load_min": min(fac_loads) if fac_loads else None,
        "faculty_load_max": max(fac_loads) if fac_loads else None,
        "faculty_load_mean": round(statistics.mean(fac_loads), 2) if fac_loads else None,
        "faculty_load_std": round(statistics.stdev(fac_loads), 2) if len(fac_loads) > 1 else 0.0,
        "lab_util_mean": round(statistics.mean(lab_utils), 2) if lab_utils else None,
    }


def _run_greedy_once(dataset: Dict[str, Any], sessions: List[Any]) -> Dict[str, Any]:
    scheduler = GreedyBaselineScheduler(
        time_config=dataset["time_config"],
        departments=dataset["departments"],
        sections=dataset["sections"],
        laboratories=dataset["laboratories"],
        subjects=dataset["subjects"],
        faculty=dataset["faculty"],
        faculty_eligibility=dataset["faculty_eligibility"],
        faculty_availability=dataset["faculty_availability"],
        assignments=dataset["assignments"],
        batches=dataset["batches"],
        external_lab_blocks=dataset["external_lab_blocks"],
    )
    total_sessions = len(sessions)

    tracemalloc.start()
    t0 = time.perf_counter()
    res = scheduler.schedule()
    wall_time = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    vr = res.validation_report
    completeness_pct = round((res.scheduled_sessions_count / total_sessions * 100.0) if total_sessions else 0.0, 2)
    default_eval = _evaluate_schedule(dataset, sessions, res.schedule, SoftConstraintWeights()) if res.schedule else _evaluate_schedule(dataset, sessions, [], SoftConstraintWeights())

    fac_loads = list(vr.faculty_workload.values()) if (vr and vr.faculty_workload) else []
    lab_utils = list(vr.lab_utilization.values()) if (vr and vr.lab_utilization) else []

    return {
        "sessions_count": total_sessions,
        "status": "FEASIBLE" if res.is_feasible else "INCOMPLETE",
        "is_feasible": res.is_feasible,
        "solve_time_seconds": round(res.solve_time_seconds, 6),
        "wall_time_seconds": round(wall_time, 6),
        "first_feasible_time_seconds": round(res.solve_time_seconds, 6) if res.is_feasible else None,
        "peak_tracemalloc_mb": round(peak_bytes / (1024**2), 3),
        "rss_mb": round(_rss_mb(), 2),
        "scheduled_count": res.scheduled_sessions_count,
        "unscheduled_count": total_sessions - res.scheduled_sessions_count,
        "completeness_pct": completeness_pct,
        "is_valid": vr.is_valid if vr else False,
        "hard_violations": vr.hard_violations_count if vr else None,
        "objective_value": default_eval["total_weighted_penalty"],
        "default_eval": default_eval,
        "faculty_load_min": min(fac_loads) if fac_loads else None,
        "faculty_load_max": max(fac_loads) if fac_loads else None,
        "faculty_load_mean": round(statistics.mean(fac_loads), 2) if fac_loads else None,
        "faculty_load_std": round(statistics.stdev(fac_loads), 2) if len(fac_loads) > 1 else 0.0,
        "lab_util_mean": round(statistics.mean(lab_utils), 2) if lab_utils else None,
    }


def run_suite_1_scalability() -> List[Dict[str, Any]]:
    print("\n=== SUITE 1: Scalability & CP-SAT vs Greedy ===", flush=True)
    rows: List[Dict[str, Any]] = []
    summary_rows: List[Dict[str, Any]] = []

    for scale_key in SCALE_CONFIGS:
        cp_runs: List[Dict[str, Any]] = []
        gr_runs: List[Dict[str, Any]] = []

        for seed in SEEDS:
            dataset = generate_experimental_dataset(scale_key, seed=seed)
            if seed == SEEDS[0]:
                save_dataset_metadata_json(dataset, str(DATASETS_DIR / f"{scale_key}_seed{seed}.json"))

            print(f"  [{scale_key}] seed={seed} -> running CP-SAT...", flush=True)
            cp = _run_cpsat_once(dataset, seed=seed, time_limit=TIME_LIMIT_SECONDS)
            cp_row = {
                "scale": scale_key,
                "label": SCALE_CONFIGS[scale_key]["label"],
                "num_sections": SCALE_CONFIGS[scale_key]["num_sections"],
                "num_faculty": SCALE_CONFIGS[scale_key]["num_faculty"],
                "sessions": cp["sessions_count"],
                "seed": seed,
                "solver": "CP-SAT",
                "status": cp["status"],
                "is_feasible": cp["is_feasible"],
                "solve_time_seconds": cp["solve_time_seconds"],
                "first_feasible_time_seconds": cp["first_feasible_time_seconds"],
                "peak_tracemalloc_mb": cp["peak_tracemalloc_mb"],
                "rss_mb": cp["rss_mb"],
                "scheduled_count": cp["scheduled_count"],
                "completeness_pct": cp["completeness_pct"],
                "hard_violations": cp["hard_violations"],
                "objective_value": cp["objective_value"],
                **cp["default_eval"],
                "faculty_load_mean": cp["faculty_load_mean"],
                "faculty_load_std": cp["faculty_load_std"],
                "lab_util_mean": cp["lab_util_mean"],
            }
            rows.append(cp_row)
            cp_runs.append(cp_row)
            print(
                f"     CP-SAT: status={cp['status']} time={cp['solve_time_seconds']}s "
                f"first={cp['first_feasible_time_seconds']}s penalty={cp['default_eval']['total_weighted_penalty']} "
                f"comp={cp['completeness_pct']}%",
                flush=True,
            )

            print(f"  [{scale_key}] seed={seed} -> running Greedy...", flush=True)
            gr = _run_greedy_once(dataset, cp["sessions"])
            gr_row = {
                "scale": scale_key,
                "label": SCALE_CONFIGS[scale_key]["label"],
                "num_sections": SCALE_CONFIGS[scale_key]["num_sections"],
                "num_faculty": SCALE_CONFIGS[scale_key]["num_faculty"],
                "sessions": gr["sessions_count"],
                "seed": seed,
                "solver": "Greedy",
                "status": gr["status"],
                "is_feasible": gr["is_feasible"],
                "solve_time_seconds": gr["solve_time_seconds"],
                "first_feasible_time_seconds": gr["first_feasible_time_seconds"],
                "peak_tracemalloc_mb": gr["peak_tracemalloc_mb"],
                "rss_mb": gr["rss_mb"],
                "scheduled_count": gr["scheduled_count"],
                "completeness_pct": gr["completeness_pct"],
                "hard_violations": gr["hard_violations"],
                "objective_value": gr["objective_value"],
                **gr["default_eval"],
                "faculty_load_mean": gr["faculty_load_mean"],
                "faculty_load_std": gr["faculty_load_std"],
                "lab_util_mean": gr["lab_util_mean"],
            }
            rows.append(gr_row)
            gr_runs.append(gr_row)
            print(
                f"     Greedy: status={gr['status']} time={gr['solve_time_seconds']}s "
                f"penalty={gr['default_eval']['total_weighted_penalty']} comp={gr['completeness_pct']}%",
                flush=True,
            )

        for solver_name, group in [("CP-SAT", cp_runs), ("Greedy", gr_runs)]:
            times = [float(r["solve_time_seconds"]) for r in group]
            firsts = [float(r["first_feasible_time_seconds"]) for r in group if r["first_feasible_time_seconds"] is not None]
            penalties = [float(r["total_weighted_penalty"]) for r in group if r["total_weighted_penalty"] is not None]
            comps = [float(r["completeness_pct"]) for r in group]
            mems = [float(r["peak_tracemalloc_mb"]) for r in group]
            t_stats = _compute_stats(times)
            f_stats = _compute_stats(firsts)
            p_stats = _compute_stats(penalties)
            c_stats = _compute_stats(comps)
            m_stats = _compute_stats(mems)
            summary_rows.append({
                "scale": scale_key,
                "label": SCALE_CONFIGS[scale_key]["label"],
                "num_sections": SCALE_CONFIGS[scale_key]["num_sections"],
                "num_faculty": SCALE_CONFIGS[scale_key]["num_faculty"],
                "sessions": group[0]["sessions"],
                "solver": solver_name,
                "runs": len(group),
                "feasible_runs": sum(1 for r in group if r["is_feasible"]),
                "time_mean": t_stats["mean"],
                "time_median": t_stats["median"],
                "time_std": t_stats["std"],
                "time_min": t_stats["min"],
                "time_max": t_stats["max"],
                "first_time_mean": f_stats["mean"],
                "penalty_mean": p_stats["mean"],
                "penalty_std": p_stats["std"],
                "completeness_mean": c_stats["mean"],
                "peak_mem_mb_mean": m_stats["mean"],
            })

    _write_csv(RESULTS_DIR / "scalability_runs.csv", rows)
    _write_csv(RESULTS_DIR / "scalability_summary.csv", summary_rows)
    with open(RESULTS_DIR / "scalability_summary.json", "w", encoding="utf-8") as f:
        json.dump({"environment": _get_environment_metadata(), "summary": summary_rows}, f, indent=2)
    return rows


def run_suite_2_stress_sweeps() -> List[Dict[str, Any]]:
    print("\n=== SUITE 2: Resource Contention Stress Sweeps (medium_8s_25f, seed=42) ===", flush=True)
    rows: List[Dict[str, Any]] = []
    configs: List[Dict[str, Any]] = []

    for labs in [1, 2, 3, 4]:
        configs.append({
            "sweep_type": "shared_lab_count",
            "param_name": "labs_per_type",
            "param_value": labs,
            "kwargs": {"override_sys_labs": labs, "override_hw_labs": labs},
        })
    for pool in [1, 2, 3, 5]:
        configs.append({
            "sweep_type": "eligibility_restrictiveness",
            "param_name": "eligibility_pool_size",
            "param_value": pool,
            "kwargs": {"eligibility_pool_size": pool},
        })
    for ratio in [0.0, 0.10, 0.25, 0.40]:
        configs.append({
            "sweep_type": "external_branch_contention",
            "param_name": "external_block_ratio",
            "param_value": ratio,
            "kwargs": {"external_block_ratio": ratio},
        })

    for cfg in configs:
        dataset = generate_experimental_dataset("medium_8s_25f", seed=42, **cfg["kwargs"])
        cp = _run_cpsat_once(dataset, seed=42, time_limit=TIME_LIMIT_SECONDS)
        gr = _run_greedy_once(dataset, cp["sessions"])
        row = {
            "sweep_type": cfg["sweep_type"],
            "param_name": cfg["param_name"],
            "param_value": cfg["param_value"],
            "cpsat_status": cp["status"],
            "cpsat_time_s": cp["solve_time_seconds"],
            "cpsat_first_s": cp["first_feasible_time_seconds"],
            "cpsat_completeness_pct": cp["completeness_pct"],
            "cpsat_hard_violations": cp["hard_violations"],
            "cpsat_penalty": cp["default_eval"]["total_weighted_penalty"],
            "cpsat_lab_util_mean": cp["lab_util_mean"],
            "cpsat_fac_load_max": cp["faculty_load_max"],
            "greedy_status": gr["status"],
            "greedy_time_s": gr["solve_time_seconds"],
            "greedy_completeness_pct": gr["completeness_pct"],
            "greedy_penalty": gr["default_eval"]["total_weighted_penalty"],
        }
        rows.append(row)
        print(
            f"  [{cfg['sweep_type']}={cfg['param_value']}] CP-SAT={cp['status']} ({cp['solve_time_seconds']}s, "
            f"pen={cp['default_eval']['total_weighted_penalty']}) | Greedy={gr['status']} ({gr['completeness_pct']}%, "
            f"pen={gr['default_eval']['total_weighted_penalty']})",
            flush=True,
        )

    _write_csv(RESULTS_DIR / "stress_sweeps.csv", rows)
    return rows


def run_suite_3_ablation_and_weights() -> List[Dict[str, Any]]:
    print("\n=== SUITE 3: Soft-Constraint Ablation & Weight Sensitivity (medium_8s_25f, seed=42) ===", flush=True)
    dataset = generate_experimental_dataset("medium_8s_25f", seed=42)
    rows: List[Dict[str, Any]] = []

    experiments = [
        ("ablation", "baseline_all", SoftConstraintWeights()),
        ("ablation", "no_s1_faculty_gaps", SoftConstraintWeights(w_faculty_gaps=0)),
        ("ablation", "no_s2_consecutive", SoftConstraintWeights(w_consecutive_workload=0)),
        ("ablation", "no_s3_daily_overload", SoftConstraintWeights(w_daily_workload_balance=0)),
        ("ablation", "no_s4_weekly_balance", SoftConstraintWeights(w_weekly_workload_balance=0)),
        ("ablation", "no_s5_subject_dist", SoftConstraintWeights(w_subject_distribution=0)),
        ("ablation", "no_s6_undesirable", SoftConstraintWeights(w_undesirable_slots=0)),
        ("ablation", "no_s7_lab_frag", SoftConstraintWeights(w_lab_fragmentation=0)),
        ("ablation", "no_s8_section_gaps", SoftConstraintWeights(w_section_gaps=0)),
        ("weight_profile", "faculty_first", SoftConstraintWeights(16, 12, 10, 6, 4, 2, 4, 3)),
        ("weight_profile", "student_first", SoftConstraintWeights(4, 3, 3, 2, 14, 4, 8, 12)),
        ("weight_profile", "minimal_gaps", SoftConstraintWeights(15, 6, 5, 3, 7, 2, 4, 15)),
    ]

    for group_name, config_name, weights in experiments:
        cp = _run_cpsat_once(dataset, seed=42, time_limit=TIME_LIMIT_SECONDS, weights=weights)
        active_pen = cp["active_eval"]["total_weighted_penalty"]
        obj_val = cp["objective_value"]
        obj_matches = (
            obj_val is not None
            and active_pen is not None
            and abs(float(obj_val) - float(active_pen)) < 1e-3
        )
        row = {
            "group": group_name,
            "config_name": config_name,
            "status": cp["status"],
            "solve_time_s": cp["solve_time_seconds"],
            "objective_value": obj_val,
            "active_eval_penalty": active_pen,
            "objective_matches_evaluator": obj_matches,
            "default_weighted_penalty": cp["default_eval"]["total_weighted_penalty"],
            "s1_faculty_gaps": cp["default_eval"]["s1_faculty_gaps"],
            "s2_consecutive_workload": cp["default_eval"]["s2_consecutive_workload"],
            "s3_daily_overload": cp["default_eval"]["s3_daily_overload"],
            "s4_workload_variance": cp["default_eval"]["s4_workload_variance"],
            "s5_subject_distribution_excess": cp["default_eval"]["s5_subject_distribution_excess"],
            "s6_undesirable_slots": cp["default_eval"]["s6_undesirable_slots"],
            "s7_lab_fragmentation": cp["default_eval"]["s7_lab_fragmentation"],
            "s8_section_gaps": cp["default_eval"]["s8_section_gaps"],
        }
        rows.append(row)
        print(
            f"  [{group_name}:{config_name}] status={cp['status']} obj={obj_val} "
            f"active_eval={active_pen} match={obj_matches} default_pen={cp['default_eval']['total_weighted_penalty']}",
            flush=True,
        )

    _write_csv(RESULTS_DIR / "ablation_and_weights.csv", rows)
    return rows


def run_suite_4_infeasibility_and_partial() -> List[Dict[str, Any]]:
    print("\n=== SUITE 4: Infeasibility Diagnostics & Partial Scheduling (medium_8s_25f, seed=42) ===", flush=True)
    rows: List[Dict[str, Any]] = []

    def _build_scenario(name: str) -> Dict[str, Any]:
        if name == "feasible_baseline":
            return generate_experimental_dataset("medium_8s_25f", seed=42)
        if name == "infeasible_zero_labs":
            return generate_experimental_dataset("medium_8s_25f", seed=42, override_sys_labs=0, override_hw_labs=0)
        if name == "infeasible_tight_weekly_cap":
            return generate_experimental_dataset("medium_8s_25f", seed=42, max_weekly_periods=4)
        if name == "infeasible_zero_eligibility":
            d = generate_experimental_dataset("medium_8s_25f", seed=42)
            d["faculty_eligibility"] = {}
            return d
        if name == "infeasible_heavy_external_blocks":
            return generate_experimental_dataset("medium_8s_25f", seed=42, external_block_ratio=0.90)
        if name == "infeasible_faculty_unavailability":
            d = generate_experimental_dataset("medium_8s_25f", seed=42)
            unavail = {
                (day, p)
                for day in [0, 1, 2, 3]
                for p in range(d["time_config"].periods_per_day)
            }
            d["faculty_availability"] = {
                f.id: FacultyAvailability(faculty_id=f.id, unavailable_slots=set(unavail))
                for f in d["faculty"]
            }
            return d
        raise ValueError(name)

    scenarios = [
        "feasible_baseline",
        "infeasible_zero_labs",
        "infeasible_tight_weekly_cap",
        "infeasible_zero_eligibility",
        "infeasible_heavy_external_blocks",
        "infeasible_faculty_unavailability",
    ]

    for sc in scenarios:
        dataset = _build_scenario(sc)
        strict_res = _run_cpsat_once(
            dataset, seed=42, time_limit=20.0, allow_partial=False, diagnose_infeasibility=True
        )
        partial_res = _run_cpsat_once(
            dataset, seed=42, time_limit=20.0, allow_partial=True, diagnose_infeasibility=True
        )

        diag = strict_res["result"].diagnosis_report
        diag_cats = sorted({item.category.value for item in diag.items}) if diag else []
        row = {
            "scenario": sc,
            "sessions_total": strict_res["sessions_count"],
            "strict_status": strict_res["status"],
            "strict_time_s": strict_res["solve_time_seconds"],
            "diag_proven_infeasible": diag.is_proven_infeasible if diag else None,
            "diag_items_count": len(diag.items) if diag else 0,
            "diag_categories": ";".join(diag_cats),
            "diag_summary": diag.summary if diag else "",
            "partial_status": partial_res["status"],
            "partial_is_partial": partial_res["result"].is_partial,
            "partial_time_s": partial_res["solve_time_seconds"],
            "partial_scheduled_count": partial_res["scheduled_count"],
            "partial_unscheduled_count": partial_res["unscheduled_count"],
            "partial_completeness_pct": partial_res["completeness_pct"],
            "partial_hard_violations": partial_res["hard_violations"],
        }
        rows.append(row)
        print(
            f"  [{sc}] strict={strict_res['status']} diag_items={row['diag_items_count']} ({row['diag_categories']}) | "
            f"partial={partial_res['scheduled_count']}/{strict_res['sessions_count']} ({partial_res['completeness_pct']}%) "
            f"viol={partial_res['hard_violations']}",
            flush=True,
        )

    _write_csv(RESULTS_DIR / "infeasibility_partial.csv", rows)
    with open(RESULTS_DIR / "infeasibility_partial.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)
    return rows


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    if not rows:
        return
    fieldnames = list(rows[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    _ensure_dirs()
    env_meta = _get_environment_metadata()
    with open(RESULTS_DIR / "environment.json", "w", encoding="utf-8") as f:
        json.dump(env_meta, f, indent=2)
    print("Environment:", json.dumps(env_meta), flush=True)

    if "--only-suite4" not in sys.argv:
        run_suite_1_scalability()
        run_suite_2_stress_sweeps()
        run_suite_3_ablation_and_weights()
    run_suite_4_infeasibility_and_partial()
    print("\nAll Phase E experiments completed.", flush=True)


if __name__ == "__main__":
    main()
