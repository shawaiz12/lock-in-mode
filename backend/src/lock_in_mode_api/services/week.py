"""This week and the weekly streak (ADR 0034), from the user's trained workouts.

A trained workout is a finished one with a ticked set (the same rule as the level-up's
good weeks, ADR 0022). Its time is the phone's finish time when it was done offline
(ADR 0033), so a late sync lands in the right week. The rules are in training/week.py.
"""

import uuid
from collections.abc import Callable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Plan,
    PlannedWorkout,
    Profile,
    ProPass,
    SetLog,
    User,
    WorkoutSession,
)
from lock_in_mode_api.schemas.week import WeekRead
from lock_in_mode_api.training import week as rules
from lock_in_mode_api.training.fit import FittedWeek


async def trained_at(session: AsyncSession, user_id: uuid.UUID) -> list[datetime]:
    """When each trained workout was finished."""
    finished = await session.scalars(
        select(WorkoutSession.finished_at).where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.finished_at.is_not(None),
            exists().where(SetLog.session_id == WorkoutSession.id),
        )
    )
    return [t for t in finished if t is not None]


async def has_trained(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """At least one trained workout (finished, with a set ticked), as `trained_at` counts."""
    found = await session.scalar(
        select(
            exists().where(
                WorkoutSession.user_id == user_id,
                WorkoutSession.finished_at.is_not(None),
                exists().where(SetLog.session_id == WorkoutSession.id),
            )
        )
    )
    return bool(found)


async def pro_in_week(
    session: AsyncSession, user_id: uuid.UUID, zone: ZoneInfo, now: datetime
) -> Callable[[date], bool]:
    """Pro at the END of a week (its Sunday midnight, on the user's calendar), or now for the
    week in progress: the freeze cap a week earned under (ADR 0046). Every pass counts, ended
    ones too: a freeze earned under Pro stays earned."""
    passes = list(
        await session.execute(
            select(ProPass.starts_at, ProPass.ends_at).where(ProPass.user_id == user_id)
        )
    )

    def pro(monday: date) -> bool:
        end = datetime.combine(monday + timedelta(weeks=1), time(), zone)
        at = min(end, now)
        return any(start <= at and (stop is None or at < stop) for start, stop in passes)

    return pro


async def planned_in(session: AsyncSession, user_id: uuid.UUID, monday: date) -> int | None:
    """Workouts they plan in that calendar week: what a fitted week was made for (ADR 0055),
    else their days a week. None before onboarding."""
    fitted = await session.scalar(
        select(PlannedWorkout.fitted)
        .join(Plan, Plan.id == PlannedWorkout.plan_id)
        .where(
            Plan.user_id == user_id,
            PlannedWorkout.fitted["week_start"].astext == monday.isoformat(),
        )
        # Changed twice in one week: the newest counts, and it sits last in the queue.
        .order_by(Plan.block_number.desc(), PlannedWorkout.position.desc())
        .limit(1)
    )
    if fitted is not None:
        return FittedWeek.from_json(fitted).target
    return await session.scalar(select(Profile.days_per_week).where(Profile.user_id == user_id))


async def read_week(session: AsyncSession, user_id: uuid.UUID) -> WeekRead:
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    zone = ZoneInfo(zone_name or "UTC")
    now: datetime | None = await session.scalar(select(func.now()))
    assert now is not None
    planned = await planned_in(session, user_id, rules.local_monday(now, zone))
    week = rules.summarize(
        (rules.local_monday(t, zone) for t in await trained_at(session, user_id)),
        rules.local_monday(now, zone),
        await pro_in_week(session, user_id, zone, now),
    )
    return WeekRead(
        week_start=week.start,
        done=week.done,
        planned=planned,
        keep_at=rules.KEEP_AT,
        kept=week.kept,
        streak=week.streak,
        best_streak=week.best,
        freezes=week.freezes,
        freeze_cap=week.freeze_cap,
        last_week=week.last_week,
    )
