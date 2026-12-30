"""Who may change a workout, and how often (ADR 0061).

Lock In Pro: always. Free: one workout a calendar month (on the user's own calendar), and in
that workout anything, as often as they like: before it, during it and at the end. Never asked
for: "this hurts", "show another", skipping, and correcting the numbers of a set.

The month's workout is the one stamped with `free_change_at`. Undoing the change before the
workout starts gives it back.

Once it's used, watching a video opens one more workout, up to VIDEOS_A_MONTH (ADR 0062):
stamped with `ad_change_at`, and it stays open. The app says the video was watched; a made-up
claim gets at most those same few workouts, so Google isn't asked to confirm each one.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Plan, PlannedWorkout, User
from lock_in_mode_api.services import ads, events
from lock_in_mode_api.services import pro as pro_service

VIDEOS_A_MONTH = 2


class FreeChangeUsedError(Exception):
    """Another workout had this month's free change. Callers answer 409."""

    def __init__(self, next_on: date) -> None:
        super().__init__(next_on)
        self.next_on = next_on


class NoVideoLeftError(Exception):
    """Watching a video can't open this workout: this month's are used, or they're off."""


@dataclass(frozen=True)
class Customizing:
    pro: bool
    # The workouts open for changes: this month's free one (one, unless sets were added
    # offline), and those opened by a video, whenever that was.
    workout_ids: list[uuid.UUID]
    free_used: bool
    videos_left: int
    next_on: date  # the first day of their next month

    def allows(self, workout_id: uuid.UUID) -> bool:
        return self.pro or not self.free_used or workout_id in self.workout_ids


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
    opened = (
        await session.execute(
            select(PlannedWorkout.id, PlannedWorkout.free_change_at, PlannedWorkout.ad_change_at)
            .join(Plan, Plan.id == PlannedWorkout.plan_id)
            .where(
                Plan.user_id == user_id,
                or_(
                    PlannedWorkout.free_change_at >= since, PlannedWorkout.ad_change_at.is_not(None)
                ),
            )
            .order_by(PlannedWorkout.position)
        )
    ).all()
    watched = sum(1 for _, _, by_video in opened if by_video is not None and by_video >= since)
    return Customizing(
        pro=await pro_service.is_pro(session, user_id),
        workout_ids=[workout_id for workout_id, _, _ in opened],
        free_used=any(free is not None and free >= since for _, free, _ in opened),
        videos_left=max(VIDEOS_A_MONTH - watched, 0) if ads.videos_on() else 0,
        next_on=following,
    )


async def _read_locked(session: AsyncSession, user_id: uuid.UUID) -> Customizing:
    """Two changes at the same moment, in two workouts: the second waits here, then sees the
    first."""
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())
    return await read(session, user_id)


async def use(session: AsyncSession, user_id: uuid.UUID, workout: PlannedWorkout) -> None:
    """This workout is about to be changed: allowed with Pro, else it takes the month's free
    change (or already has it). Raises FreeChangeUsedError. The caller commits."""
    found = await _read_locked(session, user_id)
    if not found.allows(workout.id):
        raise FreeChangeUsedError(found.next_on)
    if not found.pro and workout.id not in found.workout_ids:
        workout.free_change_at = await session.scalar(select(func.now()))


async def open_by_video(
    session: AsyncSession, user_id: uuid.UUID, workout: PlannedWorkout
) -> Customizing:
    """They watched a video to change this workout. Sending it twice counts once, and a
    workout they may change already costs no video. Raises NoVideoLeftError."""
    found = await _read_locked(session, user_id)
    if found.allows(workout.id):
        return found
    if found.videos_left == 0:
        raise NoVideoLeftError
    workout.ad_change_at = await session.scalar(select(func.now()))
    await events.video_watched(session, user_id)
    await session.commit()
    return await read(session, user_id)


async def note_extra_set(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> None:
    """A set past what was asked arrived. It's saved whatever the month says: they did it, and
    it may come from a phone that was offline. It only counts as this month's free change."""
    workout = await session.get(PlannedWorkout, workout_id)
    if workout is None or workout.free_change_at or workout.ad_change_at:
        return
    if not await pro_service.is_pro(session, user_id):
        workout.free_change_at = await session.scalar(select(func.now()))
