# AI-Based Academic Timetable and Resource Optimization System
Backend REST API & Constraint Optimization Engine

---

## 1. Overview
This project provides a full-stack, AI-based conflict-free timetable scheduler for colleges.
- **Core Optimization Engine**: Google OR-Tools CP-SAT (Constraint Programming – Satisfiability).
- **Backend**: FastAPI (Python 3.11).
- **Database**: PostgreSQL (Production) / SQLite (Local / Automated Testing) with SQLAlchemy ORM and Alembic migrations.

---

## 2. Prerequisites
- Python 3.10+
- `pip install -r requirements.txt` (or install `ortools`, `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pydantic`, `pytest`, `psycopg2-binary`)

---

## 3. Database Configuration & Migrations

### Environment Variables
Configure `DATABASE_URL` in the process environment (the application does not automatically load `.env` files):
```bash
# PostgreSQL production/staging:
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/academic_timetable

# SQLite local development (relative paths resolve from the project root):
DATABASE_URL=sqlite:///./academic_timetable.db
```

### Running Alembic Migrations
```bash
alembic upgrade head
```

### Seeding Initial Synthetic College Data
```bash
python -m backend.seed
```
This seeds 2 Departments (CSE, ECE), 4 Sections with fixed classrooms, 8 Faculty members (with cross-department assignments), 2 Shared Laboratories, and 64 course sessions.

Seeding requires an empty database with an existing migrated schema. It refuses a non-empty database and never drops tables or resets data. Do not seed the supplied populated database.

### Database safety and migrations

The application and Alembic both use `backend.config.resolve_database_url`. With no environment override, the database is `academic_timetable.db` in the project root, regardless of the working directory. Every application SQLite connection enables foreign-key enforcement.

Back up the database with SQLite's backup API and verify restoration before migrating existing data. Keep writers stopped during schema changes. The existing Phase B migration rebuilds referenced SQLite tables; on a verified backup copy, its migration-only opt-in is:

```powershell
$env:DATABASE_URL = "sqlite:///C:/absolute/path/to/disposable-copy.sqlite3"
python -m alembic -x sqlite_batch_rebuild=1 upgrade head
```

This opt-in temporarily disables foreign keys only on the dedicated migration connection. Integrity is checked before and after migration; failed migration changes roll back and enforcement is restored. It does not change application connections. No live migration is part of the P0.2 implementation. Restore the matched database backup and code checkpoint together if rollout verification fails; never use the seed script for recovery.

---

## 4. Running the Backend & Frontend Together

### Terminal 1: Start FastAPI REST Backend
```bash
uvicorn backend.main:app --reload --port 8000
```
- **Backend API Root**: `http://localhost:8000/`
- **Swagger Interactive API Documentation**: `http://localhost:8000/docs`
- **ReDoc Documentation**: `http://localhost:8000/redoc`

### Terminal 2: Start React + Tailwind Frontend
```bash
cd frontend
npm run dev
```
- **Web Application UI**: `http://localhost:5173/`
- Connects automatically to `http://localhost:8000/api/v1` via Axios.

---

## 5. API Endpoints (`/api/v1`)

### Academic Data CRUD (`/api/v1/academic`)
- `GET /api/v1/academic/departments`: List departments.
- `POST /api/v1/academic/departments`: Create department.
- `GET /api/v1/academic/sections`: List sections (with fixed classrooms).
- `GET /api/v1/academic/faculty`: List college-wide faculty.
- `GET /api/v1/academic/laboratories`: List shared laboratories.
- `GET /api/v1/academic/course-assignments`: List academic course assignments.

### Timetable Generation & Query (`/api/v1/timetable`)
- `POST /api/v1/timetable/generate`: Trigger Google OR-Tools CP-SAT generation.
  - Automatically loads DB state, optimizes within bounds, validates via independent validator, and publishes conflict-free timetable.
- `GET /api/v1/timetable/section/{section_id}`: Section-wise timetable grid.
- `GET /api/v1/timetable/faculty/{faculty_id}`: Faculty-wise timetable grid.
- `GET /api/v1/timetable/laboratory/{lab_id}`: Laboratory-wise timetable grid.
- `GET /api/v1/timetable/department/{dept_id}`: Department-wide aggregated view.
- `GET /api/v1/timetable/runs`: Optimization run history and solver metrics.

### Manual Timetable Editing with Conflict Revalidation (`/api/v1/timetable/entries`)
- `PUT /api/v1/timetable/entries/{entry_id}`: Move session to another day or period.
  - **Strict Revalidation**: Any edit that causes a faculty clash, section double-booking, or lab overlap is immediately rejected with **HTTP 409 Conflict** and detailed error diagnostics.

---

## 6. Running Benchmarks & Tests

### Run Automated Unit & API Integration Tests
```bash
python -m pytest -v
```
The shared test fixtures redirect application connections before imports and use owned temporary databases. They do not delete the existing `test_*.db` files or use the live database. Optional PostgreSQL migration/constraint testing requires `P0_TEST_POSTGRES_URL` pointing to an **empty disposable database**; without it, that test is skipped explicitly. That opt-in test leaves its created schema for inspection and never resets an existing database.
All 20 tests verify:
- H1–H13 hard constraints
- CP-SAT optimal solving
- Database relational constraints
- API CRUD endpoints
- Timetable generation & view queries
- Manual edit conflict rejection

### Run CP-SAT vs. Greedy Baseline Benchmark
```bash
python benchmark.py
```
Outputs precision timing and raw vs. weighted soft-constraint penalty breakdowns.
