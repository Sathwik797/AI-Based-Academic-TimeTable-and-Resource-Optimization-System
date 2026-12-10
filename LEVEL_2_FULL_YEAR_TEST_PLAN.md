# Level 2 — Full Academic Year Test Plan (`CSE-A` through `CSE-G`, `I-II`)

**Source:** [INSTITUTION_REFERENCE_DATASET.json](file:///c:/Users/HP%20440%20G8/Desktop/Final_year_project/INSTITUTION_REFERENCE_DATASET.json)  
**Status:** Prepared for user approval (optimizer not yet executed).

---

## 1. Test Scope

- **Sections:** All `7` sections of `I-II CSE` (`SEC_CSE_A` through `SEC_CSE_G`) in fixed classrooms `7201`, `7203–7208`.
- **Single Optimization Run:** All `7` sections solved together in one `TimetableOptimizer.solve()` call to test global faculty and shared laboratory conflict prevention.
- **Time Grid:** `6` days (`MON–SAT`), `7` periods/day, break at Period `3` (`36` teachable periods/week per section = `252` total section-periods).

## 2. Cross-Section Contention Points Tested

1. **Shared Faculty Across Sections:**
   - `Dr M Vikram`: `CSE-A` & `CSE-B` (`DS` + `DS LAB` = `14` periods/wk)
   - `Dr R Suresh`: `CSE-C` & `CSE-D` (`DS` + `DS LAB` = `14` periods/wk)
   - `D Shahin`: `CSE-E` & `CSE-F` (`DS` + `DS LAB` = `13`–`14` periods/wk)
   - `Dr M Kalyan Kumar`: `CSE-B` & `CSE-F` (`CE` + `CE LAB` = `14` periods/wk)
   - `Dr K Roja`: `CSE-B` & `CSE-F` (`CHE` + `CHE LAB` = `16` periods/wk)
   - `M Bala Murali` (`CSE-A, B`), `P Sreenivasulu` (`CSE-D, E`), `M Kalpana` (`CSE-F, G`) — co-teaching `BEEE` & `EEEWS`
   - `Dr T Sujan Kumar`: `NSS` (`2` periods/wk) across all `7` sections (`14` periods/wk total)
2. **Shared Laboratory Contention:**
   - `DS LAB`: `7` sections × `3` periods = `21` periods/wk (`7` 3-hour blocks) across `CP_LAB` rooms.
   - `EEEWS LAB`: `7` sections × `3` periods = `21` periods/wk (`7` 3-hour blocks) across `EEE_WORKSHOP` rooms.
   - `CHE / CE LAB`: `7` sections × `4` periods = `28` periods/wk (`14` 2-hour blocks each) across `CHEM_LAB` and `ENG_LAB` rooms.

## 3. Prerequisites Before Execution (Requires Approval)

1. Confirm room count and capacity for `CP_LAB`, `CHEM_LAB`, `ENG_LAB`, and `EEE_WORKSHOP` (not fully listed in PDF).
2. Confirm how to model co-teaching pairs (`BEEE`/`EEEWS`) — e.g., primary instructor only vs. dual-faculty synchronization.
3. Confirm `CHE/CE LAB` non-break-crossing rule (`[0,1]`, `[1,2]`, `[4,5]`, `[5,6]`) vs. break-straddling (`p2+p4` in `CSE-B, D, E, F, G`).
4. Confirm handling of `DA` (`2/wk`) and `LIB` (`1/wk`) slots (omit vs. no-faculty section reservation) and `CSE-E`/`CSE-F` period-count typos (`34` vs `36`).
