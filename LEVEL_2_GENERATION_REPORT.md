# Level 2 Generation Report — SVCE `CSE-A` through `CSE-G` (`I-II` Joint Run)

**Date:** 2026-11-25  
**Source Data:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json) & [PDF_EXTRACTION_VERIFICATION_REPORT.md](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/PDF_EXTRACTION_VERIFICATION_REPORT.md)  
**Isolated Export:** [svce_level2_all_sections.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/experiments/results/svce_level2_all_sections.json)

---

## 1. Joint Optimization Execution Summary

| Metric | Result |
| :--- | :--- |
| **Solver Status** | **`INFEASIBLE`** (proven infeasible by CP-SAT) |
| **Execution Time** | `5.1776s` |
| **Required / Scheduled / Unscheduled Sessions** | `217` / `0` / `217` (`0.0%` completion) |
| **Independent Validator Result** | `N/A` (no schedule produced; `allow_partial=False`) |
| **Lab Capacity Validation (`H7`/`H8`)** | **`PENDING`** (lab room counts & capacities not provided in PDF) |

---

## 2. Root-Cause Proof of Infeasibility (Missing Lab Room Counts)

Because we strictly obeyed **"Do not invent lab room counts"** and **"Keep lunch as a hard non-teaching period"**, Level 2 was configured with the `2` documented `CP_LAB` rooms (`VII BLOCK GROUND FLOOR`, `IX BLOCK IV FLOOR`) and `1` minimum placeholder room each for `CHEM_LAB`, `ENG_LAB`, and `EEE_WORKSHOP` (whose room counts are blank in the PDF).

By the **Pigeonhole Principle**, `1` `CHEM_LAB` and `1` `ENG_LAB` cannot satisfy all `7` sections without crossing the Period `3` lunch break:

1. Each day has `6` teachable periods split by Period `3` lunch into a `3`-period morning (`[0, 1, 2]`) and a `3`-period afternoon (`[4, 5, 6]`).
2. Because `2`-hour lab blocks cannot cross Period `3` lunch (`H9` / `H12`), **at most `1` non-overlapping `2`-hour block fits in the morning** (`[0,1]` or `[1,2]`) and **at most `1` in the afternoon** (`[4,5]` or `[5,6]`) = **maximum `2` blocks/day per room**.
3. Across `6` working days (`MON–SAT`), **`1` lab room can host at most `2 × 6 = 12` two-hour blocks per week**.
4. `CSE-A` through `CSE-G` (`7` sections × `2` blocks/week) require **`14` two-hour `CHE LAB` blocks** and **`14` two-hour `CE LAB` blocks** per week (`14 > 12`).

*(Note: This also explains why the institution's manual PDF timetable placed `6` `CHE / CE LAB` blocks across the `12.20–1.10` lunch break (`p2 + p4`), or why SVCE must physically have `>= 2` `CHEM_LAB` rooms and `>= 2` `ENG_LAB` rooms if lunch-crossing is prohibited.)*

---

## 3. Required User Input to Unblock Level 2

To re-run Level 2 without weakening `H9`/`H12` or inventing data, please provide:
1. Actual number of available rooms (and seating capacities) for **`CHEM_LAB`**, **`ENG_LAB`**, **`EEE_WORKSHOP`**, and **`CP_LAB`**.
2. Approximate student strength per section and per practical batch (for `H7`/`H8` capacity validation).
