"""
Formulates Soft Constraints (S1 to S8) and the weighted objective function.
"""
from typing import Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model
from optimizer.models import (
    Laboratory,
    SchedulableSession,
    SoftConstraintWeights,
    SubjectType,
    TimeGridConfig,
)


class SoftConstraintBuilder:
    def __init__(
        self,
        model: cp_model.CpModel,
        sessions: List[SchedulableSession],
        time_config: TimeGridConfig,
        x_vars: Dict[Tuple[str, int, int], cp_model.IntVar],
        weights: SoftConstraintWeights = SoftConstraintWeights(),
        laboratories: List[Laboratory] = None,
        z_vars: Dict[Tuple[str, int, int, str], cp_model.IntVar] = None,
        undesirable_slots: Set[Tuple[int, int]] = None,
        w_vars: Optional[Dict[Tuple[str, str], cp_model.IntVar]] = None,
        u_vars: Optional[Dict[Tuple[str, int, int, str], cp_model.IntVar]] = None,
        faculty_ids: Optional[Set[str]] = None,
    ):
        self.model = model
        self.sessions = sessions
        self.time_config = time_config
        self.x = x_vars
        self.weights = weights
        self.laboratories = laboratories or []
        self.z = z_vars or {}
        self.w = w_vars
        self.u = u_vars
        self.faculty_ids = (
            faculty_ids
            if faculty_ids is not None
            else {s.faculty_id for s in sessions if s.faculty_id is not None}
        )
        self.undesirable_slots = undesirable_slots if undesirable_slots is not None else {(4, 5), (4, 6)}
        self.penalty_terms: List[cp_model.LinearExpr] = []
        self._sessions_by_id: Dict[str, SchedulableSession] = {s.id: s for s in sessions}
        self._u_sessions_by_fac: Dict[str, List[SchedulableSession]] = {}
        if self.u is not None:
            seen: Dict[str, Set[str]] = {}
            for s_id, _d, _p, f_id in self.u.keys():
                if f_id not in seen:
                    seen[f_id] = set()
                    self._u_sessions_by_fac[f_id] = []
                if s_id not in seen[f_id] and s_id in self._sessions_by_id:
                    seen[f_id].add(s_id)
                    self._u_sessions_by_fac[f_id].append(self._sessions_by_id[s_id])

    def get_period_active_var(self, s: SchedulableSession, d: int, p: int) -> List[cp_model.IntVar]:
        """Returns the indicator terms for session s being active at day d, period p."""
        active = []
        for start_p in range(max(0, p - s.duration + 1), p + 1):
            if (s.id, d, start_p) in self.x:
                active.append(self.x[s.id, d, start_p])
        return active

    def get_faculty_period_active_vars(self, fac_id: str, d: int, p: int) -> List[cp_model.IntVar]:
        """Returns indicator terms for faculty fac_id teaching at day d, period p."""
        terms = []
        if self.u is not None:
            for s in self._u_sessions_by_fac.get(fac_id, []):
                for start_p in range(max(0, p - s.duration + 1), p + 1):
                    if (s.id, d, start_p, fac_id) in self.u:
                        terms.append(self.u[s.id, d, start_p, fac_id])
        else:
            for s in self.sessions:
                if s.faculty_id == fac_id:
                    terms.extend(self.get_period_active_var(s, d, p))
        return terms

    def get_faculty_day_load_terms(self, fac_id: str, d: int) -> List[cp_model.LinearExpr]:
        """Returns weighted duration terms for faculty fac_id on day d."""
        terms = []
        if self.u is not None:
            for s in self._u_sessions_by_fac.get(fac_id, []):
                for p in range(self.time_config.periods_per_day):
                    if (s.id, d, p, fac_id) in self.u:
                        terms.append(s.duration * self.u[s.id, d, p, fac_id])
        else:
            for s in self.sessions:
                if s.faculty_id == fac_id:
                    for p in range(self.time_config.periods_per_day):
                        if (s.id, d, p) in self.x:
                            terms.append(s.duration * self.x[s.id, d, p])
        return terms

    def add_s5_subject_distribution_penalties(self):
        """
        S5: Spread a subject's weekly periods across the week.
        Penalize if a section has the same theory subject multiple times on the same day.
        """
        if self.weights.w_subject_distribution <= 0:
            return

        # Group theory sessions by (section_id, subject_id)
        grouped: Dict[Tuple[str, str], List[SchedulableSession]] = {}
        for s in self.sessions:
            if s.subject_type == SubjectType.THEORY:
                key = (s.section_id, s.subject_id)
                grouped.setdefault(key, []).append(s)

        for (sec_id, sub_id), sess_list in grouped.items():
            if len(sess_list) <= 1:
                continue
            for d in self.time_config.days:
                # Sessions scheduled on day d
                day_vars = []
                for s in sess_list:
                    for p in range(self.time_config.periods_per_day):
                        if (s.id, d, p) in self.x:
                            day_vars.append(self.x[s.id, d, p])

                if len(day_vars) > 1:
                    # Excess beyond 1 session on this day
                    excess = self.model.NewIntVar(0, len(day_vars), f"s5_excess_{sec_id}_{sub_id}_d{d}")
                    # excess >= sum(day_vars) - 1
                    self.model.Add(excess >= sum(day_vars) - 1)
                    self.penalty_terms.append(self.weights.w_subject_distribution * excess)

    def add_s1_faculty_gap_penalties(self):
        """
        S1: Avoid unnecessary idle gap periods between a faculty member's classes on any day.
        Linear formulation:
        For faculty f, day d, period p:
        Define span: span >= p * busy(p) - q * busy(q)
        Alternatively, an idle slot p is a gap if there exists an active lecture BEFORE p
        and an active lecture AFTER p.
        """
        if self.weights.w_faculty_gaps <= 0:
            return

        for fac_id in self.faculty_ids:
            for d in self.time_config.days:
                # Get busy indicator for each period
                period_busy: Dict[int, cp_model.IntVar] = {}
                for p in range(self.time_config.periods_per_day):
                    busy_terms = self.get_faculty_period_active_vars(fac_id, d, p)
                    if busy_terms:
                        b_var = self.model.NewBoolVar(f"fac_{fac_id}_busy_d{d}_p{p}")
                        self.model.Add(sum(busy_terms) == b_var)
                        period_busy[p] = b_var

                # For each candidate gap slot p (excluding lunch break)
                for p in range(1, self.time_config.periods_per_day - 1):
                    if p in self.time_config.break_periods:
                        continue
                    # Has lecture before p?
                    terms_before = [period_busy[prev_p] for prev_p in range(p) if prev_p in period_busy]
                    # Has lecture after p?
                    terms_after = [period_busy[next_p] for next_p in range(p + 1, self.time_config.periods_per_day) if next_p in period_busy]

                    if terms_before and terms_after:
                        has_before = self.model.NewBoolVar(f"has_before_{fac_id}_d{d}_p{p}")
                        has_after = self.model.NewBoolVar(f"has_after_{fac_id}_d{d}_p{p}")

                        self.model.Add(sum(terms_before) >= 1).OnlyEnforceIf(has_before)
                        self.model.Add(sum(terms_before) == 0).OnlyEnforceIf(has_before.Not())

                        self.model.Add(sum(terms_after) >= 1).OnlyEnforceIf(has_after)
                        self.model.Add(sum(terms_after) == 0).OnlyEnforceIf(has_after.Not())

                        is_gap = self.model.NewBoolVar(f"is_gap_{fac_id}_d{d}_p{p}")

                        # If has_before == 1 and has_after == 1 and fac is idle at p, then is_gap MUST be 1
                        if p in period_busy:
                            # Enforce: has_before AND has_after AND period_busy[p].Not() => is_gap == 1
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after, period_busy[p].Not()])
                        else:
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after])

                        self.penalty_terms.append(self.weights.w_faculty_gaps * is_gap)

    def add_s6_undesirable_slot_penalties(self, undesirable_slots: Set[Tuple[int, int]] = None):
        """
        S6: Penalize scheduling classes in undesirable slots (e.g. Friday periods 5 and 6).
        """
        if self.weights.w_undesirable_slots <= 0:
            return
        slots = undesirable_slots if undesirable_slots is not None else self.undesirable_slots

        for s in self.sessions:
            for (d, p) in slots:
                for start_p in range(max(0, p - s.duration + 1), p + 1):
                    if (s.id, d, start_p) in self.x:
                        self.penalty_terms.append(self.weights.w_undesirable_slots * self.x[s.id, d, start_p])

    def add_s8_section_gap_penalties(self):
        """
        S8: Avoid idle gaps in a student section's daily timetable.
        """
        if self.weights.w_section_gaps <= 0:
            return

        sections = set(s.section_id for s in self.sessions)
        for sec_id in sections:
            sec_sessions = [s for s in self.sessions if s.section_id == sec_id]
            for d in self.time_config.days:
                period_busy: Dict[int, cp_model.IntVar] = {}
                for p in range(self.time_config.periods_per_day):
                    busy_terms = []
                    for s in sec_sessions:
                        busy_terms.extend(self.get_period_active_var(s, d, p))
                    if busy_terms:
                        b_var = self.model.NewBoolVar(f"sec_{sec_id}_busy_d{d}_p{p}")
                        self.model.Add(sum(busy_terms) >= 1).OnlyEnforceIf(b_var)
                        self.model.Add(sum(busy_terms) == 0).OnlyEnforceIf(b_var.Not())
                        period_busy[p] = b_var

                for p in range(1, self.time_config.periods_per_day - 1):
                    if p in self.time_config.break_periods:
                        continue
                    terms_before = [period_busy[prev_p] for prev_p in range(p) if prev_p in period_busy]
                    terms_after = [period_busy[next_p] for next_p in range(p + 1, self.time_config.periods_per_day) if next_p in period_busy]

                    if terms_before and terms_after:
                        has_before = self.model.NewBoolVar(f"sec_has_before_{sec_id}_d{d}_p{p}")
                        has_after = self.model.NewBoolVar(f"sec_has_after_{sec_id}_d{d}_p{p}")

                        self.model.Add(sum(terms_before) >= 1).OnlyEnforceIf(has_before)
                        self.model.Add(sum(terms_before) == 0).OnlyEnforceIf(has_before.Not())

                        self.model.Add(sum(terms_after) >= 1).OnlyEnforceIf(has_after)
                        self.model.Add(sum(terms_after) == 0).OnlyEnforceIf(has_after.Not())

                        is_gap = self.model.NewBoolVar(f"sec_is_gap_{sec_id}_d{d}_p{p}")

                        if p in period_busy:
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after, period_busy[p].Not()])
                        else:
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after])

                        self.penalty_terms.append(self.weights.w_section_gaps * is_gap)

    def add_s2_consecutive_workload_penalties(self):
        """
        S2: Penalize faculty teaching > 3 consecutive periods.
        """
        if self.weights.w_consecutive_workload <= 0:
            return

        for fac_id in self.faculty_ids:
            for d in self.time_config.days:
                period_busy = {}
                for p in range(self.time_config.periods_per_day):
                    busy_terms = self.get_faculty_period_active_vars(fac_id, d, p)
                    if busy_terms:
                        b_var = self.model.NewBoolVar(f"s2_fac_{fac_id}_d{d}_p{p}")
                        self.model.Add(sum(busy_terms) == b_var)
                        period_busy[p] = b_var
                    else:
                        period_busy[p] = 0

                # Check windows of 4 consecutive periods: p, p+1, p+2, p+3
                for p in range(self.time_config.periods_per_day - 3):
                    window = [period_busy[p + i] for i in range(4)]
                    window_sum = sum(window)
                    # If all 4 are busy, window_sum == 4
                    overload = self.model.NewBoolVar(f"s2_overload_{fac_id}_d{d}_p{p}")
                    self.model.Add(window_sum >= 4).OnlyEnforceIf(overload)
                    self.model.Add(window_sum <= 3).OnlyEnforceIf(overload.Not())
                    self.penalty_terms.append(self.weights.w_consecutive_workload * overload)

    def add_s3_daily_workload_balance_penalties(self):
        """
        S3: Avoid overloading a faculty member with > 4 periods in a single day.
        """
        if self.weights.w_daily_workload_balance <= 0:
            return

        for fac_id in self.faculty_ids:
            for d in self.time_config.days:
                day_terms = self.get_faculty_day_load_terms(fac_id, d)

                if day_terms:
                    day_load = sum(day_terms)
                    over_four = self.model.NewIntVar(0, self.time_config.periods_per_day, f"s3_over_{fac_id}_d{d}")
                    self.model.Add(over_four >= day_load - 4)
                    self.penalty_terms.append(self.weights.w_daily_workload_balance * over_four)

    def add_s4_weekly_workload_balance_penalties(self):
        """
        S4: Balance faculty weekly workload evenly across working days without
        penalizing days with zero sessions or introducing fractional truncation.
        Supports both fixed faculty and optimizer-selected faculty (w[s, f]).
        Uses exact linear ceiling: num_days * target_max in [L_f, L_f + num_days - 1].
        """
        if self.weights.w_weekly_workload_balance <= 0:
            return

        num_days = len(self.time_config.days)
        if num_days == 0:
            return

        max_possible_weekly = sum(s.duration for s in self.sessions)
        max_target = (max_possible_weekly + num_days - 1) // num_days

        for fac_id in self.faculty_ids:
            if self.w is not None:
                weekly_terms = [
                    s.duration * self.w[s.id, fac_id]
                    for s in self.sessions
                    if (s.id, fac_id) in self.w
                ]
                if not weekly_terms:
                    continue
                total_load_expr = sum(weekly_terms)
                target_max = self.model.NewIntVar(0, max_target, f"s4_target_{fac_id}")
                self.model.Add(num_days * target_max >= total_load_expr)
                self.model.Add(num_days * target_max <= total_load_expr + num_days - 1)
            else:
                total_load = sum(s.duration for s in self.sessions if s.faculty_id == fac_id)
                if total_load == 0:
                    continue
                target_max = (total_load + num_days - 1) // num_days

            for d in self.time_config.days:
                day_terms = self.get_faculty_day_load_terms(fac_id, d)
                if day_terms:
                    day_load = sum(day_terms)
                    excess = self.model.NewIntVar(0, self.time_config.periods_per_day, f"s4_excess_{fac_id}_d{d}")
                    self.model.Add(excess >= day_load - target_max)
                    self.penalty_terms.append(self.weights.w_weekly_workload_balance * excess)

    def add_s7_lab_fragmentation_penalties(self):
        """
        S7: Avoid fragmented laboratory usage by penalizing idle gap periods
        between the first and last scheduled lab session in a shared lab on any day
        (excluding official break periods).
        """
        if self.weights.w_lab_fragmentation <= 0 or not self.laboratories or not self.z:
            return

        practical_sessions = [s for s in self.sessions if s.subject_type == SubjectType.PRACTICAL]
        if not practical_sessions:
            return

        for lab in self.laboratories:
            for d in self.time_config.days:
                period_busy: Dict[int, cp_model.IntVar] = {}
                for p in range(self.time_config.periods_per_day):
                    busy_terms = []
                    for s in practical_sessions:
                        for start_p in range(max(0, p - s.duration + 1), p + 1):
                            if (s.id, d, start_p, lab.id) in self.z:
                                busy_terms.append(self.z[s.id, d, start_p, lab.id])
                    if busy_terms:
                        b_var = self.model.NewBoolVar(f"s7_lab_{lab.id}_busy_d{d}_p{p}")
                        self.model.Add(sum(busy_terms) == b_var)
                        period_busy[p] = b_var

                for p in range(1, self.time_config.periods_per_day - 1):
                    if p in self.time_config.break_periods:
                        continue
                    terms_before = [period_busy[prev_p] for prev_p in range(p) if prev_p in period_busy]
                    terms_after = [period_busy[next_p] for next_p in range(p + 1, self.time_config.periods_per_day) if next_p in period_busy]

                    if terms_before and terms_after:
                        has_before = self.model.NewBoolVar(f"s7_has_before_{lab.id}_d{d}_p{p}")
                        has_after = self.model.NewBoolVar(f"s7_has_after_{lab.id}_d{d}_p{p}")

                        self.model.Add(sum(terms_before) >= 1).OnlyEnforceIf(has_before)
                        self.model.Add(sum(terms_before) == 0).OnlyEnforceIf(has_before.Not())

                        self.model.Add(sum(terms_after) >= 1).OnlyEnforceIf(has_after)
                        self.model.Add(sum(terms_after) == 0).OnlyEnforceIf(has_after.Not())

                        is_gap = self.model.NewBoolVar(f"s7_is_gap_{lab.id}_d{d}_p{p}")
                        if p in period_busy:
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after, period_busy[p].Not()])
                        else:
                            self.model.Add(is_gap == 1).OnlyEnforceIf([has_before, has_after])

                        self.penalty_terms.append(self.weights.w_lab_fragmentation * is_gap)

    def build_objective(self):
        """Builds all soft constraint penalty terms (S1-S8) and sets model minimization objective."""
        self.add_s1_faculty_gap_penalties()
        self.add_s2_consecutive_workload_penalties()
        self.add_s3_daily_workload_balance_penalties()
        self.add_s4_weekly_workload_balance_penalties()
        self.add_s5_subject_distribution_penalties()
        self.add_s6_undesirable_slot_penalties()
        self.add_s7_lab_fragmentation_penalties()
        self.add_s8_section_gap_penalties()

        if self.penalty_terms:
            total_penalty = sum(self.penalty_terms)
            self.model.Minimize(total_penalty)

