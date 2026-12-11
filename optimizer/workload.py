"""Shared workload arithmetic; confirmed teaching is distinct from unavailability."""
from typing import Dict, Set, Tuple

from optimizer.models import Faculty, TimeGridConfig


def occupied_load(slots: Set[Tuple[int, int]]) -> Tuple[int, Dict[int, int]]:
    daily: Dict[int, int] = {}
    for day, _period in slots:
        daily[day] = daily.get(day, 0) + 1
    return len(slots), daily


def workload_limits(faculty: Faculty, grid: TimeGridConfig, unavailable=()):
    """No minimum teaching load. Null weekly caps default to 30.

    Honor stricter legacy caps without rewriting stored records; the application
    accepts new weekly caps only in 24..30. Never permit legacy values above 30
    or a zero free-period setting to bypass the finalized safety limits.
    """
    weekly = min(30, faculty.max_weekly_periods if faculty.max_weekly_periods is not None else 30)
    teaching = set(range(grid.periods_per_day)) - grid.break_periods
    free = max(1, faculty.min_daily_free_periods)
    daily = {}
    for day in grid.days:
        capacity = max(0, len(teaching) - free - sum((day, p) in unavailable for p in teaching))
        daily[day] = min(capacity, faculty.max_daily_periods) if faculty.max_daily_periods is not None else capacity
    return weekly, daily
