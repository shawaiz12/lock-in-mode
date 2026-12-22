"""Lifetime totals (ADR 0053). Reads only: counted from what's stored, never saved.

Workouts and weeks come from the same list as the week and the buddy (`trained_at`), so
Home's numbers always agree with each other.
"""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import SetLog, User, WorkoutSession
from lock_in_mode_api.schemas.totals import LifetimeMoment, TotalsRead
from lock_in_mode_api.services.week import trained_at
from lock_in_mode_api.training import totals as rules
from lock_in_mode_api.training.buddy import kept_weeks
from lock_in_mode_api.training.week import local_monday


async def read_totals(session: AsyncSession, user_id: uuid.UUID) -> TotalsRead:
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    zone = ZoneInfo(zone_name or "UTC")
    times = await trained_at(session, user_id)
    sets = await session.scalar(
        select(func.count())
        .select_from(SetLog)
        .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
        .where(WorkoutSession.user_id == user_id, WorkoutSession.finished_at.is_not(None))
    )
    return TotalsRead(
        workouts=len(times),
        sets=sets or 0,
        weeks_kept=kept_weeks(local_monday(t, zone) for t in times),
    )


async def moment(
    session: AsyncSession, user_id: uuid.UUID, finished_at: datetime
) -> LifetimeMoment | None:
    """The count as of this workout: one done offline and sent late keeps its own place.
    None when it isn't among the trained ones (nothing was ticked)."""
    times = await trained_at(session, user_id)
    if finished_at not in times:
        return None
    number = sum(t <= finished_at for t in times)
    return LifetimeMoment(workout_number=number, milestone=rules.is_milestone(number))
