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
Configure `DATABASE_URL` in your environment or `.env` file:
```bash
# PostgreSQL production/staging:
DATABASE_URL=postgresql://postgres:your_password@localhost:5432/academic_timetable

# Default fallback (SQLite local development):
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

