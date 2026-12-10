"""
Evidence-Based Infeasibility Diagnosis and Unscheduled-Session Explanation Engine.
Uses:
1. Structural capacity & domain feasibility analysis on actual input data.
2. Google OR-Tools CP-SAT assumption literals (AddAssumptions +
   SufficientAssumptionsForInfeasibility) to extract minimal conflicting
   constraint groups without weakening hard constraints in the main solver.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model

from optimizer.models import (
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    SchedulableSession,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)
from optimizer.preprocessor import DataPreprocessor


class DiagnosticCategory(str, Enum):
    FACULTY_ELIGIBILITY = "FACULTY_ELIGIBILITY"
    FACULTY_AVAILABILITY = "FACULTY_AVAILABILITY"
    FACULTY_WORKLOAD = "FACULTY_WORKLOAD"
    FACULTY_CONFLICT = "FACULTY_CONFLICT"
    SECTION_CONFLICT = "SECTION_CONFLICT"
    LABORATORY_CONSTRAINT = "LABORATORY_CONSTRAINT"
    TIME_CONFIGURATION = "TIME_CONFIGURATION"


@dataclass
class DiagnosticItem:
    category: DiagnosticCategory
    severity: str  # "PROVEN" or "CONTRIBUTING_FACTOR"
    title: str
    explanation: str
    affected_entities: Dict[str, List[str]] = field(default_factory=dict)
    evidence: Dict[str, Any] = field(default_factory=dict)
    suggested_actions: List[str] = field(default_factory=list)


@dataclass
class UnscheduledSessionInfo:
    session_id: str
    assignment_id: str
    subject_id: str
    section_id: str
    batch_id: Optional[str]
    duration: int
    reason: str
    affected_entities: Dict[str, List[str]] = field(default_factory=dict)


@dataclass
class DiagnosisReport:
    summary: str
    is_proven_infeasible: bool
    items: List[DiagnosticItem] = field(default_factory=list)
    unscheduled_sessions: List[UnscheduledSessionInfo] = field(default_factory=list)


class InfeasibilityDiagnoser:
    """
    Diagnoses MODEL_INVALID, INFEASIBLE, and partial-scheduling outcomes
    using actual input data and CP-SAT assumption-literal cores.
    """

    def __init__(
        self,
        time_config: TimeGridConfig,
        sections: List[Section],
        laboratories: List[Laboratory],
        subjects: List[Subject],
        faculty: List[Faculty],
        faculty_eligibility: Dict[str, FacultyEligibility],
        faculty_availability: Dict[str, FacultyAvailability],
        preprocessor: DataPreprocessor,
        sessions: List[SchedulableSession],
    ):
        self.time_config = time_config
        self.sections = {s.id: s for s in sections}
        self.laboratories = {l.id: l for l in laboratories}
        self.subjects = {s.id: s for s in subjects}
        self.faculty = {f.id: f for f in faculty}
        self.faculty_eligibility = faculty_eligibility
        self.faculty_availability = faculty_availability
        self.preprocessor = preprocessor
        self.sessions = sessions

    def diagnose_pre_solve_errors(self, input_errors: List[str]) -> DiagnosisReport:
        """Converts preprocessor validation failures into structured DiagnosticItems."""
        items: List[DiagnosticItem] = []

        for err in input_errors:
            if "not eligible" in err or "no eligible faculty" in err:
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.FACULTY_ELIGIBILITY,
                        severity="PROVEN",
                        title="Missing or Invalid Faculty Eligibility",
                        explanation=err,
                        suggested_actions=[
                            "Assign at least one eligible faculty member to the subject in Academic Setup -> Faculty & Eligibility."
                        ],
                    )
                )
            elif "compatible laboratory" in err:
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.LABORATORY_CONSTRAINT,
                        severity="PROVEN",
                        title="No Compatible Laboratory Meets Capacity",
                        explanation=err,
                        suggested_actions=[
                            "Add a laboratory of the required type with sufficient workstation capacity, or split the section into smaller batches."
                        ],
                    )
                )
            elif "time configuration" in err or "valid starting periods" in err or "working" in err:
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.TIME_CONFIGURATION,
                        severity="PROVEN",
                        title="Invalid Academic Time Grid Configuration",
                        explanation=err,
                        suggested_actions=[
                            "Ensure working days > 0, non-break periods > 0, and break placement allows consecutive practical blocks."
                        ],
                    )
                )
            else:
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.SECTION_CONFLICT,
                        severity="PROVEN",
                        title="Input Validation Error",
                        explanation=err,
                        suggested_actions=["Review academic entity definitions and course assignments."],
                    )
                )

        return DiagnosisReport(
            summary=f"Model validation failed with {len(items)} structural input error(s).",
            is_proven_infeasible=False,
            items=items,
        )

    def _run_structural_capacity_checks(self) -> List[DiagnosticItem]:
        """Checks deterministic capacity and availability bottlenecks against actual data."""
        items: List[DiagnosticItem] = []
        num_days = len(self.time_config.days)
        non_break_periods = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]
        total_weekly_slots = num_days * len(non_break_periods)

        # 1. Check Time Configuration & Consecutive Practical Slot Availability (G, F)
        for s in self.sessions:
            valid_starts = self.preprocessor.get_valid_start_periods(s.duration)
            if not valid_starts:
                sub = self.subjects.get(s.subject_id)
                sub_name = sub.name if sub else s.subject_id
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.TIME_CONFIGURATION,
                        severity="PROVEN",
                        title=f"No Continuous {s.duration}-Period Window Available",
                        explanation=(
                            f"Subject '{sub_name}' requires {s.duration} consecutive periods, "
                            f"but breaks ({sorted(self.time_config.break_periods)}) and day length "
                            f"({self.time_config.periods_per_day} periods) leave 0 valid continuous blocks."
                        ),
                        affected_entities={"subject_ids": [s.subject_id], "session_ids": [s.id]},
                        evidence={"required_duration": s.duration, "break_periods": sorted(self.time_config.break_periods)},
                        suggested_actions=["Adjust break period positions or increase periods per day."],
                    )
                )
                break

        # 2. Check Section Weekly Slot Capacity (E)
        sec_loads: Dict[str, int] = {}
        for s in self.sessions:
            if s.batch_id is None:
                sec_loads[s.section_id] = sec_loads.get(s.section_id, 0) + s.duration
        # Add max batch load per section
        batch_loads: Dict[Tuple[str, str], int] = {}
        for s in self.sessions:
            if s.batch_id is not None:
                key = (s.section_id, s.batch_id)
                batch_loads[key] = batch_loads.get(key, 0) + s.duration
        for sec_id in set(s.section_id for s in self.sessions):
            whole_load = sec_loads.get(sec_id, 0)
            max_b_load = max((v for (sid, _), v in batch_loads.items() if sid == sec_id), default=0)
            if whole_load + max_b_load > total_weekly_slots:
                sec_name = self.sections[sec_id].name if sec_id in self.sections else sec_id
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.SECTION_CONFLICT,
                        severity="PROVEN",
                        title=f"Section '{sec_name}' Exceeds Available Weekly Periods",
                        explanation=(
                            f"Section '{sec_name}' requires {whole_load + max_b_load} weekly periods, "
                            f"but only {total_weekly_slots} non-break periods exist across {num_days} working days."
                        ),
                        affected_entities={"section_ids": [sec_id]},
                        evidence={"required_periods": whole_load + max_b_load, "available_periods": total_weekly_slots},
                        suggested_actions=["Reduce weekly period requirements or add working days/periods."],
                    )
                )

        # 3. Check Shared Lab Capacity (F)
        lab_type_required: Dict[str, int] = {}
        for s in self.sessions:
            if s.subject_type == SubjectType.PRACTICAL and s.required_lab_type:
                lab_type_required[s.required_lab_type] = lab_type_required.get(s.required_lab_type, 0) + s.duration

        for lab_type, req_hours in lab_type_required.items():
            matching_labs = [l for l in self.laboratories.values() if l.lab_type == lab_type]
            total_avail_lab_hours = 0
            for lab in matching_labs:
                ext_blocked = len(self.preprocessor.external_lab_blocks.get(lab.id, set()))
                total_avail_lab_hours += max(0, total_weekly_slots - ext_blocked)
            if req_hours > total_avail_lab_hours:
                items.append(
                    DiagnosticItem(
                        category=DiagnosticCategory.LABORATORY_CONSTRAINT,
                        severity="PROVEN",
                        title=f"Insufficient Shared '{lab_type}' Laboratory Capacity",
                        explanation=(
                            f"Practical assignments require {req_hours} periods of '{lab_type}', "
                            f"but only {total_avail_lab_hours} unblocked periods are available across {len(matching_labs)} lab(s)."
                        ),
                        affected_entities={"laboratory_ids": [l.id for l in matching_labs]},
                        evidence={"required_periods": req_hours, "available_periods": total_avail_lab_hours},
                        suggested_actions=[
                            f"Add another '{lab_type}' laboratory or reduce practical hours / external lab commitments."
                        ],
                    )
                )

        # 4. Check Pinned Faculty & Subject-Level Eligible Faculty Capacity (A, B, C, D)
        pinned_loads: Dict[str, int] = {}
        for s in self.sessions:
            if s.faculty_id is not None:
                pinned_loads[s.faculty_id] = pinned_loads.get(s.faculty_id, 0) + s.duration

        for fac_id, req_load in pinned_loads.items():
            fac_obj = self.faculty.get(fac_id)
            unavail = self.faculty_availability.get(fac_id)
            unavail_set = unavail.unavailable_slots if unavail else set()
            min_free = fac_obj.min_daily_free_periods if fac_obj else 1
            max_daily = fac_obj.max_daily_periods if fac_obj else None
            max_weekly = fac_obj.max_weekly_periods if fac_obj else None

            # Effective weekly teachable capacity considering breaks, availability, daily cap, and min free period
            effective_cap = 0
            for d in self.time_config.days:
                avail_nb = sum(1 for p in non_break_periods if (d, p) not in unavail_set)
                day_cap = max(0, avail_nb - min_free) if min_free > 0 else avail_nb
                if max_daily is not None:
                    day_cap = min(day_cap, max_daily)
                effective_cap += day_cap
            if max_weekly is not None:
                effective_cap = min(effective_cap, max_weekly)

            if req_load > effective_cap:
                fac_name = fac_obj.name if fac_obj else fac_id
                cat = DiagnosticCategory.FACULTY_WORKLOAD
                if unavail_set and (max_weekly is None or req_load <= max_weekly):
                    cat = DiagnosticCategory.FACULTY_AVAILABILITY
                items.append(
                    DiagnosticItem(
                        category=cat,
                        severity="PROVEN",
                        title=f"Faculty '{fac_name}' Capacity Exceeded",
                        explanation=(
                            f"Faculty '{fac_name}' has {req_load} assigned periods, exceeding their effective "
                            f"teachable capacity of {effective_cap} periods (after availability, daily/weekly caps, and {min_free} free period/day)."
                        ),
                        affected_entities={"faculty_ids": [fac_id]},
                        evidence={
                            "required_periods": req_load,
                            "effective_capacity": effective_cap,
                            "max_daily_periods": max_daily,
                            "max_weekly_periods": max_weekly,
                            "min_daily_free_periods": min_free,
                            "unavailable_slots_count": len(unavail_set),
                        },
                        suggested_actions=[
                            f"Unpin '{fac_name}' so CP-SAT can select another eligible faculty, relax availability restrictions, or adjust workload caps."
                        ],
                    )
                )

        return items

    def _run_cpsat_assumption_core(self) -> List[DiagnosticItem]:
        """
        Builds an assumption-guarded CP-SAT model to extract a minimal conflicting
        subset of constraints via SufficientAssumptionsForInfeasibility().
        """
        diag_model = cp_model.CpModel()
        from optimizer.hard_constraints import HardConstraintBuilder

        hb = HardConstraintBuilder(
            model=diag_model,
            sessions=self.sessions,
            laboratories=self.laboratories.values() if isinstance(self.laboratories, dict) else list(self.laboratories),
            time_config=self.time_config,
            preprocessor=self.preprocessor,
            faculty=list(self.faculty.values()),
        )
        # Create base x, w, y variables without permanently locking H4/H13/workload
        # Instead, guard key groups with assumption literals:
        assumptions: List[cp_model.IntVar] = []
        assumption_meta: Dict[int, Tuple[DiagnosticCategory, str, Dict[str, List[str]]]] = {}

        # Build x, w, u, y, z with full availability/lab pruning via a clean helper:
        # Guard 1: Session completeness (H5/H13) per session
        # Guard 2: Faculty availability + cross-branch blocks (H4) per faculty
        # Guard 3: Faculty workload + min free periods per faculty
        # Guard 4: Shared lab non-overlap + external lab blocks per lab
        # Guard 5: Section non-overlap (H1) per section

        # Create x[s, d, p] for all valid non-break starts
        for s in self.sessions:
            valid_starts = self.preprocessor.get_valid_start_periods(s.duration)
            if not s.requires_faculty:
                eligible_facs = []
            elif s.co_faculty_ids:
                eligible_facs = list(dict.fromkeys(([s.faculty_id] if s.faculty_id else []) + list(s.co_faculty_ids)))
            else:
                eligible_facs = self.preprocessor.get_eligible_faculty_ids(s.subject_id, s.faculty_id)
            for fac_id in eligible_facs:
                hb.all_faculty_ids.add(fac_id)

            for d in self.time_config.days:
                for p in valid_starts:
                    hb.x[s.id, d, p] = diag_model.NewBoolVar(f"dx_{s.id}_d{d}_p{p}")

            # Session completeness assumption
            a_sess = diag_model.NewBoolVar(f"assume_sess_{s.id}")
            assumptions.append(a_sess)
            sec_name = self.sections[s.section_id].name if s.section_id in self.sections else s.section_id
            sub_name = self.subjects[s.subject_id].name if s.subject_id in self.subjects else s.subject_id
            assumption_meta[a_sess.Index()] = (
                DiagnosticCategory.SECTION_CONFLICT,
                f"Session {s.id} ({sub_name} for {sec_name}) cannot be scheduled with all constraints active.",
                {"session_ids": [s.id], "section_ids": [s.section_id], "subject_ids": [s.subject_id]},
            )
            sess_x = [hb.x[s.id, d, p] for d in self.time_config.days for p in valid_starts if (s.id, d, p) in hb.x]
            diag_model.Add(sum(sess_x) == 1).OnlyEnforceIf(a_sess)

            # Faculty w[s, f]
            for fac_id in eligible_facs:
                w_var = diag_model.NewBoolVar(f"dw_{s.id}_{fac_id}")
                hb.w[s.id, fac_id] = w_var
                if s.faculty_id is not None and s.faculty_id == fac_id:
                    diag_model.Add(w_var == 1)
                for d in self.time_config.days:
                    for p in valid_starts:
                        u_var = diag_model.NewBoolVar(f"du_{s.id}_d{d}_p{p}_{fac_id}")
                        hb.u[s.id, d, p, fac_id] = u_var
                        diag_model.Add(u_var == 1).OnlyEnforceIf([hb.x[s.id, d, p], w_var])
                        diag_model.Add(hb.x[s.id, d, p] == 1).OnlyEnforceIf(u_var)
                        diag_model.Add(w_var == 1).OnlyEnforceIf(u_var)
                        diag_model.Add(u_var == 0).OnlyEnforceIf(hb.x[s.id, d, p].Not())
                        diag_model.Add(u_var == 0).OnlyEnforceIf(w_var.Not())

            if s.requires_faculty:
                if s.co_faculty_ids:
                    for f in eligible_facs:
                        diag_model.Add(hb.w[s.id, f] == 1).OnlyEnforceIf(a_sess)
                else:
                    diag_model.Add(sum(hb.w[s.id, f] for f in eligible_facs) == 1).OnlyEnforceIf(a_sess)

            # Labs
            if s.subject_type == SubjectType.PRACTICAL:
                compatible_labs = [
                    lab for lab in self.laboratories.values()
                    if lab.lab_type == s.required_lab_type
                    and (lab.capacity is None or s.student_count is None or lab.capacity >= s.student_count)
                ]
                for lab in compatible_labs:
                    y_var = diag_model.NewBoolVar(f"dy_{s.id}_{lab.id}")
                    hb.y[s.id, lab.id] = y_var
                    for d in self.time_config.days:
                        for p in valid_starts:
                            z_var = diag_model.NewBoolVar(f"dz_{s.id}_d{d}_p{p}_{lab.id}")
                            hb.z[s.id, d, p, lab.id] = z_var
                            diag_model.Add(z_var == 1).OnlyEnforceIf([hb.x[s.id, d, p], y_var])
                            diag_model.Add(hb.x[s.id, d, p] == 1).OnlyEnforceIf(z_var)
                            diag_model.Add(y_var == 1).OnlyEnforceIf(z_var)
                            diag_model.Add(z_var == 0).OnlyEnforceIf(hb.x[s.id, d, p].Not())
                            diag_model.Add(z_var == 0).OnlyEnforceIf(y_var.Not())
                diag_model.Add(sum(hb.y[s.id, lab.id] for lab in compatible_labs) == 1).OnlyEnforceIf(a_sess)

        # Always enforce H1 (section non-overlap) and H2 (faculty non-overlap)
        hb.add_h1_section_non_overlap()
        hb.add_h2_faculty_non_overlap_global()

        # Guarded Faculty Availability (H4) + Workload Limits
        non_break_periods = [
            p for p in range(self.time_config.periods_per_day)
            if p not in self.time_config.break_periods
        ]
        for fac_id in hb.all_faculty_ids:
            fac_obj = self.faculty.get(fac_id)
            fac_name = fac_obj.name if fac_obj else fac_id
            unavail_obj = self.faculty_availability.get(fac_id)
            unavail_set = unavail_obj.unavailable_slots if unavail_obj else set()

            if unavail_set:
                a_avail = diag_model.NewBoolVar(f"assume_avail_{fac_id}")
                assumptions.append(a_avail)
                assumption_meta[a_avail.Index()] = (
                    DiagnosticCategory.FACULTY_AVAILABILITY,
                    f"Faculty '{fac_name}' availability / cross-branch blocked slots ({len(unavail_set)} periods) conflict with required sessions.",
                    {"faculty_ids": [fac_id]},
                )
                for s in self.sessions:
                    if (s.id, fac_id) not in hb.w:
                        continue
                    for d in self.time_config.days:
                        for p in self.preprocessor.get_valid_start_periods(s.duration):
                            if any((d, slot) in unavail_set for slot in range(p, p + s.duration)):
                                if (s.id, d, p, fac_id) in hb.u:
                                    diag_model.Add(hb.u[s.id, d, p, fac_id] == 0).OnlyEnforceIf(a_avail)

            # Guarded Workload Limits (daily, weekly, min_free)
            max_daily = fac_obj.max_daily_periods if fac_obj else None
            max_weekly = fac_obj.max_weekly_periods if fac_obj else None
            min_free = fac_obj.min_daily_free_periods if fac_obj else 1
            if max_daily is not None or max_weekly is not None or min_free > 0:
                a_wk = diag_model.NewBoolVar(f"assume_workload_{fac_id}")
                assumptions.append(a_wk)
                assumption_meta[a_wk.Index()] = (
                    DiagnosticCategory.FACULTY_WORKLOAD,
                    f"Faculty '{fac_name}' workload limits (max_daily={max_daily}, max_weekly={max_weekly}, min_free={min_free}) cannot be satisfied.",
                    {"faculty_ids": [fac_id]},
                )
                if max_weekly is not None:
                    w_terms = [s.duration * hb.w[s.id, fac_id] for s in self.sessions if (s.id, fac_id) in hb.w]
                    if w_terms:
                        diag_model.Add(sum(w_terms) <= max_weekly).OnlyEnforceIf(a_wk)
                for d in self.time_config.days:
                    d_terms = [
                        s.duration * hb.u[s.id, d, p, fac_id]
                        for s in self.sessions
                        for p in range(self.time_config.periods_per_day)
                        if (s.id, d, p, fac_id) in hb.u
                    ]
                    if d_terms:
                        if max_daily is not None:
                            diag_model.Add(sum(d_terms) <= max_daily).OnlyEnforceIf(a_wk)
                        if min_free > 0:
                            avail_nb = sum(1 for p in non_break_periods if (d, p) not in unavail_set)
                            diag_model.Add(sum(d_terms) <= max(0, avail_nb - min_free)).OnlyEnforceIf(a_wk)

        # Guarded Shared Lab Non-Overlap & External Lab Blocks
        for lab in self.laboratories.values():
            a_lab = diag_model.NewBoolVar(f"assume_lab_{lab.id}")
            assumptions.append(a_lab)
            ext_lab_unavail = self.preprocessor.external_lab_blocks.get(lab.id, set())
            assumption_meta[a_lab.Index()] = (
                DiagnosticCategory.LABORATORY_CONSTRAINT,
                f"Shared laboratory '{lab.name}' capacity/non-overlap (with {len(ext_lab_unavail)} external blocked slots) is over-subscribed.",
                {"laboratory_ids": [lab.id]},
            )
            for d in self.time_config.days:
                for p in range(self.time_config.periods_per_day):
                    lab_cov = [
                        hb.z[s.id, d, start_p, lab.id]
                        for s in self.sessions if s.subject_type == SubjectType.PRACTICAL
                        for start_p in range(max(0, p - s.duration + 1), p + 1)
                        if (s.id, d, start_p, lab.id) in hb.z
                    ]
                    if lab_cov:
                        if (d, p) in ext_lab_unavail:
                            diag_model.Add(sum(lab_cov) == 0).OnlyEnforceIf(a_lab)
                        else:
                            diag_model.Add(sum(lab_cov) <= 1).OnlyEnforceIf(a_lab)

        diag_model.AddAssumptions(assumptions)
        diag_solver = cp_model.CpSolver()
        diag_solver.parameters.max_time_in_seconds = 5.0
        diag_status = diag_solver.Solve(diag_model)

        core_items: List[DiagnosticItem] = []
        if diag_status == cp_model.INFEASIBLE:
            core_indices = diag_solver.SufficientAssumptionsForInfeasibility()
            for idx in core_indices:
                if idx in assumption_meta:
                    cat, msg, entities = assumption_meta[idx]
                    core_items.append(
                        DiagnosticItem(
                            category=cat,
                            severity="PROVEN",
                            title=f"CP-SAT Conflict Core: {cat.value.replace('_', ' ').title()}",
                            explanation=msg,
                            affected_entities=entities,
                            evidence={"cpsat_assumption_index": idx},
                            suggested_actions=[
                                "Relax or adjust the highlighted entity's constraints, availability, or resource capacity."
                            ],
                        )
                    )
        return core_items

    def diagnose_infeasibility(self) -> DiagnosisReport:
        """Runs both structural capacity checks and CP-SAT assumption-core extraction."""
        items: List[DiagnosticItem] = []
        items.extend(self._run_structural_capacity_checks())
        core_items = self._run_cpsat_assumption_core()

        # Merge without duplicating identical explanations
        seen_msgs = {it.explanation for it in items}
        for ci in core_items:
            if ci.explanation not in seen_msgs:
                items.append(ci)
                seen_msgs.add(ci.explanation)

        if not items:
            items.append(
                DiagnosticItem(
                    category=DiagnosticCategory.TIME_CONFIGURATION,
                    severity="CONTRIBUTING_FACTOR",
                    title="Combined Resource Contention",
                    explanation="Multiple interacting constraints (faculty availability, workload limits, section non-overlap, and shared labs) prevented a complete schedule.",
                    suggested_actions=["Try running with 'Allow Partial Timetable' enabled to inspect which sessions cannot fit."],
                )
            )

        summary = f"Proven infeasible: identified {len(items)} constraint conflict(s) / bottleneck(s)."
        return DiagnosisReport(
            summary=summary,
            is_proven_infeasible=True,
            items=items,
        )

    def explain_unscheduled_sessions(
        self,
        unscheduled: List[SchedulableSession],
        scheduled_slots: List[Any],
    ) -> List[UnscheduledSessionInfo]:
        """Generates evidence-based explanations for sessions left unscheduled in partial mode."""
        explanations: List[UnscheduledSessionInfo] = []
        for s in unscheduled:
            sec_name = self.sections[s.section_id].name if s.section_id in self.sections else s.section_id
            sub_name = self.subjects[s.subject_id].name if s.subject_id in self.subjects else s.subject_id
            eligible_facs = self.preprocessor.get_eligible_faculty_ids(s.subject_id, s.faculty_id)
            valid_starts = self.preprocessor.get_valid_start_periods(s.duration)

            if not valid_starts:
                reason = f"No continuous {s.duration}-period window fits without hitting breaks."
            elif s.subject_type == SubjectType.PRACTICAL:
                reason = (
                    f"Could not place {s.duration}-period practical for '{sub_name}' ({sec_name}): "
                    f"compatible '{s.required_lab_type}' lab(s) or eligible faculty ({', '.join(eligible_facs)}) "
                    f"had no conflict-free consecutive {s.duration}-period slot."
                )
            else:
                reason = (
                    f"Could not place '{sub_name}' for '{sec_name}': "
                    f"eligible faculty ({', '.join(eligible_facs)}) were unavailable, at daily/weekly workload limits, or section slots conflicted."
                )

            explanations.append(
                UnscheduledSessionInfo(
                    session_id=s.id,
                    assignment_id=s.assignment_id,
                    subject_id=s.subject_id,
                    section_id=s.section_id,
                    batch_id=s.batch_id,
                    duration=s.duration,
                    reason=reason,
                    affected_entities={
                        "section_ids": [s.section_id],
                        "subject_ids": [s.subject_id],
                        "faculty_ids": eligible_facs,
                    },
                )
            )
        return explanations
