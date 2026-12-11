"""
Generates decision variables and enforces Hard Constraints (H1 to H13,
plus Optimizer-Driven Faculty Selection and Hard Faculty Workload Limits)
using Google OR-Tools CP-SAT.
"""
from typing import Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model
from optimizer.models import (
    Faculty,
    Laboratory,
    SchedulableSession,
    SubjectType,
    TimeGridConfig,
)
from optimizer.preprocessor import DataPreprocessor


class HardConstraintBuilder:
    def __init__(
        self,
        model: cp_model.CpModel,
        sessions: List[SchedulableSession],
        laboratories: List[Laboratory],
        time_config: TimeGridConfig,
        preprocessor: DataPreprocessor,
        faculty: Optional[List[Faculty]] = None,
        allocate_lab_rooms: bool = True,
    ):
        self.model = model
        self.sessions = sessions
        self.laboratories = laboratories
        self.time_config = time_config
        self.preprocessor = preprocessor
        self.faculty_map: Dict[str, Faculty] = {f.id: f for f in (faculty or [])}
        self.allocate_lab_rooms = allocate_lab_rooms

        # Decision Variables
        # x[session_id, day, start_period] -> bool
        self.x: Dict[Tuple[str, int, int], cp_model.IntVar] = {}
        # w[session_id, faculty_id] -> bool (optimizer-driven faculty selection)
        self.w: Dict[Tuple[str, str], cp_model.IntVar] = {}
        # u[session_id, day, start_period, faculty_id] -> bool (coupled time-faculty occupancy)
        self.u: Dict[Tuple[str, int, int, str], cp_model.IntVar] = {}
        # y[session_id, lab_id] -> bool (for practicals)
        self.y: Dict[Tuple[str, str], cp_model.IntVar] = {}
        # z[session_id, day, start_period, lab_id] -> bool (coupled time-lab occupancy)
        self.z: Dict[Tuple[str, int, int, str], cp_model.IntVar] = {}
        # scheduled[session_id] -> bool (used in partial scheduling mode)
        self.scheduled: Dict[str, cp_model.IntVar] = {}

        # Track all faculty IDs participating in this model
        self.all_faculty_ids: Set[str] = set(self.faculty_map.keys())

    def create_variables(self):
        """
        Creates Boolean decision variables within valid feasibility domains:
        - Filters out break periods (H12)
        - Filters out day overruns (H11)
        - Creates eligible faculty selection vars w[s, f] (H3)
        - Couples time & faculty u[s, d, p, f] with H4 availability pruning
        - Couples time & lab z[s, d, p, l] with H7, H8, and external lab blocks
        """
        for s in self.sessions:
            valid_starts = self.preprocessor.get_valid_start_periods(s.duration)
            if not s.requires_faculty:
                eligible_facs = []
            elif s.co_faculty_ids:
                eligible_facs = list(
                    dict.fromkeys(([s.faculty_id] if s.faculty_id else []) + list(s.co_faculty_ids))
                )
            else:
                eligible_facs = self.preprocessor.get_eligible_faculty_ids(s.subject_id, s.faculty_id)
            for fac_id in eligible_facs:
                self.all_faculty_ids.add(fac_id)

            # 1. Time placement variables x[s, d, p]
            for d in self.time_config.days:
                for p in valid_starts:
                    var_name = f"x_{s.id}_d{d}_p{p}"
                    self.x[s.id, d, p] = self.model.NewBoolVar(var_name)

            # 2. Faculty selection variables w[s, f] and coupled u[s, d, p, f]
            # Note: when s.faculty_id is pinned, eligible_facs == [s.faculty_id], so
            # sum(fac_vars) == 1 (or sched_var in partial mode) uniquely binds w[s, f].
            for fac_id in eligible_facs:
                w_var = self.model.NewBoolVar(f"w_{s.id}_{fac_id}")
                self.w[s.id, fac_id] = w_var

                unavail_obj = self.preprocessor.faculty_availability.get(fac_id)
                unavail_set = unavail_obj.unavailable_slots if unavail_obj else set()

                for d in self.time_config.days:
                    for p in valid_starts:
                        faculty_busy = any((d, slot) in unavail_set for slot in range(p, p + s.duration))
                        if faculty_busy:
                            # H4: If faculty is unavailable at (d, p), they cannot be assigned to s at (d, p)
                            self.model.AddBoolOr([self.x[s.id, d, p].Not(), w_var.Not()])
                        else:
                            # Exact alias when faculty participation is uniquely determined by scheduling x[s, d, p]
                            # (single eligible faculty or mandatory co-teaching team: w[s, f] == scheduled[s]).
                            if len(eligible_facs) == 1 or bool(s.co_faculty_ids):
                                self.u[s.id, d, p, fac_id] = self.x[s.id, d, p]
                            else:
                                u_var = self.model.NewBoolVar(f"u_{s.id}_d{d}_p{p}_{fac_id}")
                                self.u[s.id, d, p, fac_id] = u_var
                                # Reify: u == (x AND w)
                                self.model.Add(u_var == 1).OnlyEnforceIf([self.x[s.id, d, p], w_var])
                                self.model.Add(self.x[s.id, d, p] == 1).OnlyEnforceIf(u_var)
                                self.model.Add(w_var == 1).OnlyEnforceIf(u_var)
                                self.model.Add(u_var == 0).OnlyEnforceIf(self.x[s.id, d, p].Not())
                                self.model.Add(u_var == 0).OnlyEnforceIf(w_var.Not())

            # 3. Lab assignment variables for practical sessions
            if self.allocate_lab_rooms and s.subject_type == SubjectType.PRACTICAL:
                compatible_labs = [
                    lab for lab in self.laboratories
                    if lab.lab_type == s.required_lab_type
                    and (lab.capacity is None or s.student_count is None or lab.capacity >= s.student_count)
                ]
                for lab in compatible_labs:
                    var_y = f"y_{s.id}_{lab.id}"
                    y_var = self.model.NewBoolVar(var_y)
                    self.y[s.id, lab.id] = y_var

                    ext_lab_unavail = self.preprocessor.external_lab_blocks.get(lab.id, set())

                    # Coupled occupancy variables
                    for d in self.time_config.days:
                        for p in valid_starts:
                            if (s.id, d, p) not in self.x:
                                continue
                            lab_blocked_externally = any(
                                (d, slot) in ext_lab_unavail for slot in range(p, p + s.duration)
                            )
                            if lab_blocked_externally:
                                self.model.AddBoolOr([self.x[s.id, d, p].Not(), y_var.Not()])
                            else:
                                var_z = f"z_{s.id}_d{d}_p{p}_{lab.id}"
                                z_var = self.model.NewBoolVar(var_z)
                                self.z[s.id, d, p, lab.id] = z_var

                                # Reify: z == (x AND y)
                                self.model.Add(z_var == 1).OnlyEnforceIf([self.x[s.id, d, p], y_var])
                                self.model.Add(self.x[s.id, d, p] == 1).OnlyEnforceIf(z_var)
                                self.model.Add(y_var == 1).OnlyEnforceIf(z_var)
                                self.model.Add(z_var == 0).OnlyEnforceIf(self.x[s.id, d, p].Not())
                                self.model.Add(z_var == 0).OnlyEnforceIf(y_var.Not())

    def add_h5_h13_complete_scheduling(self, allow_partial: bool = False):
        """
        H5 & H13:
        - When allow_partial=False (default): every required session MUST be scheduled
          exactly once with exactly one eligible faculty member.
        - When allow_partial=True: each session has scheduled[s] in {0, 1}; if 1, it gets
          exactly one slot and one eligible faculty; if 0, it receives neither.
        """
        for s in self.sessions:
            vars_for_session = [
                self.x[s.id, d, p]
                for d in self.time_config.days
                for p in range(self.time_config.periods_per_day)
                if (s.id, d, p) in self.x
            ]
            fac_vars = [
                self.w[s.id, fac_id]
                for fac_id in self.all_faculty_ids
                if (s.id, fac_id) in self.w
            ]

            if allow_partial:
                sched_var = self.model.NewBoolVar(f"sched_{s.id}")
                self.scheduled[s.id] = sched_var
                self.model.Add(sum(vars_for_session) == sched_var)
                if s.requires_faculty:
                    if s.co_faculty_ids:
                        for f_var in fac_vars:
                            self.model.Add(f_var == sched_var)
                    else:
                        self.model.Add(sum(fac_vars) == sched_var)
            else:
                self.model.Add(sum(vars_for_session) == 1)
                if s.requires_faculty:
                    if s.co_faculty_ids:
                        for f_var in fac_vars:
                            self.model.Add(f_var == 1)
                    else:
                        self.model.Add(sum(fac_vars) == 1)

    def add_h1_section_non_overlap(self):
        """
        H1: A section (or student batch within a section) cannot have two sessions at the same time.
        - Whole-section sessions (batch_id is None) block the entire section and all its batches.
        - Batch-specific sessions (batch_id = b) block only that batch and whole-section sessions,
          allowing distinct batches of the same section to run practicals in parallel.
        """
        sections = set(s.section_id for s in self.sessions)
        for sec_id in sections:
            sec_sessions = [s for s in self.sessions if s.section_id == sec_id]
            whole_sessions = [s for s in sec_sessions if s.batch_id is None]
            batch_ids = set(s.batch_id for s in sec_sessions if s.batch_id is not None)

            for d in self.time_config.days:
                for p in range(self.time_config.periods_per_day):
                    whole_covering = []
                    for s in whole_sessions:
                        for start_p in range(max(0, p - s.duration + 1), p + 1):
                            if (s.id, d, start_p) in self.x:
                                whole_covering.append(self.x[s.id, d, start_p])

                    if not batch_ids:
                        if whole_covering:
                            self.model.Add(sum(whole_covering) <= 1)
                    else:
                        for b_id in batch_ids:
                            batch_covering = []
                            for s in sec_sessions:
                                if s.batch_id == b_id:
                                    for start_p in range(max(0, p - s.duration + 1), p + 1):
                                        if (s.id, d, start_p) in self.x:
                                            batch_covering.append(self.x[s.id, d, start_p])
                            combined = whole_covering + batch_covering
                            if combined:
                                self.model.Add(sum(combined) <= 1)

    def _sessions_by_faculty(self) -> Dict[str, List[SchedulableSession]]:
        mapping: Dict[str, List[SchedulableSession]] = {fid: [] for fid in self.all_faculty_ids}
        for s in self.sessions:
            for fac_id in self.all_faculty_ids:
                if (s.id, fac_id) in self.w:
                    mapping[fac_id].append(s)
        return mapping

    def add_h2_faculty_non_overlap_global(self):
        """
        H2: A faculty member cannot teach two sessions simultaneously across all sections/departments.
        Uses coupled time-faculty occupancy variables u[s, d, start_p, f].
        """
        sessions_by_fac = self._sessions_by_faculty()
        for fac_id in self.all_faculty_ids:
            fac_sessions = sessions_by_fac.get(fac_id, [])
            if not fac_sessions:
                continue
            for d in self.time_config.days:
                for p in range(self.time_config.periods_per_day):
                    covering_vars = []
                    for s in fac_sessions:
                        for start_p in range(max(0, p - s.duration + 1), p + 1):
                            if (s.id, d, start_p, fac_id) in self.u:
                                covering_vars.append(self.u[s.id, d, start_p, fac_id])
                    if len(covering_vars) > 1:
                        self.model.Add(sum(covering_vars) <= 1)

    def add_hard_faculty_workload_constraints(self):
        """
        Step 1B: Hard Faculty Workload Limits:
        1. Max daily teaching periods (per faculty, if configured; breaks excluded).
        2. Minimum free teaching periods per working day (genuine available non-break slots).
        3. Max weekly teaching periods (per faculty, if configured).
        """
        non_break_periods = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]

        sessions_by_fac = self._sessions_by_faculty()
        for fac_id in self.all_faculty_ids:
            fac_sessions = sessions_by_fac.get(fac_id, [])
            if not fac_sessions:
                continue
            fac_obj = self.faculty_map.get(fac_id)
            max_daily = fac_obj.max_daily_periods if fac_obj else None
            max_weekly = fac_obj.max_weekly_periods if fac_obj else None
            min_free = fac_obj.min_daily_free_periods if fac_obj else 1

            unavail_obj = self.preprocessor.faculty_availability.get(fac_id)
            unavail_set = unavail_obj.unavailable_slots if unavail_obj else set()

            # Weekly workload cap
            if max_weekly is not None:
                weekly_terms = [s.duration * self.w[s.id, fac_id] for s in fac_sessions]
                if weekly_terms:
                    self.model.Add(sum(weekly_terms) <= max_weekly)

            # Daily workload cap + minimum genuine free teaching period
            for d in self.time_config.days:
                day_load_terms = []
                for s in fac_sessions:
                    for p in range(self.time_config.periods_per_day):
                        if (s.id, d, p, fac_id) in self.u:
                            day_load_terms.append(s.duration * self.u[s.id, d, p, fac_id])

                if not day_load_terms:
                    continue

                day_load_expr = sum(day_load_terms)

                if max_daily is not None:
                    self.model.Add(day_load_expr <= max_daily)

                if min_free > 0:
                    avail_non_break = sum(1 for p in non_break_periods if (d, p) not in unavail_set)
                    max_allowed_for_free = max(0, avail_non_break - min_free)
                    self.model.Add(day_load_expr <= max_allowed_for_free)

    def add_h6_h7_h8_shared_lab_allocation(self, allow_partial: bool = False):
        """
        H6: A shared laboratory cannot host two practical sessions simultaneously.
        H7 & H8: Compatible lab meeting capacity is assigned if and only if session is scheduled.
        """
        if not self.allocate_lab_rooms:
            return
        for s in self.sessions:
            if s.subject_type == SubjectType.PRACTICAL:
                lab_vars = [
                    self.y[s.id, lab.id]
                    for lab in self.laboratories
                    if (s.id, lab.id) in self.y
                ]
                if allow_partial and s.id in self.scheduled:
                    self.model.Add(sum(lab_vars) == self.scheduled[s.id])
                else:
                    self.model.Add(sum(lab_vars) == 1)

        for lab in self.laboratories:
            for d in self.time_config.days:
                for p in range(self.time_config.periods_per_day):
                    lab_covering_vars = []
                    for s in self.sessions:
                        if s.subject_type == SubjectType.PRACTICAL:
                            for start_p in range(max(0, p - s.duration + 1), p + 1):
                                if (s.id, d, start_p, lab.id) in self.z:
                                    lab_covering_vars.append(self.z[s.id, d, start_p, lab.id])
                    if lab_covering_vars:
                        self.model.Add(sum(lab_covering_vars) <= 1)

    def build_all_hard_constraints(self, allow_partial: bool = False):
        """Builds all decision variables and compiles constraints H1 to H13 + workload caps."""
        self.create_variables()
        self.add_h5_h13_complete_scheduling(allow_partial=allow_partial)
        self.add_h1_section_non_overlap()
        self.add_h2_faculty_non_overlap_global()
        self.add_hard_faculty_workload_constraints()
        self.add_h6_h7_h8_shared_lab_allocation(allow_partial=allow_partial)
