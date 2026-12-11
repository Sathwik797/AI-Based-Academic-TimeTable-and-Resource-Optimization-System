"""
Service managing persisted term-level Academic Settings, dynamic period timing
calculations, operating-hours validation, and confirmed-timetable protection.
"""
import json
import re
from datetime import datetime
from typing import List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from backend.models import AcademicTermSettingsModel, TimetableModel
from backend.schemas import (
    AcademicTermSettingsRead,
    AcademicTermSettingsUpdate,
    PeriodTimingSlot,
    TimeGridSchema,
)

_HHMM_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")

DEFAULT_WORKING_DAYS = [0, 1, 2, 3, 4, 5]
DEFAULT_TEACHING_PERIODS = 6
DEFAULT_PERIOD_DURATION = 50
DEFAULT_START_TIME = "09:50"
DEFAULT_END_TIME = "15:40"
DEFAULT_LUNCH_AFTER = 3
DEFAULT_LUNCH_DURATION = 50
DEFAULT_RESERVED_ACTIVITY = 6


def _parse_hhmm(value: str) -> int:
    m = _HHMM_RE.match((value or "").strip())
    if not m:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid time '{value}'. Expected 24-hour HH:MM format.",
        )
    return int(m.group(1)) * 60 + int(m.group(2))


def _fmt_hhmm(total_minutes: int) -> str:
    h, m = divmod(total_minutes, 60)
    return f"{h:02d}:{m:02d}"


def _build_schedule_slots(
    teaching_periods_per_day: int,
    period_duration_minutes: int,
    start_minutes: int,
    lunch_after_period: int,
    lunch_duration_minutes: int,
) -> Tuple[List[PeriodTimingSlot], List[int]]:
    slots: List[PeriodTimingSlot] = []
    break_periods: List[int] = []
    cursor = start_minutes
    grid_idx = 0

    for p_num in range(1, teaching_periods_per_day + 1):
        end_m = cursor + period_duration_minutes
        slots.append(
            PeriodTimingSlot(
                kind="TEACHING",
                period_number=p_num,
                grid_index=grid_idx,
                label=f"Period {p_num}",
                start_time=_fmt_hhmm(cursor),
                end_time=_fmt_hhmm(end_m),
            )
        )
        cursor = end_m
        grid_idx += 1

        if lunch_after_period > 0 and p_num == lunch_after_period and lunch_duration_minutes > 0:
            lunch_end = cursor + lunch_duration_minutes
            slots.append(
                PeriodTimingSlot(
                    kind="LUNCH",
                    period_number=None,
                    grid_index=grid_idx,
                    label="Lunch Break",
                    start_time=_fmt_hhmm(cursor),
                    end_time=_fmt_hhmm(lunch_end),
                )
            )
            break_periods.append(grid_idx)
            cursor = lunch_end
            grid_idx += 1

    return slots, break_periods


class AcademicSettingsService:
    @staticmethod
    def get_confirmed_term_grid(
        db: Session, academic_term: str
    ) -> Optional[Tuple[List[int], int, List[int]]]:
        """Returns (days, periods_per_day, break_periods) from active confirmed timetables in this term."""
        published = (
            db.query(TimetableModel)
            .filter(
                TimetableModel.is_published == True,
                TimetableModel.academic_term == academic_term,
            )
            .order_by(TimetableModel.created_at.desc())
            .first()
        )
        if not published or not published.optimization_run or not published.optimization_run.config:
            return None
        try:
            tg = json.loads(published.optimization_run.config.time_grid_json)
            days = sorted(set(int(d) for d in tg.get("days", [])))
            periods_per_day = int(tg.get("periods_per_day", 7))
            break_periods = sorted(set(int(b) for b in tg.get("break_periods", [])))
            return days, periods_per_day, break_periods
        except Exception:
            return None

    @staticmethod
    def get_effective_time_grid(
        db: Session, academic_term: Optional[str]
    ) -> Tuple[List[int], int, List[int]]:
        """Returns (days, periods_per_day, break_periods) for the given term."""
        if academic_term:
            settings = AcademicSettingsService.get_settings(db, academic_term)
            return (
                settings.time_grid.days,
                settings.time_grid.periods_per_day,
                settings.time_grid.break_periods,
            )
        return DEFAULT_WORKING_DAYS, DEFAULT_TEACHING_PERIODS + 1, [DEFAULT_LUNCH_AFTER]

    @staticmethod
    def get_settings(db: Session, academic_term: str) -> AcademicTermSettingsRead:
        row = (
            db.query(AcademicTermSettingsModel)
            .filter(AcademicTermSettingsModel.academic_term == academic_term)
            .first()
        )
        confirmed_grid = AcademicSettingsService.get_confirmed_term_grid(db, academic_term)
        has_confirmed = confirmed_grid is not None

        if row:
            working_days = sorted(set(int(d) for d in json.loads(row.working_days_json)))
            teaching_periods = row.teaching_periods_per_day
            period_dur = row.period_duration_minutes
            start_str = row.college_start_time
            end_str = row.college_end_time
            lunch_after = row.lunch_after_period
            lunch_dur = row.lunch_duration_minutes
            reserved_act = row.reserved_activity_periods
            source = "persisted"
            timings_persisted = True
            updated_at = row.updated_at
        elif confirmed_grid is not None:
            c_days, c_total_slots, c_breaks = confirmed_grid
            working_days = c_days
            teaching_periods = max(1, c_total_slots - len(c_breaks))
            lunch_after = c_breaks[0] if c_breaks else 0
            period_dur = DEFAULT_PERIOD_DURATION
            lunch_dur = DEFAULT_LUNCH_DURATION if lunch_after > 0 else 0
            start_str = DEFAULT_START_TIME
            start_m = _parse_hhmm(start_str)
            end_str = _fmt_hhmm(start_m + teaching_periods * period_dur + lunch_dur)
            reserved_act = min(DEFAULT_RESERVED_ACTIVITY, len(working_days) * teaching_periods)
            source = "confirmed_timetable"
            timings_persisted = False
            updated_at = None
        else:
            working_days = list(DEFAULT_WORKING_DAYS)
            teaching_periods = DEFAULT_TEACHING_PERIODS
            period_dur = DEFAULT_PERIOD_DURATION
            start_str = DEFAULT_START_TIME
            end_str = DEFAULT_END_TIME
            lunch_after = DEFAULT_LUNCH_AFTER
            lunch_dur = DEFAULT_LUNCH_DURATION
            reserved_act = DEFAULT_RESERVED_ACTIVITY
            source = "default"
            timings_persisted = False
            updated_at = None

        start_m = _parse_hhmm(start_str)
        end_m = _parse_hhmm(end_str)
        slots, break_periods = _build_schedule_slots(
            teaching_periods, period_dur, start_m, lunch_after, lunch_dur
        )
        required_minutes = teaching_periods * period_dur + (lunch_dur if lunch_after > 0 else 0)
        available_operating_minutes = max(0, end_m - start_m)
        total_weekly = len(working_days) * teaching_periods

        return AcademicTermSettingsRead(
            academic_term=academic_term,
            working_days=working_days,
            teaching_periods_per_day=teaching_periods,
            period_duration_minutes=period_dur,
            college_start_time=_fmt_hhmm(start_m),
            college_end_time=_fmt_hhmm(end_m),
            lunch_after_period=lunch_after,
            lunch_duration_minutes=lunch_dur,
            reserved_activity_periods=reserved_act,
            total_weekly_periods=total_weekly,
            available_academic_periods=max(0, total_weekly - reserved_act),
            required_minutes=required_minutes,
            available_operating_minutes=available_operating_minutes,
            remaining_operating_minutes=available_operating_minutes - required_minutes,
            schedule_slots=slots,
            time_grid=TimeGridSchema(
                days=working_days,
                periods_per_day=len(slots),
                break_periods=break_periods,
            ),
            has_confirmed_timetables=has_confirmed,
            source=source,
            timings_persisted=timings_persisted,
            updated_at=updated_at,
        )

    @staticmethod
    def upsert_settings(
        db: Session, academic_term: str, payload: AcademicTermSettingsUpdate
    ) -> AcademicTermSettingsRead:
        days = sorted(set(payload.working_days))
        if not days or any(d < 0 or d > 6 for d in days):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Select at least one valid working day (Mon–Sun).",
            )
        if payload.lunch_after_period > payload.teaching_periods_per_day:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lunch break position cannot exceed teaching periods per day.",
            )

        start_m = _parse_hhmm(payload.college_start_time)
        end_m = _parse_hhmm(payload.college_end_time)
        if end_m <= start_m:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="College end time must be after college start time.",
            )

        lunch_mins = payload.lunch_duration_minutes if payload.lunch_after_period > 0 else 0
        required_minutes = payload.teaching_periods_per_day * payload.period_duration_minutes + lunch_mins
        available_minutes = end_m - start_m
        if required_minutes > available_minutes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Configured periods and lunch ({required_minutes} mins) exceed college operating "
                    f"hours ({available_minutes} mins) by {required_minutes - available_minutes} mins."
                ),
            )

        total_weekly = len(days) * payload.teaching_periods_per_day
        if payload.reserved_activity_periods > total_weekly:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Reserved activity periods ({payload.reserved_activity_periods}) cannot exceed total weekly periods ({total_weekly}).",
            )

        slots, break_periods = _build_schedule_slots(
            payload.teaching_periods_per_day,
            payload.period_duration_minutes,
            start_m,
            payload.lunch_after_period,
            lunch_mins,
        )

        # Confirmed timetable protection: block incompatible grid changes
        confirmed_grid = AcademicSettingsService.get_confirmed_term_grid(db, academic_term)
        if confirmed_grid is not None:
            c_days, c_total_slots, c_breaks = confirmed_grid
            if (days, len(slots), break_periods) != (c_days, c_total_slots, c_breaks):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Term '{academic_term}' has active confirmed timetables using a "
                        f"{len(c_days)}-day, {c_total_slots}-slot grid (breaks: {c_breaks}). "
                        "Use a new academic term or explicitly regenerate confirmed timetables before changing the grid."
                    ),
                )

        row = (
            db.query(AcademicTermSettingsModel)
            .filter(AcademicTermSettingsModel.academic_term == academic_term)
            .first()
        )
        now = datetime.utcnow()
        if not row:
            row = AcademicTermSettingsModel(
                academic_term=academic_term,
                working_days_json=json.dumps(days),
                teaching_periods_per_day=payload.teaching_periods_per_day,
                period_duration_minutes=payload.period_duration_minutes,
                college_start_time=_fmt_hhmm(start_m),
                college_end_time=_fmt_hhmm(end_m),
                lunch_after_period=payload.lunch_after_period,
                lunch_duration_minutes=lunch_mins,
                reserved_activity_periods=payload.reserved_activity_periods,
                updated_at=now,
            )
            db.add(row)
        else:
            row.working_days_json = json.dumps(days)
            row.teaching_periods_per_day = payload.teaching_periods_per_day
            row.period_duration_minutes = payload.period_duration_minutes
            row.college_start_time = _fmt_hhmm(start_m)
            row.college_end_time = _fmt_hhmm(end_m)
            row.lunch_after_period = payload.lunch_after_period
            row.lunch_duration_minutes = lunch_mins
            row.reserved_activity_periods = payload.reserved_activity_periods
            row.updated_at = now

        db.commit()
        return AcademicSettingsService.get_settings(db, academic_term)
