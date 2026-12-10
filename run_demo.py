"""
Demonstration CLI script for Phase 1.
Runs the CP-SAT engine on the synthetic dataset, formats the timetable
by Section and Faculty, and prints the Independent Validation Report.
"""
from optimizer.dataset import get_synthetic_dataset
from optimizer.engine import SolverStatus, TimetableOptimizer


def print_section_timetable(schedule, sections, time_config):
    days_map = {0: "Monday", 1: "Tuesday", 2: "Wednesday", 3: "Thursday", 4: "Friday"}
    sec_ids = [s.id for s in sections]

    for sec_id in sec_ids:
        print(f"\n{'='*75}")
        print(f" TIMETABLE: SECTION {sec_id}")
        print(f"{'='*75}")
        slots_by_day = {d: {} for d in time_config.days}
        for slot in schedule:
            if slot.section_id == sec_id:
                for p in slot.periods:
                    details = f"{slot.subject_id} ({slot.faculty_id})"
                    if slot.lab_id:
                        details += f" [{slot.lab_id}]"
                    else:
                        details += f" [Room: {slot.classroom_id}]"
                    slots_by_day[slot.day][p] = details

        header = f"{'Day':<10} | " + " | ".join([f"P{p}" if p != 3 else "LUNCH" for p in range(time_config.periods_per_day)])
        print(header)
        print("-" * len(header))

        for d in time_config.days:
            row = [f"{days_map[d]:<10}"]
            for p in range(time_config.periods_per_day):
                if p in time_config.break_periods:
                    row.append("--- BREAK ---")
                else:
                    row.append(slots_by_day[d].get(p, "FREE")[:14])
            print(" | ".join(row))


def main():
    print("==================================================================")
    print(" AI-Based Academic Timetable Optimization Engine (OR-Tools CP-SAT)")
    print(" Phase 1: Standalone Optimization Demonstration")
    print("==================================================================")

    data = get_synthetic_dataset()
    optimizer = TimetableOptimizer(
        time_config=data["time_config"],
        departments=data["departments"],
        sections=data["sections"],
        laboratories=data["laboratories"],
        subjects=data["subjects"],
        faculty=data["faculty"],
        faculty_eligibility=data["faculty_eligibility"],
        faculty_availability=data["faculty_availability"],
        assignments=data["assignments"],
    )

    print("\nStarting CP-SAT solver...")
    result = optimizer.solve(time_limit_seconds=15.0)

    print(f"\n>>> Solver Status: {result.status.value}")
    print(f">>> Solve Time: {result.solve_time_seconds:.3f} seconds")
    print(f">>> Objective Penalty Score: {result.objective_value}")

    if result.validation_report:
        report = result.validation_report
        print(f"\n--- Independent Validation Report ---")
        print(f"Valid Conflict-Free Timetable: {report.is_valid}")
        print(f"Hard Constraint Violations: {report.hard_violations_count}")
        print(f"Total Sessions Scheduled: {report.total_slots_scheduled}")
        print(f"Laboratory Utilization (periods booked): {report.lab_utilization}")
        print(f"Faculty Workload (periods teaching): {report.faculty_workload}")

    # Display section timetables
    print_section_timetable(result.schedule, data["sections"], data["time_config"])


if __name__ == "__main__":
    main()

