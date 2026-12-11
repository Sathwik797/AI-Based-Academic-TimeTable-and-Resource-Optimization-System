"""
Aggregates API v1 routers into a single master router.
"""
from fastapi import APIRouter
from backend.api.v1.academic import router as academic_router
from backend.api.v1.auth import router as auth_router
from backend.api.v1.editor import router as editor_router
from backend.api.v1.timetable import router as timetable_router

api_v1_router = APIRouter(prefix="/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(academic_router)
api_v1_router.include_router(timetable_router)
api_v1_router.include_router(editor_router)

