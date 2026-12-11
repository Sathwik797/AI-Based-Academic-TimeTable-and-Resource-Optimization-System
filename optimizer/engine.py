"""
Top-level engine orchestrator for CP-SAT Timetable Generation.
Handles data preparation, constraint assembly, solver execution,
status reporting, and independent validation.
"""
import time
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model
from optimizer.diagnostics import DiagnosisReport, InfeasibilityDiagnoser
from optimizer.hard_constraints import HardConstraintBuilder
from optimizer.models import (
    Batch,
    CourseAssignment,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    Section,
    SoftConstraintWeights,
    Subject,
    SubjectType,
    TimeGridConfig,
)
from optimizer.preprocessor import DataPreprocessor
from optimizer.soft_constraints import SoftConstraintBuilder
from optimizer.validator import ScheduledSlot, TimetableValidator, ValidationReport


class SolverStatus(str, Enum):
    OPTIMAL = "OPTIMAL"
    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    UNKNOWN = "UNKNOWN"
    MODEL_INVALID = "MODEL_INVALID"


class _FirstSolutionTimerCallback(cp_model.CpSolverSolutionCallback):
    """Records wall-clock time to the first feasible solution found by CP-SAT."""

    def __init__(self, start_time: float):
        super().__init__()
        self._start_time = start_time
        self.first_solution_time: Optional[float] = None

    def on_solution_callback(self) -> None:
        if self.first_solution_time is None:
            self.first_solution_time = time.time() - self._start_time


@dataclass
class OptimizationResult:
    status: SolverStatus
    solve_time_seconds: float
    objective_value: Optional[float]
    schedule: List[ScheduledSlot]
    validation_report: Optional[ValidationReport]
    error_message: Optional[str] = None
    is_partial: bool = False
    scheduled_count: int = 0
    unscheduled_count: int = 0
    diagnosis_report: Optional[DiagnosisReport] = None
    first_feasible_time_seconds: Optional[float] = None


class TimetableOptimizer:
    def __init__(
        self,
        time_config: TimeGridConfig,
        departments: List[Department],
        sections: List[Section],
        laboratories: List[Laboratory],
        subjects: List[Subject],
        faculty: List[Faculty],
        faculty_eligibility: Dict[str, FacultyEligibility],
        faculty_availability: Dict[str, FacultyAvailability],
        assignments: List[CourseAssignment],
        weights: SoftConstraintWeights = SoftConstraintWeights(),
        batches: Optional[List[Batch]] = None,
        external_lab_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
        allocate_lab_rooms: bool = True,
        external_faculty_blocks: Optional[Dict[str, Set[Tuple[int, int]]]] = None,
    ):
        self.time_config = time_config
        self.departments = departments
        self.sections = sections
        self.batches = batches or []
        self.laboratories = laboratories
        self.subjects = subjects
        self.faculty = faculty
        self.faculty_eligibility = faculty_eligibility
        self.faculty_availability = faculty_availability
        self.assignments = assignments
        self.weights = weights
        self.external_lab_blocks = external_lab_blocks or {}
        self.allocate_lab_rooms = allocate_lab_rooms
        self.external_faculty_blocks = external_faculty_blocks or {}

        self.preprocessor = DataPreprocessor(
            time_config=self.time_config,
            sections=self.sections,
            laboratories=self.laboratories,
            subjects=self.subjects,
            assignments=self.assignments,
            faculty_eligibility=self.faculty_eligibility,
            faculty_availability=self.faculty_availability,
            batches=self.batches,
            faculty=self.faculty,
            external_lab_blocks=self.external_lab_blocks,
            external_faculty_blocks=self.external_faculty_blocks,
            allocate_lab_rooms=self.allocate_lab_rooms,
        )

    def solve(
        self,
        time_limit_seconds: float = 30.0,
        num_workers: int = 4,
        random_seed: Optional[int] = None,
        allow_partial: bool = False,
        diagnose_infeasibility: bool = True,
    ) -> OptimizationResult:
        start_time = time.time()

        # Step 1: Pre-validation of input integrity
        input_errors = self.preprocessor.validate_inputs()
        sessions = self.preprocessor.generate_sessions() if not input_errors else []
        diagnoser = InfeasibilityDiagnoser(
            time_config=self.time_config,
            sections=self.sections,
            laboratories=self.laboratories,
            subjects=self.subjects,
            faculty=self.faculty,
            faculty_eligibility=self.faculty_eligibility,
            faculty_availability=self.faculty_availability,
            preprocessor=self.preprocessor,
            sessions=sessions,
        )

        if input_errors:
            diag_report = diagnoser.diagnose_pre_solve_errors(input_errors)
            return OptimizationResult(
                status=SolverStatus.MODEL_INVALID,
                solve_time_seconds=time.time() - start_time,
                objective_value=None,
                schedule=[],
                validation_report=None,
                error_message="; ".join(input_errors),
                is_partial=False,
                scheduled_count=0,
                unscheduled_count=0,
                diagnosis_report=diag_report,
            )

        # Step 3: Initialize CP-SAT model
        model = cp_model.CpModel()

        # Step 4: Add Decision Variables and Hard Constraints (H1 to H13 + Workload)
        hard_builder = HardConstraintBuilder(
            model=model,
            sessions=sessions,
            laboratories=self.laboratories,
            time_config=self.time_config,
            preprocessor=self.preprocessor,
            faculty=self.faculty,
            allocate_lab_rooms=self.allocate_lab_rooms,
        )
        hard_builder.build_all_hard_constraints(allow_partial=allow_partial)

        # Step 5: Add Soft Constraints and Objective Function (S1 to S8)
        soft_builder = SoftConstraintBuilder(
            model=model,
            sessions=sessions,
            time_config=self.time_config,
            x_vars=hard_builder.x,
            weights=self.weights,
            laboratories=self.laboratories,
            z_vars=hard_builder.z,
            w_vars=hard_builder.w,
            u_vars=hard_builder.u,
            faculty_ids=hard_builder.all_faculty_ids,
        )
        if allow_partial and hard_builder.scheduled:
            # Primary goal in partial mode: maximize scheduled periods (minimize unscheduled)
            # Secondary goal: minimize soft penalties
            unscheduled_penalty = [
                10000 * s.duration * (1 - hard_builder.scheduled[s.id])
                for s in sessions
                if s.id in hard_builder.scheduled
            ]
            soft_builder.penalty_terms.extend(unscheduled_penalty)

        soft_builder.build_objective()

        # Step 6: Configure Solver
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = time_limit_seconds
        solver.parameters.num_workers = num_workers
        if random_seed is not None:
            solver.parameters.random_seed = random_seed

        # Step 7: Run Optimization
        sol_callback = _FirstSolutionTimerCallback(start_time)
        cp_status = solver.Solve(model, sol_callback)
        elapsed = time.time() - start_time

        # Map CP-SAT status
        status_map = {
            cp_model.OPTIMAL: SolverStatus.OPTIMAL,
            cp_model.FEASIBLE: SolverStatus.FEASIBLE,
            cp_model.INFEASIBLE: SolverStatus.INFEASIBLE,
            cp_model.UNKNOWN: SolverStatus.UNKNOWN,
            cp_model.MODEL_INVALID: SolverStatus.MODEL_INVALID,
        }
        mapped_status = status_map.get(cp_status, SolverStatus.UNKNOWN)

        if mapped_status not in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE):
            diag_report = None
            if mapped_status == SolverStatus.INFEASIBLE and diagnose_infeasibility:
                diag_report = diagnoser.diagnose_infeasibility()
            elif mapped_status == SolverStatus.UNKNOWN:
                diag_report = DiagnosisReport(
                    summary=(
                        f"Solver reached time limit ({time_limit_seconds}s) with status UNKNOWN; "
                        "feasibility was neither proven nor disproven."
                    ),
                    is_proven_infeasible=False,
                    items=[],
                )
            elif mapped_status == SolverStatus.MODEL_INVALID:
                diag_report = DiagnosisReport(
                    summary="CP-SAT model was rejected as MODEL_INVALID.",
                    is_proven_infeasible=False,
                    items=[],
                )

            return OptimizationResult(
                status=mapped_status,
                solve_time_seconds=elapsed,
                objective_value=None,
                schedule=[],
                validation_report=None,
                error_message=diag_report.summary if diag_report else f"Solver stopped with status: {mapped_status.value}",
                is_partial=False,
                scheduled_count=0,
                unscheduled_count=len(sessions),
                diagnosis_report=diag_report,
            )

        # Step 8: Extract Schedule
        schedule: List[ScheduledSlot] = []
        for s in sessions:
            for d in self.time_config.days:
                for p in range(self.time_config.periods_per_day):
                    if (s.id, d, p) in hard_builder.x and solver.Value(hard_builder.x[s.id, d, p]) == 1:
                        # Determine assigned faculty (from CP-SAT w[s, f] selection)
                        if not s.requires_faculty:
                            assigned_faculty_ids: tuple[str, ...] = ()
                            assigned_faculty_id = None
                        else:
                            selected = [
                                fac_id
                                for fac_id in sorted(hard_builder.all_faculty_ids)
                                if (s.id, fac_id) in hard_builder.w
                                and solver.Value(hard_builder.w[s.id, fac_id]) == 1
                            ]
                            if not selected and s.faculty_id:
                                selected = [s.faculty_id]
                            assigned_faculty_ids = tuple(selected)
                            assigned_faculty_id = selected[0] if selected else None

                        # Determine assigned lab if practical
                        assigned_lab_id = None
                        if s.subject_type == SubjectType.PRACTICAL:
                            for lab in self.laboratories:
                                if (s.id, lab.id) in hard_builder.y and solver.Value(hard_builder.y[s.id, lab.id]) == 1:
                                    assigned_lab_id = lab.id
                                    break

                        periods_occupied = list(range(p, p + s.duration))
                        slot = ScheduledSlot(
                            session_id=s.id,
                            assignment_id=s.assignment_id,
                            subject_id=s.subject_id,
                            section_id=s.section_id,
                            faculty_id=assigned_faculty_id,
                            day=d,
                            start_period=p,
                            duration=s.duration,
                            periods=periods_occupied,
                            subject_type=s.subject_type,
                            classroom_id=s.fixed_classroom_id,
                            lab_id=assigned_lab_id,
                            batch_id=s.batch_id,
                            faculty_ids=assigned_faculty_ids,
                        )
                        schedule.append(slot)

        # Step 9: Independent Verification
        scheduled_ids = {slot.session_id for slot in schedule}
        unscheduled_sessions = [s for s in sessions if s.id not in scheduled_ids]
        is_partial = len(unscheduled_sessions) > 0

        validator = TimetableValidator(
            time_config=self.time_config,
            sessions=sessions,
            sections=self.sections,
            laboratories=self.laboratories,
            subjects=self.subjects,
            faculty_availability={k: v.unavailable_slots for k, v in self.faculty_availability.items()},
            faculty_eligibility={k: v.eligible_subject_ids for k, v in self.faculty_eligibility.items()},
            faculty=self.faculty,
            external_lab_blocks=self.external_lab_blocks,
            external_faculty_blocks=self.external_faculty_blocks,
            allocate_lab_rooms=self.allocate_lab_rooms,
        )
        validation_report = validator.validate(schedule, allow_partial=allow_partial)

        diag_report = None
        if is_partial:
            unsched_infos = diagnoser.explain_unscheduled_sessions(unscheduled_sessions, schedule)
            diag_report = DiagnosisReport(
                summary=f"Partial valid timetable generated: {len(schedule)}/{len(sessions)} sessions scheduled, {len(unscheduled_sessions)} unscheduled.",
                is_proven_infeasible=False,
                items=diagnoser._run_structural_capacity_checks(),
                unscheduled_sessions=unsched_infos,
            )

        return OptimizationResult(
            status=mapped_status,
            solve_time_seconds=elapsed,
            objective_value=solver.ObjectiveValue() if mapped_status in (SolverStatus.OPTIMAL, SolverStatus.FEASIBLE) else None,
            schedule=schedule,
            validation_report=validation_report,
            error_message=None,
            is_partial=is_partial,
            scheduled_count=len(schedule),
            unscheduled_count=len(unscheduled_sessions),
            diagnosis_report=diag_report,
            first_feasible_time_seconds=sol_callback.first_solution_time,
        )

