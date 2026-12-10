# Phase P0 — Critical Correctness & Reliability Implementation Plan

Date: 2026-12-10  
Status: **Planning only — implementation requires explicit user approval.**  
Primary objective: reliable, conflict-free academic timetables. Phase P2 and subsequent phases remain paused.

## 1. Scope, evidence, and boundaries

This roadmap is based on inspection of the current optimizer, backend services and models, API schemas, Alembic configuration and revisions, frontend components, and tests. This planning pass made no source/configuration changes, ran no migrations or seed scripts, and did not modify the live database. The only intended new file is this roadmap.

Read-only database inspection during this pass found:

- 15 application tables; Alembic revision `52a81d0ff471`.
- `PRAGMA integrity_check`: `ok`; `PRAGMA foreign_key_check`: no violations.
- One published timetable, `TT_RUN_D4C4163D`, for `2026-2027 ODD`, scoped to `AY_CSE_Y3_S5`, containing 36 entries. Its stored report says complete and valid; that is historical validation metadata, not a new independent validation result.
- Its configuration is days `[0,1,2,3,4]`, seven periods, break `[3]`.
- A duplicate assignment group remains: `SEC_CSE_3A`, no batch, `SUB_MATH`, two assignments. Do not merge or delete these automatically, especially because published entries reference them.
- Core foreign keys in assignments, timetables, and entries use database `NO ACTION` deletion behavior. ORM cascades must be considered separately.
- No Git repository is detected by `git rev-parse --show-toplevel`.

Earlier in this conversation, 63 backend tests passed, the frontend build passed, and lint reported ten warnings. Those checks were **not rerun for this planning pass**. Earlier targeted checks reproduced acceptance of an invalid working day and an unknown session ID. Current source inspection confirms those checks are still missing.

Evidence categories used below:

- **Confirmed defect:** demonstrated earlier or directly established by a missing/incorrect code path.
- **Confirmed limitation:** functionality or representation is absent; this does not imply data corruption has occurred.
- **Potential risk:** a failure is possible from the implementation, but no live occurrence or concurrency reproduction is claimed.

### Required invariants

1. Complete schedules contain exactly the expected sessions once each. Partial schedules contain a valid subset without fabricated or duplicated sessions.
2. Every scheduled entry preserves its expected assignment, subject, section, batch, duration, and faculty requirements.
3. Faculty occupancy and workload are global within the academic term, across all active sections and branches.
4. A subject is **not** a globally exclusive resource. Different sections may study the same subject simultaneously with different faculty.
5. Whole-section and batch conflict semantics remain unchanged: separate batches may run concurrently when their resources permit it.
6. Published schedules cannot change as a side effect of generation or academic CRUD. Replacement must be explicit and precisely scoped.
7. Existing joint generation remains supported. P0 supplies a safe scope representation for later sequential section generation without starting that feature's P2 workflow.
8. For SVCE, physical laboratory allocation/capacity checks are optional and disabled when that mode is selected. Practical duration, consecutive periods, section/faculty conflicts, workload, working days, and breaks remain mandatory.
9. Existing optional physical laboratory allocation remains available and retains its allocation, suitability, capacity, and non-overlap checks when enabled.

## 2. Implementation order and shared design decisions

Recommended order after approval:

1. Establish reviewed Git baseline and verified database backup; isolate tests under P0.2.
2. Complete connection/configuration integrity work in P0.2 and rehearse additive migrations on a backup copy.
3. Implement P0.1 validator correctness and stable persisted session identity.
4. Implement P0.5 external commitment representation and workload accounting.
5. Implement the P0.4 transaction coordinator, publication ownership, explicit replacement, and authoritative active-schedule queries.
6. Complete P0.3 academic mutation protection using the same validator, commitment loader, and transaction coordinator. Its independent validation helpers may be developed earlier.
7. Complete P0.6 configuration transport and rendering; its UI work can begin after the response contract is fixed.
8. Run the integrated acceptance matrix, migration/restore rehearsal, and joint-generation regression gate.

These are dependencies, not additional subphases. No subphase is production-complete while its transaction or persistence dependency is missing.

### Shared contracts to settle before coding

- **Stable identity:** persist the exact `ScheduledSlot.session_id`; do not reconstruct it from arbitrary database row order.
- **Explicit scope:** resolve term/department/academic-year selectors to an immutable set of section IDs. In current code, an academic year identifies department/year/semester/term, not an entire department or a single section.
- **Active ownership:** identify active entries through section ownership in a term, rather than only a timetable-level Boolean.
- **Explicit commitments:** keep external teaching separate from ordinary faculty unavailability, retaining entry identity and all participating faculty.
- **Validation context:** each schedule uses its persisted configuration, scope, partial/completeness state, and lab-allocation mode.
- **Common transaction coordinator:** generation publication, manual edits, and scheduling-relevant academic mutations use the same database lock and revision protocol.
- **Error contract:** malformed input uses the existing 400 conventions or schema-level 422; nonexistent entities use 404; conflict with confirmed schedules or stale replacement state uses structured 409. Database failures roll back before responding. Preserve existing editor `message` and `conflict_details` fields while adding stable error codes and affected entity IDs.

## 3. P0.1 — Independent Validator Correctness

### 1. Confirmed root cause

In [optimizer/validator.py](optimizer/validator.py), `TimetableValidator.validate()` compares only schedule length with expected-session count. It detects duplicate scheduled IDs but does not reject unknown IDs or report exact missing IDs. Building `self.sessions` as a dictionary also hides duplicate IDs in the expected input list.

Working-period validation checks the upper period bound and breaks, but omits working-day membership and negative bounds. Consecutive-period validation runs only when `duration > 1`. A one-period slot can therefore provide an inconsistent or empty `periods` list. Entry fields are not comprehensively matched to the expected session. Pinned faculty identity is not enforced separately from subject eligibility; co-teaching checks use subset membership rather than exact required team membership.

A related confirmed persistence defect exists in `DatabaseAdapter.save_timetable()`: `session_index=idx+1` is global across the schedule. `_build_grid_cell()` interprets it as an assignment-local index. `edit_timetable_entry()` instead fabricates local IDs from iteration order. Strict identity checks must address this round trip, including partial schedules.

### 2. Existing files and functions

- [optimizer/validator.py](optimizer/validator.py): `ScheduledSlot`, `ValidationReport`, `TimetableValidator.__init__`, `validate`.
- [optimizer/preprocessor.py](optimizer/preprocessor.py): `validate_inputs`, `generate_sessions`, `get_valid_start_periods`.
- [optimizer/engine.py](optimizer/engine.py): `TimetableOptimizer.solve`, extraction and validation.
- [backend/adapter.py](backend/adapter.py): `save_timetable`, `load_optimizer_inputs`.
- [backend/services/timetable_service.py](backend/services/timetable_service.py): `_build_grid_cell`, `edit_timetable_entry`.
- [backend/models.py](backend/models.py): `TimetableEntryModel`; [backend/schemas.py](backend/schemas.py): edit and view schemas.
- [backend/api/v1/editor.py](backend/api/v1/editor.py): conflict response mapping.

### 3. Proposed technical solution

- Validate expected inputs before converting to lookup dictionaries: unique IDs, positive durations and assignment requirements, valid sections/subjects/batches/faculty, unique working days in `0..6`, positive period count, and in-range breaks. Avoid `block_size=0` modulo errors in the preprocessor.
- Compute expected and scheduled ID sets plus occurrence counts. Reject unknown IDs and any duplicates in both modes. Complete mode requires exact equality; partial mode permits missing IDs and reports them without weakening any check on scheduled entries.
- Match each known slot to its expected assignment ID, subject ID/type, section ID, batch ID, duration, and fixed classroom. Require existing referenced entities. Validate batch membership even when physical laboratory allocation is disabled.
- Require `day in configured_days`, positive duration, nonnegative start, end within the day, and `periods == list(range(start, start+duration))` for **all** sessions. Reject break intersections independently of subject type and allocation mode.
- Normalize participating faculty once per slot while checking duplicate/conflicting representations. A pinned single-faculty session must use that faculty; an unpinned session must use exactly one eligible faculty; a co-taught session must match its required team; a faculty-free reservation must have none. Check existence, eligibility, availability, occupancy, and workload for each participant.
- Retain section/batch, classroom, and optional laboratory checks. Use P0.5 for external teaching loads rather than inferring them from unavailability.
- Persist the exact session ID and expose it unchanged in views and edits. Keep `session_index` assignment-local for compatibility, but stop treating it as the authoritative identity.
- Reconstruct proposed manual edits from persisted identity and the timetable's exact scope/configuration. Validate before mutation, then validate and commit under the P0.4 lock. Reject edits to superseded entries instead of silently editing history. Refresh current validation metadata after accepted edits; retain the original optimization report as historical evidence.
- Carry `allocate_lab_rooms` through generation configuration and manual revalidation. For legacy configurations use the existing enabled behavior. SVCE explicitly selects disabled mode; never infer it from an empty lab table.

### 4. Files expected to change

Existing files above; `backend/services/generator_service.py`; `optimizer/models.py` if validation-context fields are needed; tests in `test_optimizer.py`, `test_api.py`, `test_database.py`, and `test_phase_d_extensions.py`. Add focused validator/round-trip regression tests and an Alembic revision for stable entry identity. Configuration-mode transport also touches the P0.6 frontend request types.

### 5. Database migration requirements

Add a persisted session-ID column and a unique constraint on `(timetable_id, session_id)`. Introduce it additively, backfill, verify, then enforce non-null for validated records. It must allow the same logical session in different historical timetable versions.

For complete legacy timetables, verify assignment counts and expected membership, then assign local identities in deterministic old `session_index` order within each assignment. Record the mapping and normalize the compatibility index. For partial legacy timetables, omitted original IDs may be unrecoverable: do not invent provenance. Produce a preflight exception report and stop the migration for review if identity cannot be established from stored evidence. Preserve all schedule coordinates, resources, entry IDs, and publication state. Store allocation mode in existing configuration JSON; no dedicated column is necessary for that flag.

### 6. Dependencies

P0.2 migration/test safety precedes backfill. P0.5 supplies aggregate workload checks. P0.4 supplies atomic manual-edit protection. Backend and frontend must agree on the persisted lab mode and exact scope.

### 7. Regression risks

Previously accepted malformed inputs will be rejected. Renumbering partial sessions can silently change identity if performed carelessly. Legacy scripts instantiate validators without full faculty lists; update callers explicitly rather than weakening existence checks. Stronger checks must preserve no-faculty reservations, parallel batches, and practical sessions with physical allocation disabled.

### 8. Tests to add

Parameterize allowed/disallowed days, negative/out-of-range periods, empty/inconsistent periods, duration mismatch, missing/unknown/duplicate IDs, and equal-count substitution attacks. Test duplicate expected IDs, unknown referenced entities, wrong subject/section/batch, pinned-faculty substitution, missing/extra co-teachers, eligibility/availability violations, and faculty-free reservations. Test full and partial database round trips, including an omitted middle session. Send invalid edits directly to the API, bypassing the UI. Assert rejected edits leave entries and reports unchanged. Exercise both lab modes and existing H1–H13/workload rules.

### 9. Acceptance criteria

The earlier Sunday and unknown-ID reproductions fail validation. Exact membership is enforced for complete schedules; valid partial subsets pass with explicit missing-session diagnostics. Every valid persisted schedule round-trips with identical session IDs. Manual edits cannot escape configured bounds, alter expected membership, or bypass resource/workload constraints.

### 10. Estimated complexity

**High: approximately 3–4 focused engineering days**, including identity migration and tests. Legacy ambiguous partial records could add review time.

## 4. P0.2 — Database Integrity

### 1. Confirmed root cause

[backend/database.py](backend/database.py) creates an engine without enabling SQLite foreign keys. Earlier inspection of an application connection returned `foreign_keys=0`. Settings and database modules independently read the URL. [alembic/env.py](alembic/env.py) imports `DATABASE_URL` but uses the static INI URL for both online/offline migration setup.

API test fixtures in three modules delete fixed relative filenames. They do not currently name `academic_timetable.db`; accidental live-database deletion is a **potential configuration/path risk**, not an observed test action. A more direct confirmed hazard is [backend/seed.py](backend/seed.py): calling `seed_database()` without an injected session runs `drop_all()` against the application engine.

### 2. Existing files and functions

- `backend/config.py`: `Settings`; `backend/database.py`: engine, `SessionLocal`, `get_db`.
- `alembic/env.py`: `run_migrations_online`, `run_migrations_offline`; `alembic.ini`; the two existing revisions.
- `backend/models.py`: foreign keys and relationship cascades.
- `backend/seed.py`: `seed_database`.
- `tests/test_api.py::test_app`, `test_phase_b_architecture.py::cross_branch_api`, `test_phase_c_diagnostics.py::test_15_api_infeasible_and_partial_endpoints`, database/P1 fixtures.

### 3. Proposed technical solution

- Establish one database URL resolver used by the app, migration environment, and engine factory. Anchor the default SQLite path to the project location, not the process working directory. Keep explicit caller-supplied test URLs distinct. Document environment-file behavior rather than claiming `.env` loading that does not exist.
- Apply a SQLite DBAPI connection listener before any connection is checked out. Enable `PRAGMA foreign_keys=ON` on every new connection and verify it in tests, including connections opened after pool disposal. Migration connections must follow the same rule except any narrowly scoped table-rebuild operation that demonstrably requires a different procedure.
- Make both Alembic modes resolve the same application URL, including URL escaping if it passes through ConfigParser. Remove the silent INI/application target divergence. Never print credentials during checks.
- Use `tmp_path`/`tmp_path_factory` for file databases and explicitly constructed in-memory engines where appropriate. Centralize fixtures in a new `tests/conftest.py`, inject sessions, restore dependency overrides, and dispose engines before cleanup. Remove fixed-filename deletion routines.
- Assert that any destructive test/seed target is an owned temporary path and differs from the resolved live database. Do not use a filename substring as the only safety guard. Tests must configure their database before application setup and must not fall back to a live engine.
- Remove implicit reset behavior from ordinary seeding. Preserve fixture seeding through injected sessions. Any future reset utility must require an explicit disposable target and remain unavailable as a routine live-startup action.
- Preserve existing deletion protection. Align ORM behavior with deliberate policies: referenced academic parents/history are restricted; explicitly owned disposable children may cascade only where current behavior is intended and tests verify it. Translate integrity errors into appropriate responses and always roll back failed transactions.

### Foreign-key/deletion review inventory

| Relationship | Current behavior observed | P0 treatment |
|---|---|---|
| Department → academic years; year → sections | ORM `delete-orphan`; CRUD guards block linked deletes | Keep guards; verify direct ORM paths cannot erase confirmed schedules |
| Section → batches | ORM `delete-orphan`; assignments reference batches | Restrict deletion when assignments/history depend on a batch |
| Faculty → eligibility/availability | ORM owned-child cascades | Allow cleanup only when faculty deletion itself is permitted |
| Subject → eligibility | ORM cascade; assignments depend on subject | Preserve dependency protection |
| Run → timetables → entries | ORM cascades | Preserve historical/active schedules; no administrative bulk deletion bypass |
| Entries → assignment/faculty/classroom/lab | Database `NO ACTION` | Enable actual enforcement; return conflicts for protected dependencies |

### 4. Files expected to change

`backend/config.py`, `backend/database.py`, `backend/seed.py`, `alembic/env.py`, possibly `alembic.ini`, `backend/models.py` only where reviewed constraints require changes, database/API fixtures, new `tests/conftest.py`, migration tests, and `README.md`. Backup/restore instructions should be maintained alongside deployment instructions after approval.

### 5. Database migration requirements

Connection pragmas, URL resolution, and test isolation require no schema migration. Explicit relationship/constraint corrections, if needed after deletion tests, require a new reviewed revision; never rewrite applied migrations. Rehearse the existing SQLite batch-alter migrations with enforcement enabled. No automatic data cleanup is authorized. The current duplicate assignment is a business-rule issue, not a foreign-key violation.

### 6. Dependencies

This is the safety foundation for every P0 migration and test. The backup/rollback procedure in section 10 is a prerequisite for live rollout.

### 7. Regression risks

Foreign-key enforcement may expose invalid insert order, unsafe seed behavior, or previously accepted dangling references. SQLAlchemy ORM cascade behavior can differ from direct SQL deletion. Changing relative-path resolution must not silently open a new empty database. Old migrations may need a tested migration-connection strategy for SQLite table rebuilding; do not disable enforcement globally to make them pass.

### 8. Tests to add

Verify foreign keys on multiple real connections, after pool disposal, and in migration-created databases. Reject invalid FKs through raw SQL and ORM. Test guarded deletion and allowed child cleanup. Run Alembic on a temporary SQLite target and a disposable PostgreSQL database; compare application/migration destinations and metadata. Invoke tests from different working directories; prove live-target safeguards reject deletion/reset. Exercise normal seed behavior and transaction recovery after integrity errors.

### 9. Acceptance criteria

All application SQLite connections enforce foreign keys. App and Alembic use the same configured database. Tests cannot resolve to or delete the live database. Existing referenced records survive all protected delete paths. A backup can be restored and validated on a separate target before rollout.

### 10. Estimated complexity

**Medium–high: approximately 2–3 days**, including migration rehearsal and fixture conversion; PostgreSQL environment availability is an external dependency.

## 5. P0.3 — Published Timetable Protection

### 1. Confirmed root cause

`AcademicService.update_course_assignment()` and `update_subject()` apply changes directly after limited validation; neither validates dependent published schedules. Section/year changes can alter scope or classroom assumptions similarly.

Some protections already exist and must be preserved: eligibility revocation checks pinned assignments and published entries; adding unavailability checks directly occupied periods; assignment deletion checks historical entry references; faculty updates check loads. However, faculty loads are checked **per timetable**, not across active schedules in the term, and `min_daily_free_periods` changes are not checked against the schedule. Marking a previously free period unavailable can also violate minimum-free requirements without overlapping a class. These are confirmed coverage gaps. A concurrent mutation/publication bypass is a potential race until reproduced.

### 2. Existing files and functions

[backend/services/academic_service.py](backend/services/academic_service.py): `update_course_assignment`, `_validate_assignment`, `update_subject`, `update_faculty`, `delete_faculty_eligibility`, `create_faculty_availability`, `delete_faculty_availability`, section/year/classroom/laboratory mutations. Also `backend/api/v1/academic.py`, model relationships, timetable loading and validator paths, and `tests/test_phase_p1_crud.py`.

### 3. Proposed technical solution

- Add a shared published-schedule guard service. Discover affected sections, faculty, resources, and all active terms before applying a scheduling-relevant mutation.
- Load schedules with stable stored identities and their original contexts. Stage the proposed academic changes in a rollback-capable transaction, flush only as needed, reload the relevant authoritative data, and independently revalidate the resulting active schedules.
- Hold the P0.4 database lock across authoritative reads, validation, and commit. Avoid helper-level `commit()` calls that break the outer transaction.
- Reject violating changes with structured 409 including timetable/section/entity IDs and constraint details. Roll back the proposal completely. Continue to permit metadata edits and scheduling changes that demonstrably preserve the active schedule.
- Protect creates as well as updates/deletes: adding required sessions to a confirmed complete section silently makes it incomplete today. Reject such changes until an explicit replacement workflow is used. A partial timetable may retain missing work, but changing required membership must be explicit and must not quietly enlarge its missing set.
- Check faculty caps and free periods across the active term aggregate. Check availability changes that consume free periods as well as occupied periods. Reuse the same participant enumeration for co-teaching where supported.
- Check subject type/lab requirements, section batch membership and classroom mapping, and academic-year/term moves. Use the timetable's lab mode: no new physical-room requirement for SVCE.
- Preserve existing pinned-eligibility and historical-deletion guards. Do not relax them incidentally. Allow normal unused-data CRUD and harmless name/email changes.
- When legacy published data already violates a rule, report the pre-existing problem and reject dependent scheduling mutations; permit unrelated descriptive changes. Do not automatically unpublish, repair, or delete it.

### 4. Files expected to change

`backend/services/academic_service.py`, new `backend/services/published_schedule_guard.py`, shared transaction/publication modules from P0.4, `backend/adapter.py`, schemas/router error handling as needed, `frontend/src/pages/AcademicPage.tsx` for readable conflict details, and P1/API regression tests.

### 5. Database migration requirements

No dedicated migration for the guard itself. It relies on stable identity/context and active-scope/revision migrations from P0.1/P0.4. Audit records proposed in P0.4 should also record successful scheduling-relevant academic changes.

### 6. Dependencies

P0.1 provides trustworthy validation; P0.5 provides complete workload calculations; P0.4 makes validation atomic and identifies authoritative active entries. P0.2 enables integrity guarantees and safe fixture setup.

### 7. Regression risks

Overly broad guards can block harmless CRUD. Mutable joins can conceal old schedule assumptions if used instead of stored identity/context. Querying all historical entries can wrongly inflate workload; querying only one active timetable undercounts it. A new session may be hidden by an overly permissive partial flag. Error payload changes must remain readable in the existing UI.

### 8. Tests to add

Start from published fixtures and attempt subject/section/batch/duration/weekly-requirement/pinned-faculty changes. Test eligibility revocation for selected faculty, new unavailability at taught and last-free periods, raised minimum-free requirements, and daily/weekly caps exceeded only by the combined branches. Test subject theory-to-practical changes in both lab modes. Test section/year scope moves and adding assignments to complete published sections. Assert 409 and no persisted changes on failure; assert safe CRUD still succeeds. Add races between publication and academic updates.

### 9. Acceptance criteria

No supported scheduling-relevant academic write can leave an active published timetable invalid or silently incomplete. Conflicting changes return actionable conflicts with unchanged database state. Valid edits and existing CRUD remain usable. Term aggregates do not mix separate academic terms.

### 10. Estimated complexity

**High: approximately 3–4 days**, once shared validator/transaction dependencies exist.

## 6. P0.4 — Publication Scope and Concurrency Safety

### 1. Confirmed root cause

`save_timetable()` supersedes only equal `academic_year_id` scopes, with a separate `NULL` whole-term case. Whole-term and branch publications can therefore remain active over the same sections. `GeneratorService.generate_timetable()` commits configuration and run records before saving, always publishes successful validated results, and has no explicit replacement request or final locked conflict check.

`get_active_timetables()` selects timetable-level `is_published` and can fall back to a draft. It also combines terms when no filter is provided. The generator can load all terms when neither term nor year is passed, while labeling the result with the first resolved term. Department generation is not a current explicit request scope; department retrieval is implemented. These are confirmed representation/scope limitations. Simultaneous publication conflicts are a **potential race**, not a claimed live incident.

### 2. Existing files and functions

`backend/adapter.py`: `save_timetable`, `load_external_commitments`, `load_optimizer_inputs`; `backend/services/generator_service.py`: `generate_timetable`, `_resolve_academic_term`; `backend/services/timetable_service.py`: active/latest queries, all view methods, analytics, editing; `backend/models.py`: timetable/run/configuration models; `backend/schemas.py`: generation requests/responses; timetable/editor routers; frontend generation and timetable APIs.

### 3. Proposed technical solution

**Canonical scope and ownership**

- Resolve each generation to one explicit academic term and a frozen section set. Preserve whole-term and academic-year joint generation. Represent a department as all its eligible sections in that term; reserve a section-set selector internally for later sequential generation. Do not implement the P2 sequential UI/orchestration now.
- Reject inconsistent selectors. If exactly one term exists, a default may resolve to it; if multiple terms exist, require selection rather than combining them under one label.
- Add immutable timetable coverage rows `(timetable_id, section_id)` and an active ownership registry with a unique key `(academic_term, section_id)` pointing to a covered timetable. Enforce references with foreign keys/composite keys where possible.
- Coverage includes requested sections with zero placed sessions, not just sections observed in entries. Record generation scope and expected-membership context at creation.
- Use the registry as the source of truth for views, commitments, CRUD protection, and analytics. Keep `is_published` only as a synchronized compatibility summary: true when at least one section remains active.
- On explicit replacement of section A from an old A+B timetable, transfer only A's ownership. B continues to use its unchanged old entries. Every active-entry query must filter by ownership, not merely the old timetable flag. Never delete old entries or rewrite their historical scope.
- Keep draft/historical retrieval explicitly separate; do not present draft fallback as confirmed data.

**Replacement policy**

- Default generation may publish only uncovered sections after final validation. If requested sections are already owned, preserve them and return a structured conflict; a candidate may remain a draft for review.
- Add explicit replacement intent plus the expected active timetable/revision for each affected section. Never infer replacement from rerunning the solver. The UI must identify the exact section coverage being replaced before submitting it.
- A solver `FEASIBLE`/`OPTIMAL` result is distinct from publication success. Return explicit publication state. Proposed policy: partial results remain clearly labeled drafts by default; explicit partial publication, if retained, must be separately requested and must never masquerade as complete or implicitly replace confirmed coverage.

**Transaction protocol**

1. Briefly acquire a database-backed scheduling lock to read a consistent input snapshot, scope ownership, revision, and configuration. Release it before solving; do not hold a write transaction through CP-SAT execution.
2. Solve the immutable input outside the publication transaction.
3. Begin a fresh short publication transaction and reacquire the same lock. Reload affected academic data, active ownership, allocation mode, and external commitments from the database, avoiding stale ORM identity-map values.
4. Verify replacement preconditions and input/configuration fingerprints. Changed scheduling inputs require regeneration. If only unrelated publication state changed, reevaluate the candidate against fresh commitments and publish only if it still passes every check.
5. Validate exact candidate membership, the active schedules being retained, all cross-scope resources, and combined faculty workload. Validate surviving sections of partly replaced joint timetables using their own expected membership.
6. Persist candidate entries/context, transfer only authorized ownership, update compatibility flags/revision and publication audit event, then commit atomically. Rollback on any failure preserves all previous ownership and entries. Separately persisted run diagnostics may remain, clearly marked unpublished.

For P0, prefer one coarse database scheduling mutex/revision row over several resource locks. PostgreSQL can lock this singleton row transactionally; SQLite must acquire its write reservation at transaction start (for example through a tested `BEGIN IMMEDIATE` integration). An in-process Python lock is insufficient across workers. Seed the singleton during migration. Handle contention with a bounded timeout and a retryable response. All scheduling-relevant CRUD and manual edits use the same coordinator, including writes affecting more than one term. Finer locks can wait until correctness is established.

**Grid consistency**

P0 compares indexed slots, not arbitrary real-time intervals. Require a compatible canonical grid for simultaneously active publications in a term, including period meaning and breaks; default to exact grid equality. A grid change requires explicit replacement of all affected active coverage. Legacy mixed configurations remain visible in separate view groups but block unsafe new publication until reconciled. Supporting independently timed overlapping grids would require a different interval model and is outside this P0.

### 4. Files expected to change

All files above; new `backend/services/publication_service.py` and `backend/services/scheduling_transaction.py`; the P0.3 guard; frontend `timetableApi.ts`, types, `GeneratorPage.tsx`, and relevant view/editor consumers; new publication/concurrency/migration tests; additive Alembic revisions.

### 5. Database migration requirements

Add coverage, active ownership, scheduling revision/mutex, and publication-event tables. Store immutable scope/input-context metadata for new runs/timetables; exact placement of JSON context should be finalized with the identity revision to avoid duplicate snapshots.

Backfill existing published ownership from verified legacy term/year scope and assignment membership. Compare with stored validation evidence and report ambiguity. If existing publications overlap or scope cannot be established, stop for review; do not choose the newest automatically. Preserve old table rows and IDs. Constraints must make duplicate ownership impossible. Historical timetables and their coverage remain available after replacement.

### 6. Dependencies

Requires P0.1 stable identity/validation, P0.2 migrations, and P0.5 external workload accounting. P0.3 must adopt the coordinator before concurrency safety is complete. P0.6 and analytics must use registry-filtered entries and proper configuration metadata.

### 7. Regression risks

Automatic replacement behavior intentionally changes to explicit replacement. Partial replacement of a joint timetable is unsafe if even one reader still uses only `is_published`. Locking after validation rather than before final reload would preserve the race. SQLite and PostgreSQL have different transaction behavior and need independent integration tests. Out-of-band SQL writers remain outside application validation; operational access must not bypass the publication protocol.

### 8. Tests to add

Test whole-term→branch, branch→whole-term, department/year coverage, identical scope, and disjoint scope. Test replacement of A while B remains byte-for-byte unchanged in a joint A+B timetable. Test preservation on solve failure, invalid candidate, stale replacement revision, lock timeout, and injected failure between ownership updates and commit. Use separate connections/processes and synchronization barriers for simultaneous conflicting publications, publication-versus-edit, and publication-versus-academic-change; never rely on sleeps alone. Test disjoint candidates that remain valid after revalidation. Test multiple terms, draft exclusion, mixed-grid rejection, and explicit partial-publication behavior. Run the protocol against file-backed SQLite and disposable PostgreSQL.

### 9. Acceptance criteria

At most one active timetable owns each term/section. No conflicting publication can commit through a supported application path. Previously confirmed sections remain unchanged unless explicitly replaced. Atomic rollback preserves all prior ownership. Joint generation still publishes a valid joint timetable. Section ownership supports future sequential generation without a schema redesign.

### 10. Estimated complexity

**Very high: approximately 5–7 days**, including migration, all-reader conversion, and deterministic concurrency testing. This is the main integration risk in P0.

## 7. P0.5 — External Faculty Workload Constraints

### 1. Confirmed root cause

`load_external_commitments()` retains occupied slots but loses explicit teaching-load context and reads only one effective faculty ID. `load_optimizer_inputs()` merges faculty teaching blocks into `FacultyAvailability.unavailable_slots`. `HardConstraintBuilder.add_hard_faculty_workload_constraints()` then caps only the new session variables. The validator likewise totals only the supplied local schedule. Existing external teaching therefore prevents direct overlap but is not added to maximum daily/weekly teaching loads.

The optimizer already supports `faculty_ids`/`co_faculty_ids`; application ORM models do not persist teams. This is a confirmed integration limitation, not evidence that existing single-faculty rows contain recoverable hidden co-teachers.

### 2. Existing files and functions

`backend/adapter.py`: external commitment and input loaders; `optimizer/models.py`; `optimizer/hard_constraints.py`: faculty non-overlap and workload constraints; `optimizer/validator.py`; `optimizer/preprocessor.py`; `optimizer/engine.py`; `optimizer/baseline_greedy.py`; `optimizer/diagnostics.py`; `optimizer/evaluator.py`; generator/editor/academic-protection callers.

### 3. Proposed technical solution

- Introduce an explicit external teaching commitment structure with origin timetable/entry/session, term, section, day, occupied periods, and all participating faculty. Derive faculty/lab occupancy and per-faculty daily/weekly loads from these records.
- Keep ordinary unavailability separate. Do not count meetings/unavailable periods as teaching load. Deduplicate the same commitment by identity, but do not collapse two genuinely overlapping classes into a set and thereby hide a conflict.
- Load only registry-active entries in the same term. Exclude precisely the entries/sections being replaced, not an entire academic year or a whole multi-section timetable. All retained sections remain external commitments.
- Enforce `external_daily[f,d] + new_daily[f,d] <= max_daily[f]` and `external_weekly[f] + new_weekly[f] <= max_weekly[f]`, when limits exist. Enforce them even when a faculty member receives no new sessions.
- Define genuine free periods as configured non-break periods minus the union of ordinary unavailability, external teaching, and candidate teaching. Enforce the current minimum-free policy on days with teaching, including external-only teaching days; preserve current no-teaching-day semantics. Do not double-subtract overlapping unavailability and teaching.
- Recompute these independently in the validator and use them in manual edits, academic guards, diagnostics, and final publication. Update greedy baseline constraints so comparisons remain meaningful.
- Enumerate each co-teaching participant once per period. Honor no-faculty reservations. For existing application rows, use the persisted selected faculty with the legacy pinned fallback.
- Do not build the full P2 co-teaching database/UI integration here. Accept complete teams through the optimizer's supported interface and add explicit protection against silently persisting a multi-faculty schedule into a single-faculty-only representation. Full team persistence remains a future integration dependency.
- Carry the existing optional lab mode through all validation calls. No physical lab occupancy/capacity is required in SVCE mode; practical duration and all non-room hard constraints still apply.
- Keep subject-distribution preference local to section/subject. Do not add a global subject occupancy constraint or subject lock.

### 4. Files expected to change

Files/functions above, shared commitment helpers (new module if useful), P0.3/P0.4 services, optimizer/architecture/diagnostic tests, and new external-workload tests. Correct participant enumeration in the evaluator where required for consistent co-teacher workload reporting; avoid unrelated objective redesign.

### 5. Database migration requirements

No separate faculty-load counters are needed: derive loads from authoritative active entries. Consume P0.4 ownership metadata and P0.1 configuration mode. No co-teaching team-table migration is included in P0; unsupported lossy application persistence must fail explicitly.

### 6. Dependencies

P0.1 ensures valid session data. P0.4 establishes precise active/replacement membership, though pure optimizer workload changes can be developed first. P0.3 must use the same external context.

### 7. Regression risks

Double-counting current entries as external; omitting retained sections of an old joint schedule; mixing terms; interpreting all unavailable slots as taught periods; accidentally forcing global subject non-overlap; and changing no-teaching-day free-period semantics. Existing already-overloaded commitments must be reported rather than silently accepted or modified.

### 8. Tests to add

Cover external daily/weekly loads exactly at and above limits, limits exceeded only by the new section, external-only overload, last genuine free period, break exclusion, overlap between unavailable and externally taught periods, duplicate commitment input, and term isolation. Test co-teacher consumption/clashes for every participant and no-faculty reservations. Test same subject/same time/different sections/different faculty as **valid**, and same faculty/same time as **invalid**. Test precise replacement exclusions, greedy/validator agreement, and SVCE practicals without labs.

### 9. Acceptance criteria

Both optimizer and independent validator reject aggregate faculty overload and overlap across active sections. Free periods represent actual free teaching slots. Different faculty can teach the same subject concurrently in different sections. Supported co-teaching accounts for every participant; unsupported persistence never silently drops participants. Joint generation and optional lab allocation remain functional.

### 10. Estimated complexity

**High: approximately 3–4 days**, including diagnostics/baseline integration and tests.

## 8. P0.6 — Configurable Timetable Rendering

### 1. Confirmed root cause

[frontend/src/components/timetable/TimetableGrid.tsx](frontend/src/components/timetable/TimetableGrid.tsx) hardcodes five days, periods `0..6`, and break `3`. It uses the displayed row index as the day ID and constructs clock labels by appending unnormalized minute arithmetic. [ManualEditorPage.tsx](frontend/src/pages/ManualEditorPage.tsx) separately hardcodes weekdays and period choices. [GeneratorPage.tsx](frontend/src/pages/GeneratorPage.tsx) always submits the same grid.

`TimetableViewResponse` returns cells without their persisted run configuration. Thus the frontend cannot reliably render a non-default schedule. The editor also requests a section timetable without selecting a term. These are confirmed limitations; new configurations can make sessions invisible or place them under misleading headings.

### 2. Existing files and functions

`TimetableGrid.tsx`, `ManualEditorPage.tsx`, `TimetableViewerPage.tsx`, `GeneratorPage.tsx`, `frontend/src/types/index.ts`, `frontend/src/api/timetableApi.ts`; `backend/schemas.py`: `TimeGridSchema`, `TimetableViewResponse`, `TimetableEntryUpdate`; `TimetableService` view methods; adapter configuration loading. Review academic availability selectors for the same calendar assumptions.

### 3. Proposed technical solution

- Return timetable ID, term, active section scope, persisted grid, partial/publication status, and allocation mode with each schedule group. Read these from that timetable's run/configuration, never from the latest unrelated run or current UI defaults.
- For aggregated faculty/department views, group legacy schedules by term and grid. Compatible groups can share a grid; incompatible ones must render separately with clear labels. Retain a compatibility cells field during coordinated rollout if needed, but prevent a consumer from silently merging incompatible grids.
- Pass configuration into `TimetableGrid`. Iterate actual day IDs, map `0..6` to names, and create columns from the configured period count. Support Monday–Saturday, Monday–Friday, and non-contiguous combinations such as `[0,2,5]`. Render every configured break, including zero or multiple breaks.
- Generate manual-editor day and start-period choices from the selected timetable's configuration and entry duration. Exclude starts that cross breaks or the end of day. The server remains authoritative. Replace the fixed `start_period <= 10` schema limit with configuration-aware validation.
- Add term selection to the editor and use returned timetable/version identity for edits. Reset stale selections and cancel/ignore outdated fetch responses when the selected term/entity changes.
- Add compact grid controls within the existing generator settings styling so a six-day/configurable schedule can actually be requested. Keep legacy defaults for existing generic behavior. Expose or carry explicit SVCE lab-allocation-off configuration without redesigning the interface.
- The database currently stores period indices, not authoritative clock times. Remove invented clock labels. Add optional validated period start/end metadata in existing configuration JSON; when absent, display only `Period N` and break labels. If clock times are calculated from a configured start/duration, use minutes since midnight and normalize hours/minutes; do not assume SVCE timings from the current misleading labels.
- Validate explicit clock metadata for range, ordering, and overlap. Preserve the distinction between a period count and actual hours; use “periods” for practical duration when clock durations are unknown.
- Preserve colors, typography, navigation, cards, batch stacking, and overall layout. Allow horizontal scrolling for wider grids. Render multi-period practicals across all occupied periods as today.
- Never silently drop malformed historical cells. If an entry is outside its recorded grid or lies on a break, show an explicit data-error panel with those entries for review rather than hiding them or making them look valid.

### 4. Files expected to change

Files listed above; a shared frontend time/grid utility; generator and academic-availability controls where required; API response tests and frontend component/integration tests. `frontend/package.json` and lockfile would change only to add a focused test runner if needed: there is currently no frontend test script. Such changes require implementation approval, not this planning pass.

### 5. Database migration requirements

Grid data already exists in `ConstraintConfigurationModel.time_grid_json`. No structural migration is required for configuration transport, optional timing metadata, or allocation mode. Legacy JSON is read with explicit backward-compatible defaults for mode only; never replace a missing/corrupt grid with guessed valid scheduling data. Backfill timing only from verified source data, not fabricated clock labels.

### 6. Dependencies

P0.1 preserves identities and validates grid inputs. P0.4 supplies active grouped scopes and ensures grid compatibility for new publications. Backend/frontend response contracts must ship together.

### 7. Regression risks

Using array position instead of day ID; hiding Friday/Saturday or late periods; hardcoded break styles remaining in the editor; showing schedules from different terms together; changing API types without all consumers; representing periods as hours; and stale responses replacing the selected timetable.

### 8. Tests to add

Component tests for five-day and six-day grids, `[0,2,5]`, different period counts including more than eleven, breaks at different positions, multiple/no breaks, parallel batches, and long practical blocks. Verify every returned valid entry appears at every occupied coordinate. Test grouped incompatible legacy grids and invalid-entry visibility. Test clock formatting across hour boundaries, missing timings, and invalid timings. Test generator payload, editor choices/term selection, backend response configuration provenance, and browser generation→view→edit flow with Monday–Saturday data. Run production build and lint and inspect responsive layouts without changing design.

### 9. Acceptance criteria

Every valid scheduled session is visible under the correct configured day/period. Saturday and non-contiguous days work. No invalid clock strings appear. Breaks and edit choices match the persisted timetable configuration. Existing visual design and joint/parallel-batch views are preserved. SVCE practicals remain visible and constrained without requiring physical lab rooms.

### 10. Estimated complexity

**Medium–high: approximately 2–3 days**, including response-contract changes and focused frontend tests.

## 9. Cross-subphase regression and release gates

| Gate | Required evidence |
|---|---|
| Validator | Exact identity/membership, field integrity, both completeness modes, all resource/workload checks |
| Database | Foreign keys on every application connection; correct migration target; disposable tests; schema/data integrity |
| Published data | Conflicting academic writes/edits return 409 and leave active entries unchanged |
| Concurrency | Independent-process races cannot commit conflicting publication or invalidate a confirmed schedule |
| Replacement | Explicit authorized coverage changes only; retained sections of joint timetables remain intact |
| Faculty | Aggregate daily/weekly/free-period rules include external commitments and all supported participants |
| Subject semantics | Same subject can run concurrently with different faculty in different sections |
| SVCE | Physical rooms optional; practical continuity, duration, breaks, faculty and section constraints retained |
| UI | Actual five-/six-day/non-contiguous grids; all sessions visible; accurate editor configuration |
| Recovery | Migration and restore rehearsed on copies; prior version remains recoverable |

Retain and run the existing optimizer, database, API, Phase B/C/D, and P1 tests. Update expectations only for deliberate contract changes such as explicit replacement; do not weaken constraints or remove meaningful assertions. Add fresh-database and upgrade-from-current-revision test paths because `Base.metadata.create_all()` alone does not test migrations.

Recheck joint synthetic generation and SVCE CSE-A and CSE-A..G inputs with fixed seeds and documented time budgets. Use temporary output locations; `experiments/run_svce_validation.py` currently writes result files and its validation database, so do not run it against canonical artifacts casually. If a time-limited run returns UNKNOWN, report it separately from invalidity or infeasibility. Independently validate saved reference schedules without treating their old reports as proof. Do not alter hard constraints to obtain a passing result.

Test concurrency using real file-backed SQLite and PostgreSQL, not one shared in-memory connection. A PostgreSQL test unavailable locally must be disclosed as an outstanding acceptance gate, not reported passed. No production migration or implementation is part of this roadmap delivery.

## 10. Safe backup, migration, and rollback procedure

These actions are proposed for the approved implementation/rollout, not executed now.

1. Identify the actual configured database and all writers. Record the current app checkpoint, schema revision, table counts, published ownership/entries, and configuration snapshots. Redact credentials from logs.
2. Before schema changes, stop or place all application writers in maintenance mode. Preserve the current confirmed timetable. Do not rerun `backend.seed` or use `drop_all` as preparation.
3. Create a timestamped SQLite backup through the SQLite backup API, or copy only after all connections are closed and any WAL state is handled correctly. Copying only a busy main `.db` file can miss committed WAL content. For PostgreSQL, use a consistent database-native backup and restore it to a separate disposable database.
4. Store backups outside Git and outside test cleanup paths. Record a checksum and schema manifest. Validate the backup using integrity/FK checks and a restore rehearsal; a file existing is not sufficient evidence of recoverability.
5. Run migration preflight on the restored copy: original IDs and references, duplicate business keys, expected-session reconstruction, partial identity ambiguity, overlapping publication coverage, grid consistency, and stored-vs-reconstructed scope.
6. Stop on ambiguous identity/ownership or invalid data. Produce a concrete remediation proposal for review. Do not auto-delete the duplicate math assignment or select a winning publication based only on timestamps.
7. Rehearse additive upgrade and validate row counts, entry coordinates/resources, historical records, active ownership, and the saved confirmed timetable. Test the existing migration chain with SQLite foreign keys and on PostgreSQL before release.
8. Deploy mutually compatible backend/frontend changes and apply the tested migrations under maintenance. Perform read-only verification before accepting new scheduling writes.
9. If validation fails, keep writers stopped. Restore the matched database backup and application checkpoint, verify them together, then reopen access. Prefer restore over a destructive downgrade that discards identity/scope metadata.
10. If new writes have been accepted after deployment, do not blindly restore the old snapshot. Preserve a fresh backup, assess the intervening changes/audit events, and use a reviewed recovery or forward-fix procedure. Document any data-loss interval explicitly.

Configuration-only changes also need rollback planning: returning to the old app with new active-section ownership semantics can reintroduce invalid reads. App rollback alone is safe only while the prior representation remains compatible; otherwise restore the matched database checkpoint under maintenance.

## 11. Safe Git initialization and checkpoint strategy

No `git init`, ignore-file creation, staging, or commits are performed during this planning task.

After approval:

1. Confirm the workspace root and absence of an existing/parent repository again. Inventory files before initialization. Keep the live database backup separate from version control.
2. Create a reviewed `.gitignore` before staging. Exclude virtual environments, `node_modules`, frontend build output, Python caches, pytest caches, environment secrets, live/test/experiment database files and SQLite WAL/SHM files, backups, logs, and transient results. Do not automatically exclude all research JSON: review curated input datasets and benchmark metadata individually for reproducibility and sensitive content.
3. Initialize a local repository on `main`; do not add a remote or push. Confirm local author identity through existing configuration or obtain it before the first commit; do not invent an identity or change global Git settings.
4. Stage an explicit reviewed allowlist of source, migrations, frontend package/lock/config files, tests, relevant documentation/datasets, and this plan. Avoid an initial blind `git add .`. Inspect staged paths, diff, and secret-bearing configuration before committing.
5. Create a baseline commit/tag such as `baseline/pre-p0`; record the separately stored database backup checksum and schema revision in a redacted rollout record, not in the repository as a database binary.
6. Work on `phase-p0-correctness`. Use small reviewable commits following the dependency order: test safety/configuration; identity/validator; external workloads; publication coordinator/ownership; academic protection; configurable rendering; integration and rollout evidence.
7. Tag only tested milestones. Before each schema migration checkpoint, take a corresponding database backup and record which app revision/schema it matches. Git does not back up database contents.
8. Prefer revert commits for code rollback and the tested restore procedure for data rollback. Do not use `git reset --hard` or `git clean -fd` to recover a live workspace containing untracked databases/artifacts.

## 12. Effort, review points, and approval boundary

| Subphase | Complexity | Indicative effort |
|---|---|---:|
| P0.1 | High | 3–4 days |
| P0.2 | Medium–high | 2–3 days |
| P0.3 | High | 3–4 days |
| P0.4 | Very high | 5–7 days |
| P0.5 | High | 3–4 days |
| P0.6 | Medium–high | 2–3 days |

Allow roughly **18–25 focused engineering days**, plus **2–3 days for integrated migration/concurrency/UI acceptance**, for one implementer. These are planning estimates, not commitments; ambiguous historical records, PostgreSQL availability, and transaction integration can extend them. Shared work may reduce overlap between estimates.

Review the following concrete design choices before implementation: explicit replacement semantics; active section ownership with retained joint-schedule sections; partial schedules remaining drafts by default; canonical grid compatibility within a term; and strict rejection of unsupported lossy co-teaching persistence. They are proposed safeguards, not changes already made.

P0 is complete only when all six acceptance gates and the joint-generation/recovery regressions pass, with remaining limitations stated explicitly. No authentication project, full P2 team-management UI, sequential-generation orchestration, export system, or broad solver-performance redesign is included.

**Implementation remains blocked on the user's explicit approval. This document does not authorize source changes, Git initialization, migrations, reseeding, database cleanup, or Phase P2 work.**
