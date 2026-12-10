"""Generate publication-quality matplotlib plots from Phase E CSV results."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT_DIR / "experiments" / "results"
PLOTS_DIR = ROOT_DIR / "experiments" / "plots"


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "" or val == "None":
        return default
    return float(val)


def plot_scalability_runtime(summary_rows: List[Dict[str, str]]) -> None:
    scales = ["Small", "Medium", "Large", "Extra Large"]
    cp_rows = {r["label"]: r for r in summary_rows if r["solver"] == "CP-SAT"}
    gr_rows = {r["label"]: r for r in summary_rows if r["solver"] == "Greedy"}

    x = np.arange(len(scales))
    width = 0.36

    cp_means = [_to_float(cp_rows[s]["time_mean"]) for s in scales]
    cp_stds = [_to_float(cp_rows[s]["time_std"]) for s in scales]
    gr_means = [max(_to_float(gr_rows[s]["time_mean"]), 1e-4) for s in scales]
    gr_stds = [_to_float(gr_rows[s]["time_std"]) for s in scales]

    fig, ax = plt.subplots(figsize=(9, 5))
    b1 = ax.bar(x - width / 2, cp_means, width, yerr=cp_stds, capsize=4, label="CP-SAT (30s solver limit)", color="#2563eb")
    b2 = ax.bar(x + width / 2, gr_means, width, yerr=gr_stds, capsize=4, label="Greedy Baseline", color="#f59e0b")

    ax.set_yscale("log")
    ax.set_ylabel("Solve Time (seconds, log scale)")
    ax.set_title("Execution Time Scaling: CP-SAT vs. Greedy Baseline (3 seeds, mean ± std)")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{s}\n({cp_rows[s]['sessions']} sess)" for s in scales])
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.legend()

    for bar, s in zip(b1, scales):
        feas = int(cp_rows[s]["feasible_runs"])
        runs = int(cp_rows[s]["runs"])
        h = bar.get_height()
        tag = f"{h:.2f}s\n({feas}/{runs} feas)"
        ax.text(bar.get_x() + bar.get_width() / 2, h * 1.12, tag, ha="center", va="bottom", fontsize=8)

    for bar, s in zip(b2, scales):
        h = _to_float(gr_rows[s]["time_mean"])
        ax.text(bar.get_x() + bar.get_width() / 2, max(h, 1e-4) * 1.15, f"{h:.4f}s", ha="center", va="bottom", fontsize=8)

    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "scalability_runtime_comparison.png", dpi=180)
    plt.close()


def plot_scalability_quality(summary_rows: List[Dict[str, str]]) -> None:
    scales = ["Small", "Medium", "Large", "Extra Large"]
    cp_rows = {r["label"]: r for r in summary_rows if r["solver"] == "CP-SAT"}
    gr_rows = {r["label"]: r for r in summary_rows if r["solver"] == "Greedy"}

    x = np.arange(len(scales))
    width = 0.36

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))

    # Left: Soft Penalty (where feasible)
    cp_pen = [_to_float(cp_rows[s]["penalty_mean"], np.nan) for s in scales]
    cp_pstd = [_to_float(cp_rows[s]["penalty_std"], 0.0) for s in scales]
    gr_pen = [_to_float(gr_rows[s]["penalty_mean"], np.nan) for s in scales]
    gr_pstd = [_to_float(gr_rows[s]["penalty_std"], 0.0) for s in scales]

    cp_plot = [0.0 if np.isnan(v) else v for v in cp_pen]
    gr_plot = [0.0 if np.isnan(v) else v for v in gr_pen]

    b1 = ax1.bar(x - width / 2, cp_plot, width, yerr=cp_pstd, capsize=4, label="CP-SAT", color="#2563eb")
    b2 = ax1.bar(x + width / 2, gr_plot, width, yerr=gr_pstd, capsize=4, label="Greedy", color="#f59e0b")
    ax1.set_title("Total Weighted Soft Penalty (Lower = Better)")
    ax1.set_ylabel("Weighted Penalty")
    ax1.set_xticks(x)
    ax1.set_xticklabels(scales)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend()

    for idx, (bar, val) in enumerate(zip(b1, cp_pen)):
        label = "N/A\n(Timeout)" if np.isnan(val) else f"{val:.1f}"
        y_pos = 15 if np.isnan(val) else val + cp_pstd[idx] + 10
        ax1.text(bar.get_x() + bar.get_width() / 2, y_pos, label, ha="center", va="bottom", fontsize=8)
    for idx, (bar, val) in enumerate(zip(b2, gr_pen)):
        if not np.isnan(val):
            ax1.text(bar.get_x() + bar.get_width() / 2, val + gr_pstd[idx] + 10, f"{val:.1f}", ha="center", va="bottom", fontsize=8)

    # Right: Completeness %
    cp_comp = [_to_float(cp_rows[s]["completeness_mean"]) for s in scales]
    gr_comp = [_to_float(gr_rows[s]["completeness_mean"]) for s in scales]
    b3 = ax2.bar(x - width / 2, cp_comp, width, label="CP-SAT", color="#10b981")
    b4 = ax2.bar(x + width / 2, gr_comp, width, label="Greedy", color="#ef4444")
    ax2.set_title("Schedule Completeness % (30s CP-SAT Limit)")
    ax2.set_ylabel("Sessions Scheduled (%)")
    ax2.set_ylim(0, 115)
    ax2.set_xticks(x)
    ax2.set_xticklabels(scales)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend()

    for bar, val in zip(b3, cp_comp):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", va="bottom", fontsize=8)
    for bar, val in zip(b4, gr_comp):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 2, f"{val:.1f}%", ha="center", va="bottom", fontsize=8)

    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "scalability_quality_and_completeness.png", dpi=180)
    plt.close()


def plot_stress_sweeps(rows: List[Dict[str, str]]) -> None:
    sweeps = [
        ("shared_lab_count", "Labs per Type (Sys & HW)", "Shared Lab Count Sweep"),
        ("eligibility_restrictiveness", "Eligible Faculty / Subject", "Faculty Eligibility Sweep"),
        ("external_branch_contention", "External Lab Block Ratio", "Cross-Branch Contention Sweep"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))

    for ax, (stype, xlabel, title) in zip(axes, sweeps):
        sub = [r for r in rows if r["sweep_type"] == stype]
        xs = [r["param_value"] for r in sub]
        cp_pen = [_to_float(r["cpsat_penalty"], np.nan) for r in sub]
        gr_pen = [_to_float(r["greedy_penalty"], np.nan) for r in sub]
        cp_t = [_to_float(r["cpsat_time_s"]) for r in sub]

        ax.plot(xs, cp_pen, marker="o", linewidth=2, label="CP-SAT Penalty", color="#2563eb")
        ax.plot(xs, gr_pen, marker="s", linewidth=2, linestyle="--", label="Greedy Penalty", color="#f59e0b")
        ax.set_title(title)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Weighted Soft Penalty")
        ax.grid(True, linestyle="--", alpha=0.4)

        ax_r = ax.twinx()
        ax_r.plot(xs, cp_t, marker="^", linewidth=1.5, linestyle=":", label="CP-SAT Time (s)", color="#10b981")
        ax_r.set_ylabel("CP-SAT Time (s)", color="#10b981")
        ax_r.tick_params(axis="y", labelcolor="#10b981")

        lines1, labels1 = ax.get_legend_handles_labels()
        lines2, labels2 = ax_r.get_legend_handles_labels()
        ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=7.5)

    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "stress_sweeps.png", dpi=180)
    plt.close()


def plot_ablation_and_weights(rows: List[Dict[str, str]]) -> None:
    ablation = [r for r in rows if r["group"] == "ablation"]
    profiles = [r for r in rows if r["config_name"] == "baseline_all" or r["group"] == "weight_profile"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))

    # Left: Ablation default weighted penalty
    names = [r["config_name"].replace("no_", "w=0: ") for r in ablation]
    vals = [_to_float(r["default_weighted_penalty"]) for r in ablation]
    colors = ["#10b981" if r["config_name"] == "baseline_all" else "#6366f1" for r in ablation]
    y_pos = np.arange(len(names))
    bars = ax1.barh(y_pos, vals, color=colors)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(names, fontsize=8.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("Default-Weighted Total Penalty")
    ax1.set_title("Soft-Constraint Ablation (Medium 8s/25f)")
    ax1.grid(axis="x", linestyle="--", alpha=0.4)
    for bar, v in zip(bars, vals):
        ax1.text(v + 0.5, bar.get_y() + bar.get_height() / 2, f"{v:.0f}", va="center", fontsize=8)

    # Right: Weight sensitivity profile raw S1..S8 comparison
    prof_names = [r["config_name"] for r in profiles]
    metrics = [
        ("s1_faculty_gaps", "S1 Fac Gaps"),
        ("s2_consecutive_workload", "S2 Consec"),
        ("s5_subject_distribution_excess", "S5 Subj Dist"),
        ("s8_section_gaps", "S8 Sec Gaps"),
    ]
    x = np.arange(len(prof_names))
    w = 0.2
    for i, (col, lbl) in enumerate(metrics):
        m_vals = [_to_float(r[col]) for r in profiles]
        ax2.bar(x + (i - 1.5) * w, m_vals, w, label=lbl)
    ax2.set_xticks(x)
    ax2.set_xticklabels(prof_names, fontsize=8.5)
    ax2.set_ylabel("Raw Penalty Count")
    ax2.set_title("Weight Sensitivity Trade-Offs (Raw Metrics)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    ax2.legend(fontsize=8)

    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "ablation_and_weights.png", dpi=180)
    plt.close()


def plot_infeasibility_partial(rows: List[Dict[str, str]]) -> None:
    scenarios = [r["scenario"].replace("infeasible_", "inf: ").replace("feasible_", "feas: ") for r in rows]
    comp = [_to_float(r["partial_completeness_pct"]) for r in rows]
    viols = [int(_to_float(r["partial_hard_violations"])) for r in rows]

    fig, ax = plt.subplots(figsize=(10, 4.8))
    x = np.arange(len(scenarios))
    colors = ["#10b981" if r["strict_status"] in ("OPTIMAL", "FEASIBLE") else "#3b82f6" for r in rows]
    bars = ax.bar(x, comp, color=colors, width=0.55)

    ax.set_ylabel("Partial Mode Scheduled Sessions (%)")
    ax.set_ylim(0, 118)
    ax.set_title("Infeasibility & Best-Effort Partial Scheduling Recovery (0 Hard Violations)")
    ax.set_xticks(x)
    ax.set_xticklabels(scenarios, rotation=20, ha="right", fontsize=8.5)
    ax.grid(axis="y", linestyle="--", alpha=0.4)

    for bar, r, c, v in zip(bars, rows, comp, viols):
        lbl = f"{c:.1f}%\n(viol={v})\nstrict={r['strict_status']}"
        ax.text(bar.get_x() + bar.get_width() / 2, c + 2, lbl, ha="center", va="bottom", fontsize=7.5)

    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "infeasibility_partial_recovery.png", dpi=180)
    plt.close()


def main() -> None:
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    plot_scalability_runtime(_read_csv(RESULTS_DIR / "scalability_summary.csv"))
    plot_scalability_quality(_read_csv(RESULTS_DIR / "scalability_summary.csv"))
    plot_stress_sweeps(_read_csv(RESULTS_DIR / "stress_sweeps.csv"))
    plot_ablation_and_weights(_read_csv(RESULTS_DIR / "ablation_and_weights.csv"))
    plot_infeasibility_partial(_read_csv(RESULTS_DIR / "infeasibility_partial.csv"))
    print("Generated 5 plots in", PLOTS_DIR)


if __name__ == "__main__":
    main()
