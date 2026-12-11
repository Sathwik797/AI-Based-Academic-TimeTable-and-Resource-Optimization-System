"""
Manual timetable editing router with real-time hard-constraint conflict revalidation.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.auth import require_admin
from backend.database import get_db
from backend.schemas import ManualEditResponse, TimetableEntryUpdate
from backend.services.timetable_service import TimetableService

router = APIRouter(prefix="/timetable/entries", tags=["Manual Timetable Editor"])


@router.put("/{entry_id}", response_model=ManualEditResponse, dependencies=[Depends(require_admin)])
def edit_timetable_entry(
    entry_id: str,
    update: TimetableEntryUpdate,
    db: Session = Depends(get_db),
):
    """
    Modifies an existing timetable entry's day, period, or laboratory.
    Strict Revalidation:
    Evaluates the whole timetable with the independent TimetableValidator.
    Rejects any change that creates faculty, section, or laboratory clashes with HTTP 409 Conflict.
    """
    res = TimetableService.edit_timetable_entry(db, entry_id, update)
    if not res.success:
        if "not found" in res.message.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=res.message)
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": res.message,
                    "conflict_details": res.conflict_details,
                },
            )
    return res

