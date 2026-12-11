# AI-Based Academic Timetable and Resource Optimization System

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST_API-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![OR-Tools](https://img.shields.io/badge/Google_OR--Tools-CP--SAT-4285F4)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-ORM-D71F00)

A full-stack academic scheduling application designed for B.Tech colleges. It uses constraint programming to generate and manage timetables across departments, academic years and sections while accounting for shared faculty, teaching workloads, practical sessions and existing confirmed schedules.

**Project status:** Active final-year B.Tech project under development. Core scheduling, academic management, term configuration and draft-confirmation workflows are implemented; further optimization and end-to-end verification are in progress.

## Overview

Preparing academic timetables manually becomes increasingly difficult as the number of sections, subjects and faculty members grows. Faculty may teach multiple subjects across different departments, practical classes require consecutive periods, and already confirmed timetables must remain consistent when new sections are scheduled.

This system models academic scheduling as a constraint optimization problem using **Google OR-Tools CP-SAT**. The optimizer searches for feasible assignments of sessions to time slots and eligible faculty, while an independent validator checks the resulting schedule.

The AI component is a constraint-based optimization engine, not a generative AI or LLM service. No paid AI API is required for core timetable generation.

## Key Features

| Module | Capabilities |
| --- | --- |
| Dashboard | Term-specific section counts, confirmation progress, faculty workload summaries and generation history |
| Academic management | Departments, academic years, sections, fixed classrooms, subjects, faculty and subject eligibility |
| Curriculum management | Branch/year/semester-specific curriculum records, editable weekly subject requirements and curriculum application to sections |
| Academic settings | Configurable working days, teaching periods, operating hours, lunch breaks and reserved activity-period budgets |
| Timetable generation | Individual-section and combined generation, configurable optimization preferences and best-effort partial scheduling |
| Review and confirmation | Draft review, section-wise completion summaries, explicit publication and protected replacement of confirmed schedules |
| Faculty management | Cross-department teaching eligibility, daily free-period requirements and cumulative weekly workload limits |
| Timetable viewer and editor | Section, faculty and department views, plus manual session movement with conflict revalidation |
| Reports and exports | Optimization-run metrics, workload analytics, greedy-baseline comparisons and export endpoints for CSV, Excel and PDF |

Physical laboratory allocation and other extended scheduling features exist in the codebase but are not the focus of the current B.Tech scheduling workflow.

## Application Workflow

1. **Configure academics:** Register departments, academic years, sections and permanent classrooms.
2. **Define curricula:** Add theory and practical subjects, weekly period requirements and practical block durations.
3. **Manage faculty:** Register teaching staff, subject eligibility and workload limits.
4. **Configure the term:** Set working days, college hours, teaching periods, lunch and activity-period capacity.
5. **Generate:** Choose an individual section or all sections in an academic-year scope.
6. **Review:** Inspect scheduled and unscheduled requirements, validation results and affected confirmed sections.
7. **Confirm:** Publish the candidate timetable through explicit confirmation and replacement checks.
8. **Manage:** View, edit, analyze or export schedules using the available application workflows.

## Scheduling Approach

The system separates mandatory scheduling rules from optional timetable-quality preferences.

### Hard constraints

- Prevent overlapping teaching commitments for the same faculty member across branches, years and sections.
- Prevent conflicting sessions for the same section.
- Respect faculty eligibility, fixed classrooms and teaching-period boundaries.
- Account for previously confirmed teaching commitments in daily and weekly workload limits.
- Enforce minimum daily free periods and preserve consecutive practical blocks.
- Protect unaffected confirmed schedules during timetable replacement.

### Soft objectives

The optimization engine supports configurable preferences for reducing idle gaps, distributing teaching workload across days, improving subject distribution and other timetable-quality criteria.

The current best-effort mode can return a valid partial schedule when complete scheduling is not achieved. A feasible solution is not necessarily a proven optimum, and some unschedulable inputs can still require configuration corrections. Strict coverage-first optimization and semester-long automatic faculty consistency are development goals.

## System Architecture

```mermaid
flowchart LR
    UI["React / TypeScript frontend"] --> API["FastAPI REST API"]
    API --> SVC["Academic and timetable services"]
    SVC --> DB[("SQLite / PostgreSQL")]
    SVC --> AD["Scheduling data adapter"]
    AD --> OPT["OR-Tools CP-SAT optimizer"]
    OPT --> VAL["Independent validator"]
    VAL --> SVC
    SVC --> API
```

The backend translates academic records into schedulable sessions, constructs the optimization model, extracts candidate solutions and validates them before persistence. Confirmation and replacement are handled separately from draft generation in the primary UI workflow.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| UI and visualization | Lucide icons, Recharts, React Router, Axios |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Optimization | Google OR-Tools CP-SAT |
| Database | SQLite for local development; PostgreSQL configuration supported |
| Persistence | SQLAlchemy ORM, Alembic migrations |
| Testing | pytest |
| Export | CSV, openpyxl (Excel), PDF export service |

PostgreSQL deployment and production readiness require additional environment-specific verification.

## Repository Structure

```text
.
├── backend/
│   ├── api/v1/          # Versioned REST endpoints
│   ├── services/        # Academic, generation and timetable logic
│   ├── adapter.py       # Database-to-optimizer translation
│   ├── models.py        # SQLAlchemy models
│   ├── schemas.py       # API request and response schemas
│   ├── config.py        # Application configuration
│   ├── database.py      # Database connection and sessions
│   ├── seed.py          # Optional synthetic development data
│   └── main.py          # FastAPI entry point
├── optimizer/
│   ├── engine.py        # CP-SAT solving
│   ├── models.py        # Scheduling domain models
│   ├── preprocessor.py  # Session preparation
│   ├── hard_constraints.py
│   ├── soft_constraints.py
│   ├── workload.py
│   └── validator.py
├── frontend/
│   └── src/             # React pages, components and API clients
├── tests/               # Unit and integration regression tests
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11 recommended (Python 3.10+).
- A Node.js release compatible with the Vite version in `frontend/package.json`, and npm.
- Git.
- SQLite for local development, or an explicitly configured PostgreSQL instance.

### 1. Clone the repository

```bash
git clone https://github.com/Sathwik797/AI-Based-Academic-TimeTable-and-Resource-Optimization-System.git
cd AI-Based-Academic-TimeTable-and-Resource-Optimization-System
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

### 2. Install backend dependencies

The current repository does not include a root `requirements.txt`. Install the backend dependencies directly:

```bash
python -m pip install ortools fastapi uvicorn sqlalchemy alembic pydantic pytest PyJWT openpyxl httpx
```

For PostgreSQL connectivity, additionally install `psycopg2-binary`. Dependency versions and clean-environment installation should be verified before deployment.

### 3. Configure the database

By default, the application uses `academic_timetable.db` in the project root. The application and Alembic use the same database URL resolver.

For a separate local development database, set the process environment variable:

```powershell
# Windows PowerShell
$env:DATABASE_URL = "sqlite:///./academic_timetable_dev.db"
```

```bash
# macOS / Linux
export DATABASE_URL="sqlite:///./academic_timetable_dev.db"
```

An optional PostgreSQL connection URL has the following format:

```text
postgresql://USERNAME:PASSWORD@localhost:5432/academic_timetable
```

Environment variables must be supplied to the running process; the application does not automatically load a `.env` file. Keep credentials and local databases out of version control.

For a fresh development database, apply the migrations:

```bash
python -m alembic upgrade head
```

**Database safety:** Back up and verify restoration of existing databases before upgrading them. Keep writers stopped during migration. The historical SQLite table-rebuild migration has a dedicated opt-in for a verified disposable copy:

```powershell
$env:DATABASE_URL = "sqlite:///C:/absolute/path/to/disposable-copy.sqlite3"
python -m alembic -x sqlite_batch_rebuild=1 upgrade head
```

This migration-only option temporarily disables foreign-key enforcement on its dedicated connection and performs integrity checks. Application SQLite connections enable foreign-key enforcement. Do not use the opt-in casually on a populated database or use seeding as a recovery mechanism.

### 4. Optional demonstration data

```bash
python -m backend.seed
```

Run this only against an empty, migrated development database. The seed script refuses non-empty databases and does not reset existing data. Synthetic records are intended for development and demonstrations, not official institutional curricula.

### 5. Start the backend

From the project root, with the environment activated and the intended database configured:

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

### 6. Start the frontend

In a separate terminal:

```bash
cd frontend
npm install
npm run dev
```

| Service | Local URL |
| --- | --- |
| Web application | http://localhost:5173 |
| Backend | http://localhost:8000 |
| Swagger API documentation | http://localhost:8000/docs |
| ReDoc documentation | http://localhost:8000/redoc |

The frontend communicates with the versioned REST API under `/api/v1`.

## API Reference

The following are selected endpoints. Swagger provides the full request and response schemas.

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/v1/academic/departments` | List academic departments |
| GET | `/api/v1/academic/sections` | List sections and fixed classrooms |
| GET | `/api/v1/academic/faculty` | List faculty members |
| GET | `/api/v1/academic/subjects` | List subject records |
| GET | `/api/v1/academic/curricula` | List curriculum records |
| GET / PUT | `/api/v1/academic/term-settings` | Read or update term-level settings |
| POST | `/api/v1/timetable/generate` | Generate a candidate timetable |
| GET | `/api/v1/timetable/{timetable_id}/review-summary` | Review section-wise generation results |
| POST | `/api/v1/timetable/{timetable_id}/publish` | Confirm a timetable |
| GET | `/api/v1/timetable/section/{section_id}` | Retrieve a section timetable |
| GET | `/api/v1/timetable/faculty/{faculty_id}` | Retrieve a faculty timetable |
| GET | `/api/v1/timetable/department/{department_id}` | Retrieve department schedules |
| GET | `/api/v1/timetable/dashboard/summary` | Retrieve dashboard statistics |
| GET | `/api/v1/timetable/runs` | Retrieve optimization-run history |

## Testing and Verification

Use isolated test databases. For routine development, run only the tests affected by the change:

```bash
python -m pytest tests/test_phase_1a_workload.py tests/test_phase_1b_publication.py -q
python -m pytest tests/test_academic_settings.py tests/test_dashboard_summary.py tests/test_timetable_review_summary.py -q
```

Frontend compilation:

```bash
cd frontend
npm run build
```

The complete suite (`python -m pytest`) is intended for planned integration verification, not every small change. Optional PostgreSQL tests require `P0_TEST_POSTGRES_URL` pointing to an empty, disposable database.

The repository also includes a CP-SAT versus greedy-baseline benchmarking workflow. Benchmark results depend on dataset size, solver settings and available computing resources.

## Current Development Roadmap

The following items remain under development or require further integration and validation:

- Consistent automatic faculty assignment throughout a semester, including explicit theory–practical subject relationships.
- Strict shared curriculum enforcement across all sections in an academic combination.
- Coverage-first partial scheduling and improved infeasibility diagnostics.
- Fixed activity scheduling and curriculum-aware weekly period recommendations.
- Refined timetable viewer, manual swaps, conflict-aware alternative slot suggestions and analytics.
- Broader institutional dataset testing, complete export verification and production security hardening.

The application is a research and academic project, not a claim of production-ready scheduling at arbitrary college scale. Authentication configuration exists in the backend but is disabled by default for development; configure security, permissions and deployment settings before exposing the service publicly.

## Project Purpose

This project demonstrates the application of artificial intelligence through constraint programming, full-stack software engineering and relational data management to a practical academic scheduling problem. Its goal is to reduce manual timetable preparation effort while improving schedule consistency, faculty utilization and administrator usability.
