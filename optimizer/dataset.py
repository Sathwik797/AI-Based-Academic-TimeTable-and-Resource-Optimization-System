"""
Generates the synthetic college test dataset for Phase 1.
Contains:
- 2 Departments (CSE, ECE)
- 4 Sections (CSE-3A, CSE-3B, ECE-3A, ECE-3B) with fixed classrooms
- 8 Faculty members (including cross-department teachers Grace and Henry)
- 2 Shared Laboratories (Systems Lab, Hardware Lab)
- Theory & Practical Subjects with multi-period blocks and availability restrictions.
"""
from typing import Dict, List, Set, Tuple
from optimizer.models import (
    Classroom,
    CourseAssignment,
    Department,
    Faculty,
    FacultyAvailability,
    FacultyEligibility,
    Laboratory,
    Section,
    Subject,
    SubjectType,
    TimeGridConfig,
)


def get_synthetic_dataset():
    # 1. Time Grid: 5 days (Mon-Fri: 0..4), 7 periods (0..6), lunch break at period 3
    time_config = TimeGridConfig(
        days=[0, 1, 2, 3, 4],
        periods_per_day=7,
        break_periods={3},  # Lunch break (Period 3: 12:30 - 1:30)
    )

    # 2. Departments
    departments = [
        Department(id="DEP_CSE", name="Computer Science and Engineering", code="CSE"),
        Department(id="DEP_ECE", name="Electronics and Communication Engineering", code="ECE"),
    ]

    # 3. Fixed Classrooms (1-to-1 mapped to sections, NOT optimization variables)
    classrooms = [
        Classroom(id="CR_101", name="Room 101 (CSE 3A)", capacity=60),
        Classroom(id="CR_102", name="Room 102 (CSE 3B)", capacity=60),
        Classroom(id="CR_201", name="Room 201 (ECE 3A)", capacity=60),
        Classroom(id="CR_202", name="Room 202 (ECE 3B)", capacity=60),
    ]

    # 4. Sections
    sections = [
        Section(id="SEC_CSE_3A", department_id="DEP_CSE", name="CSE 3A", fixed_classroom_id="CR_101", student_count=50),
        Section(id="SEC_CSE_3B", department_id="DEP_CSE", name="CSE 3B", fixed_classroom_id="CR_102", student_count=50),
        Section(id="SEC_ECE_3A", department_id="DEP_ECE", name="ECE 3A", fixed_classroom_id="CR_201", student_count=50),
        Section(id="SEC_ECE_3B", department_id="DEP_ECE", name="ECE 3B", fixed_classroom_id="CR_202", student_count=50),
    ]

    # 5. Shared Laboratories (Scarce resources shared across all departments)
    laboratories = [
        Laboratory(id="LAB_SYS", name="Systems Computing Lab", lab_type="SYSTEMS_LAB", capacity=60),
        Laboratory(id="LAB_HW", name="Hardware & Circuits Lab", lab_type="HARDWARE_LAB", capacity=60),
    ]

    # 6. Subjects
    subjects = [
        # Theory Subjects
        Subject(id="SUB_MATH", code="MA301", name="Engineering Mathematics III", subject_type=SubjectType.THEORY),
        Subject(id="SUB_DS", code="CS301", name="Data Structures", subject_type=SubjectType.THEORY),
        Subject(id="SUB_OS", code="CS302", name="Operating Systems", subject_type=SubjectType.THEORY),
        Subject(id="SUB_DE", code="EC301", name="Digital Electronics", subject_type=SubjectType.THEORY),
        Subject(id="SUB_SS", code="EC302", name="Signals & Systems", subject_type=SubjectType.THEORY),
        Subject(id="SUB_PYTHON", code="CS303", name="Python Programming", subject_type=SubjectType.THEORY),
        # Practical Subjects (Requiring shared laboratories)
        Subject(id="SUB_OS_LAB", code="CS302L", name="Operating Systems Lab", subject_type=SubjectType.PRACTICAL, required_lab_type="SYSTEMS_LAB"),
        Subject(id="SUB_DE_LAB", code="EC301L", name="Digital Electronics Lab", subject_type=SubjectType.PRACTICAL, required_lab_type="HARDWARE_LAB"),
        Subject(id="SUB_PY_LAB", code="CS303L", name="Python Lab", subject_type=SubjectType.PRACTICAL, required_lab_type="SYSTEMS_LAB"),
    ]

    # 7. Faculty Members (8 total)
    # Notice: FAC_GRACE is inter-department Maths; FAC_HENRY teaches Python in both CSE and ECE!
    faculty_list = [
        Faculty(id="FAC_ALICE", name="Dr. Alice Smith", department_id="DEP_CSE"),
        Faculty(id="FAC_BOB", name="Prof. Bob Jones", department_id="DEP_CSE"),
        Faculty(id="FAC_CHARLIE", name="Prof. Charlie Brown", department_id="DEP_CSE"),
        Faculty(id="FAC_DAVID", name="Dr. David Miller", department_id="DEP_ECE"),
        Faculty(id="FAC_EMMA", name="Prof. Emma Wilson", department_id="DEP_ECE"),
        Faculty(id="FAC_FRANK", name="Prof. Frank Taylor", department_id="DEP_ECE"),
        Faculty(id="FAC_GRACE", name="Dr. Grace Hopper", department_id="DEP_CSE"),  # Teaches Maths in both CSE & ECE
        Faculty(id="FAC_HENRY", name="Prof. Henry Ford", department_id="DEP_CSE"),   # Teaches Python in both CSE & ECE
    ]

    # 8. Faculty Eligibility
    faculty_eligibility = {
        "FAC_ALICE": FacultyEligibility(faculty_id="FAC_ALICE", eligible_subject_ids={"SUB_DS", "SUB_OS", "SUB_OS_LAB"}),
        "FAC_BOB": FacultyEligibility(faculty_id="FAC_BOB", eligible_subject_ids={"SUB_OS", "SUB_OS_LAB", "SUB_PYTHON", "SUB_PY_LAB"}),
        "FAC_CHARLIE": FacultyEligibility(faculty_id="FAC_CHARLIE", eligible_subject_ids={"SUB_DS", "SUB_PYTHON", "SUB_PY_LAB"}),
        "FAC_DAVID": FacultyEligibility(faculty_id="FAC_DAVID", eligible_subject_ids={"SUB_DE", "SUB_DE_LAB", "SUB_SS"}),
        "FAC_EMMA": FacultyEligibility(faculty_id="FAC_EMMA", eligible_subject_ids={"SUB_DE", "SUB_DE_LAB"}),
        "FAC_FRANK": FacultyEligibility(faculty_id="FAC_FRANK", eligible_subject_ids={"SUB_SS", "SUB_DE"}),
        "FAC_GRACE": FacultyEligibility(faculty_id="FAC_GRACE", eligible_subject_ids={"SUB_MATH"}),
        "FAC_HENRY": FacultyEligibility(faculty_id="FAC_HENRY", eligible_subject_ids={"SUB_PYTHON", "SUB_PY_LAB"}),
    }

    # 9. Faculty Availability Restrictions (H4 testing)
    # E.g. Dr. Alice unavailable on Monday morning (Day 0, periods 0, 1)
    # Dr. Grace (Maths) unavailable Friday afternoon (Day 4, periods 4, 5, 6)
    faculty_availability = {
        "FAC_ALICE": FacultyAvailability(faculty_id="FAC_ALICE", unavailable_slots={(0, 0), (0, 1)}),
        "FAC_BOB": FacultyAvailability(faculty_id="FAC_BOB", unavailable_slots=set()),
        "FAC_CHARLIE": FacultyAvailability(faculty_id="FAC_CHARLIE", unavailable_slots=set()),
        "FAC_DAVID": FacultyAvailability(faculty_id="FAC_DAVID", unavailable_slots={(2, 4), (2, 5)}),
        "FAC_EMMA": FacultyAvailability(faculty_id="FAC_EMMA", unavailable_slots=set()),
        "FAC_FRANK": FacultyAvailability(faculty_id="FAC_FRANK", unavailable_slots=set()),
        "FAC_GRACE": FacultyAvailability(faculty_id="FAC_GRACE", unavailable_slots={(4, 4), (4, 5), (4, 6)}),
        "FAC_HENRY": FacultyAvailability(faculty_id="FAC_HENRY", unavailable_slots={(1, 0), (1, 1)}),
    }

    # 10. Course Assignments
    # Total weekly periods per section: 18 periods
    # (Theory: 4 subjects x 4/3 periods = 14; Practical: 2 labs x 2-period continuous block = 4 periods; Total = 18 periods out of 30 active periods)
    assignments = [
        # --- CSE 3A ---
        CourseAssignment(id="ASG_CSE3A_MTH", subject_id="SUB_MATH", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_GRACE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_CSE3A_DS", subject_id="SUB_DS", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_ALICE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_CSE3A_OS", subject_id="SUB_OS", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_BOB", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_CSE3A_PY", subject_id="SUB_PYTHON", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_CHARLIE", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_CSE3A_OS_LAB", subject_id="SUB_OS_LAB", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_ALICE", weekly_periods=2, block_size=2),
        CourseAssignment(id="ASG_CSE3A_PY_LAB", subject_id="SUB_PY_LAB", section_id="SEC_CSE_3A", batch_id=None, faculty_id="FAC_CHARLIE", weekly_periods=2, block_size=2),

        # --- CSE 3B ---
        CourseAssignment(id="ASG_CSE3B_MTH", subject_id="SUB_MATH", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_GRACE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_CSE3B_DS", subject_id="SUB_DS", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_CHARLIE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_CSE3B_OS", subject_id="SUB_OS", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_ALICE", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_CSE3B_PY", subject_id="SUB_PYTHON", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_HENRY", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_CSE3B_OS_LAB", subject_id="SUB_OS_LAB", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_BOB", weekly_periods=2, block_size=2),
        CourseAssignment(id="ASG_CSE3B_PY_LAB", subject_id="SUB_PY_LAB", section_id="SEC_CSE_3B", batch_id=None, faculty_id="FAC_HENRY", weekly_periods=2, block_size=2),

        # --- ECE 3A ---
        CourseAssignment(id="ASG_ECE3A_MTH", subject_id="SUB_MATH", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_GRACE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_ECE3A_DE", subject_id="SUB_DE", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_DAVID", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_ECE3A_SS", subject_id="SUB_SS", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_FRANK", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_ECE3A_PY", subject_id="SUB_PYTHON", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_HENRY", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_ECE3A_DE_LAB", subject_id="SUB_DE_LAB", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_DAVID", weekly_periods=2, block_size=2),
        CourseAssignment(id="ASG_ECE3A_PY_LAB", subject_id="SUB_PY_LAB", section_id="SEC_ECE_3A", batch_id=None, faculty_id="FAC_HENRY", weekly_periods=2, block_size=2),

        # --- ECE 3B ---
        CourseAssignment(id="ASG_ECE3B_MTH", subject_id="SUB_MATH", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_GRACE", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_ECE3B_DE", subject_id="SUB_DE", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_EMMA", weekly_periods=4, block_size=1),
        CourseAssignment(id="ASG_ECE3B_SS", subject_id="SUB_SS", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_DAVID", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_ECE3B_PY", subject_id="SUB_PYTHON", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_BOB", weekly_periods=3, block_size=1),
        CourseAssignment(id="ASG_ECE3B_DE_LAB", subject_id="SUB_DE_LAB", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_EMMA", weekly_periods=2, block_size=2),
        CourseAssignment(id="ASG_ECE3B_PY_LAB", subject_id="SUB_PY_LAB", section_id="SEC_ECE_3B", batch_id=None, faculty_id="FAC_BOB", weekly_periods=2, block_size=2),
    ]

    return {
        "time_config": time_config,
        "departments": departments,
        "classrooms": classrooms,
        "sections": sections,
        "laboratories": laboratories,
        "subjects": subjects,
        "faculty": faculty_list,
        "faculty_eligibility": faculty_eligibility,
        "faculty_availability": faculty_availability,
        "assignments": assignments,
    }

