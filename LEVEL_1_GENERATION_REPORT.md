# Level 1 Generation Report — SVCE `CSE-A` (`I-II`)

**Date:** 2026-11-25  
**Source Data:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json) & [PDF_EXTRACTION_VERIFICATION_REPORT.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/PDF_EXTRACTION_VERIFICATION_REPORT.md)  
**Isolated Export:** [svce_level1_cse_a.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/results/svce_level1_cse_a.json)  
**Isolated Validation DB:** `experiments/results/svce_validation.db` (`academic_timetable.db` untouched)

---

## 1. Execution & Solver Summary

| Metric | Result |
| :--- | :--- |
| **Solver Status** | **`FEASIBLE`** (`30.0s` solver time limit) |
| **Total Execution Time** | `30.2441s` |
| **First Feasible Solution Time** | `0.5687s` |
| **Required / Scheduled / Unscheduled Sessions** | `31` / `31` / `0` (**`100.0%` completion**) |
| **Independent Validator Result** | **`is_valid = True`** (`0` hard-constraint violations) |
| **Lab Capacity Validation (`H7`/`H8`)** | **`PENDING`** (`capacity=None`, `student_count=None` — not invented) |
| **Soft-Constraint Total Weighted Penalty** | `13` (`s4_workload_variance=3`, `s6_undesirable_slots=2`; `S1, S2, S3, S5, S7, S8 = 0`) |

---

## 2. Constraint & Resource Verification

- **Section & Classroom Integrity (`H1`, `H10`):** `0` section/batch overlaps; all `CSE-A` sessions use fixed classroom `CR_7201` (`Room 7201`).
- **Co-Teaching (`BEEE` & `EEEWS`):** Both `FAC_P_SURESH` (`Dr P Suresh`) and `FAC_M_BALA_MURALI` (`M Bala Murali`) were assigned simultaneously to all `4` `BEEE` sessions and the `3`-hour `EEEWS` lab (`7` periods/week each), with `0` overlaps.
- **No-Faculty Reservations (`DA` & `LIB`):** `2` `DA` sessions and `1` `LIB` session were scheduled with `faculty_id=None`, `faculty_ids=[]`, reserving `CSE-A` periods without consuming faculty or lab resources.
- **Faculty Workloads (`5`/day, `30`/week, `1` free/day):** `FAC_K_SIVA_KUMAR=6`, `FAC_M_VIKRAM=7`, `FAC_T_CHANDRAIAH=8`, `FAC_T_MURARI=7`, `FAC_P_SURESH=7`, `FAC_M_BALA_MURALI=7`, `FAC_T_SUJAN_KUMAR=2` — `0` daily, weekly, or free-period violations.
- **Lunch & Consecutive Labs (`H9`, `H12`):** `DS LAB` (`3h`, `LAB_CP_IX_4F`), `EEEWS` (`3h`, `LAB_EEEWS_MIN`), `CHE LAB` (`2×2h`, `LAB_CHEM_MIN`), `CE LAB` (`2×2h`, `LAB_ENG_MIN`), and `NSS` (`2h`) all scheduled contiguously without crossing Period `3` lunch.

---

## 3. Conclusion

**Level 1 (`CSE-A`) PASSED** with `100.0%` session completion (`31/31`) and `0` hard-constraint violations (`capacity_validation_status = PENDING`).
