# Level 1 — Single Section Test Plan (`CSE-A`, `I-II`)

**Source:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json)  
**Status:** Prepared for user approval (optimizer not yet executed).

---

## 1. Test Scope & Time Grid

- **Section:** `SEC_CSE_A` (`CSE-A`, Year 1, Semester 2, Fixed Room `CR_7201`)
- **Working Days:** `6` days (`MON–SAT`, `days = [0, 1, 2, 3, 4, 5]`)
- **Periods per Day:** `7` (`9.50–3.40`, 50 min each)
- **Lunch Break:** Period `3` (`12.20–1.10`)
- **Total Teachable Slots:** `36` periods/week

## 2. Subject & Lab Requirements (`CSE-A`)

| Subject | Code | Type | Weekly Periods | Block Size | Faculty / Pair in PDF |
| :--- | :--- | :--- | :---: | :---: | :--- |
| Differential Equations & Vector Calculus (`DEVC`) | `MA23ABS201` | `THEORY` | `6` | `1` | `FAC_K_SIVA_KUMAR` |
| Data Structures/Core (`DS`) | `CS23AES201` | `THEORY` | `4` | `1` | `FAC_M_VIKRAM` |
| Engineering Chemistry (`CHE`) | `CH23ABS101` | `THEORY` | `4` | `1` | `FAC_T_CHANDRAIAH` |
| Basic Electrical & Electronics Engg (`BEEE`) | `EE23AES101` | `THEORY` | `4` | `1` | **Co-taught:** `FAC_P_SURESH` / `FAC_M_BALA_MURALI` |
| Communicative English (`CE`) | `EG23AHS101` | `THEORY` | `3` | `1` | `FAC_T_MURARI` |
| NSS/NCC/Community Service (`NSS`) | `CH23ABS106` | `THEORY` | `2` | `2` | `FAC_T_SUJAN_KUMAR` |
| Data Structures Lab (`DS LAB`) | `CS23AES202` | `PRACTICAL` (`CP_LAB`) | `3` | `3` | `FAC_M_VIKRAM` |
| EEE Workshop (`EEEWS LAB`) | `EE23AES102` | `PRACTICAL` (`EEE_WORKSHOP`) | `3` | `3` | **Co-taught:** `FAC_P_SURESH` / `FAC_M_BALA_MURALI` |
| Chemistry Lab + English Lab (`CHE / CE LAB`) | `CH23ABS102` + `EG23AHS102` | `PRACTICAL` (2 batches) | `4` (`2×2h`) | `2` | `FAC_T_CHANDRAIAH` (`CHE LAB`), `FAC_T_MURARI` (`CE LAB`) |
| `DA` + `LIB` *(flagged)* | — | Non-faculty grid slots | `2 + 1 = 3` | `1` | *None listed in PDF* |

## 3. Validation Checklist (To Execute After Approval)

1. **Completeness:** All `33` faculty-backed periods (`+3` `DA/LIB` if included) scheduled in `36` teachable slots (`0` unscheduled).
2. **Hard Constraints:**
   - `H1`: Zero section/batch overlap; `CHE LAB` & `CE LAB` split batches may run concurrently.
   - `H2`: Zero faculty overlap (including shared `FAC_M_VIKRAM` across `DS` & `DS LAB`, `FAC_T_CHANDRAIAH` across `CHE` & `CHE LAB`, `FAC_T_MURARI` across `CE` & `CE LAB`).
   - `H6–H8`: Valid lab assignment (`CP_LAB`, `EEE_WORKSHOP`, `CHEM_LAB`, `ENG_LAB`) with capacity `>=` student count.
   - `H9` & `H12`: `DS LAB` and `EEEWS` placed strictly in `[0,1,2]` or `[4,5,6]`; `CHE/CE LAB` and `NSS` in `[0,1]`, `[1,2]`, `[4,5]`, or `[5,6]` (note: `CSE-A` has `0` lunch-straddling labs in the PDF).
   - `H10`: Fixed classroom `CR_7201` preserved for all theory sessions.
3. **Separate Validation DB:** Run against a dedicated `validation_institution.db` without touching `academic_timetable.db`.
