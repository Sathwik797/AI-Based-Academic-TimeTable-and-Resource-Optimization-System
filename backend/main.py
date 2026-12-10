"""
FastAPI application entrypoint for the AI-Based Academic Timetable System.
Includes OpenAPI/Swagger docs, CORS middleware, centralized exception handling,
and API versioning at /api/v1/.
"""
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from backend.api.v1.router import api_v1_router
from backend.config import settings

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

