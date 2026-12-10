"""
Evaluates soft constraint penalties on any schedule independently of the CP-SAT model.
Used to calculate scores for both CP-SAT solutions and Greedy Baseline schedules.
"""
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
from optimizer.models import (
    SchedulableSession,
    SoftConstraintWeights,
    SubjectType,
    TimeGridConfig,
)
from optimizer.validator import ScheduledSlot


@dataclass
class SoftMetricsBreakdown:
    s1_faculty_gaps: int
    s2_consecutive_workload: int
    s3_daily_overload: int
    s4_workload_variance: int
    s5_subject_distribution_excess: int
    s6_undesirable_slots: int
    s7_lab_fragmentation: int
    s8_section_gaps: int
    total_weighted_penalty: int


class ScheduleEvaluator:
    def __init__(
        self,
        time_config: TimeGridConfig,
        sessions: List[SchedulableSession],
        weights: SoftConstraintWeights = SoftConstraintWeights(),
        undesirable_slots: Set[Tuple[int, int]] = None,
    ):
        self.time_config = time_config
        self.sessions = {s.id: s for s in sessions}
        self.weights = weights
        # Default undesirable slots: e.g. Friday afternoon periods 5, 6 (Day 4)
        self.undesirable_slots = undesirable_slots if undesirable_slots is not None else {(4, 5), (4, 6)}

    def evaluate(self, schedule: List[ScheduledSlot]) -> SoftMetricsBreakdown:
        if not schedule:
            return SoftMetricsBreakdown(0, 0, 0, 0, 0, 0, 0, 0, 0)

        # Build grids
        # faculty_grid[fac_id, day] -> set of occupied period indices
        faculty_grid: Dict[Tuple[str, int], Set[int]] = {}
        # section_grid[sec_id, day] -> set of occupied period indices
        section_grid: Dict[Tuple[str, int], Set[int]] = {}
        # lab_grid[lab_id, day] -> set of occupied period indices
        lab_grid: Dict[Tuple[str, int], Set[int]] = {}
        # sub_day_count[sec_id, sub_id, day] -> count of sessions
        sub_day_count: Dict[Tuple[str, str, int], int] = {}

        undesirable_count = 0

        for slot in schedule:
            fac_ids = slot.faculty_ids if slot.faculty_ids else ((slot.faculty_id,) if slot.faculty_id else ())
            for p in slot.periods:
                for fac_id in fac_ids:
                    faculty_grid.setdefault((fac_id, slot.day), set()).add(p)
                section_grid.setdefault((slot.section_id, slot.day), set()).add(p)
                if slot.lab_id:
                    lab_grid.setdefault((slot.lab_id, slot.day), set()).add(p)
                if (slot.day, p) in self.undesirable_slots:
                    undesirable_count += 1

            if slot.subject_type == SubjectType.THEORY:
                key = (slot.section_id, slot.subject_id, slot.day)
                sub_day_count[key] = sub_day_count.get(key, 0) + 1

        # S1: Faculty gaps (idle periods between min and max busy slot, excluding break)
        s1_gaps = 0
        for (fac_id, d), busy_periods in faculty_grid.items():
            if len(busy_periods) >= 2:
                min_p = min(busy_periods)
                max_p = max(busy_periods)
                for p in range(min_p, max_p + 1):
                    if p not in busy_periods and p not in self.time_config.break_periods:
                        s1_gaps += 1

        # S2: Excessive consecutive workload (> 3 consecutive periods)
        s2_consecutive = 0
        for (fac_id, d), busy_periods in faculty_grid.items():
            for p in range(self.time_config.periods_per_day - 3):
                window = set(range(p, p + 4))
                if window.issubset(busy_periods):
                    s2_consecutive += 1

        # S3: Daily faculty overload (> 4 periods in a day)
        s3_overload = 0
        for (fac_id, d), busy_periods in faculty_grid.items():
            if len(busy_periods) > 4:
                s3_overload += (len(busy_periods) - 4)

        # S4: Faculty weekly workload balance (excess over ceil(total_load / |D|) per day)
        # Avoids fractional truncation and does not penalize days with zero sessions.
        s4_variance = 0
        num_days = len(self.time_config.days)
        faculty_ids = set(slot.faculty_id for slot in schedule)
        if num_days > 0:
            for fac_id in faculty_ids:
                day_loads = [len(faculty_grid.get((fac_id, d), set())) for d in self.time_config.days]
                total_load = sum(day_loads)
                if total_load > 0:
                    target_max = (total_load + num_days - 1) // num_days
                    for load in day_loads:
                        if load > target_max:
                            s4_variance += (load - target_max)

        # S5: Subject distribution (excess over 1 theory session per day)
        s5_excess = 0
        for count in sub_day_count.values():
            if count > 1:
                s5_excess += (count - 1)

        # S6: Undesirable slots
        s6_undesirable = undesirable_count

        # S7: Lab fragmentation (unconnected single lab periods)
        s7_fragmentation = 0
        for (lab_id, d), busy_periods in lab_grid.items():
            if len(busy_periods) >= 2:
                min_p = min(busy_periods)
                max_p = max(busy_periods)
                for p in range(min_p, max_p + 1):
                    if p not in busy_periods and p not in self.time_config.break_periods:
                        s7_fragmentation += 1

        # S8: Section gaps (idle windows in student schedules)
        s8_section_gaps = 0
        for (sec_id, d), busy_periods in section_grid.items():
            if len(busy_periods) >= 2:
                min_p = min(busy_periods)
                max_p = max(busy_periods)
                for p in range(min_p, max_p + 1):
                    if p not in busy_periods and p not in self.time_config.break_periods:
                        s8_section_gaps += 1

        total = (
            self.weights.w_faculty_gaps * s1_gaps
            + self.weights.w_consecutive_workload * s2_consecutive
            + self.weights.w_daily_workload_balance * s3_overload
            + self.weights.w_weekly_workload_balance * s4_variance
            + self.weights.w_subject_distribution * s5_excess
            + self.weights.w_undesirable_slots * s6_undesirable
            + self.weights.w_lab_fragmentation * s7_fragmentation
            + self.weights.w_section_gaps * s8_section_gaps
        )

        return SoftMetricsBreakdown(
            s1_faculty_gaps=s1_gaps,
            s2_consecutive_workload=s2_consecutive,
            s3_daily_overload=s3_overload,
            s4_workload_variance=s4_variance,
            s5_subject_distribution_excess=s5_excess,
            s6_undesirable_slots=s6_undesirable,
            s7_lab_fragmentation=s7_fragmentation,
            s8_section_gaps=s8_section_gaps,
            total_weighted_penalty=total,
        )
