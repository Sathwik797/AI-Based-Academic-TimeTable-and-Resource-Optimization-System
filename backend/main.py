"""
FastAPI application entrypoint for the AI-Based Academic Timetable System.
Includes OpenAPI/Swagger docs, CORS middleware, centralized exception handling,
and API versioning at /api/v1/.
"""
from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.api.v1.router import api_v1_router
from backend.config import settings
from backend.database import get_db

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend REST API for constraint-based academic timetable generation and resource optimization using Google OR-Tools CP-SAT.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware (permitting React frontend access)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API v1 master router
app.include_router(api_v1_router, prefix="/api")


@app.exception_handler(IntegrityError)
async def database_integrity_error(request: Request, exc: IntegrityError):
    """Dependencies roll back failed writes; avoid exposing SQL or database values."""
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "Database constraint conflict. Check referenced records and unique values."},
    )


@app.get("/", tags=["Health Check"])
def root():
    return {
        "status": "online",
        "service": settings.APP_NAME,
        "docs_url": "/docs",
        "api_v1": "/api/v1",
    }


@app.get("/health", tags=["Health Check"])
def health():
    return {"status": "healthy"}


@app.get("/api/v1/health", tags=["Health Check"])
def api_v1_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "healthy", "database": "connected", "auth_enabled": settings.AUTH_ENABLED}
