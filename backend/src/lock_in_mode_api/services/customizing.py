"""Who may change a workout, and how often (ADR 0061).

Lock In Pro: always. Free: one workout a calendar month (on the user's own calendar), and in
that workout anything, as often as they like: before it, during it and at the end. Never asked
for: "this hurts", "show another", skipping, and correcting the numbers of a set.

The month's workout is the one stamped with `free_change_at`. Undoing the change before the
workout starts gives it back.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Plan, PlannedWorkout, User
from lock_in_mode_api.services import pro as pro_service


class FreeChangeUsedError(Exception):
    """Another workout had this month's free change. Callers answer 409."""

    def __init__(self, next_on: date) -> None:
        super().__init__(next_on)
        self.next_on = next_on


@dataclass(frozen=True)
class Customizing:
    pro: bool
    # The workouts that used this month's free change. One, unless sets were added offline.
    workout_ids: list[uuid.UUID]
    next_on: date  # the first day of their next month

    def allows(self, workout_id: uuid.UUID) -> bool:
        return self.pro or not self.workout_ids or workout_id in self.workout_ids


def month_of(now: datetime, zone: ZoneInfo) -> tuple[datetime, date]:
    """(when this month started, the first day of the next one), on the user's calendar."""
    first = now.astimezone(zone).date().replace(day=1)
    following = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return datetime.combine(first, time(), zone), following


async def read(session: AsyncSession, user_id: uuid.UUID) -> Customizing:
    now, zone_name = (
        await session.execute(select(func.now(), User.time_zone).where(User.id == user_id))
    ).one()
    since, following = month_of(now, ZoneInfo(zone_name or "UTC"))
    used = await session.scalars(
        select(PlannedWorkout.id)
        .join(Plan, Plan.id == PlannedWorkout.plan_id)
        .where(Plan.user_id == user_id, PlannedWorkout.free_change_at >= since)
        .order_by(PlannedWorkout.free_change_at)
    )
    return Customizing(await pro_service.is_pro(session, user_id), list(used), following)


async def use(session: AsyncSession, user_id: uuid.UUID, workout: PlannedWorkout) -> None:
    """This workout is about to be changed: allowed with Pro, else it takes the month's free
    change (or already has it). Raises FreeChangeUsedError. The caller commits."""
    # Two changes at the same moment, in two workouts: the second waits here, then sees it.
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())
    found = await read(session, user_id)
    if not found.allows(workout.id):
        raise FreeChangeUsedError(found.next_on)
    if not found.pro and workout.id not in found.workout_ids:
        workout.free_change_at = await session.scalar(select(func.now()))


async def note_extra_set(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> None:
    """A set past what was asked arrived. It's saved whatever the month says: they did it, and
    it may come from a phone that was offline. It only counts as this month's free change."""
    workout = await session.get(PlannedWorkout, workout_id)
    if workout is None or workout.free_change_at is not None:
        return
    if not await pro_service.is_pro(session, user_id):
        workout.free_change_at = await session.scalar(select(func.now()))
