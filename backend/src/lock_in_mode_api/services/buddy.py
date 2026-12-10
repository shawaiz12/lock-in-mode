"""The buddy on Home (ADR 0038): the user's pick and the build stage from their kept weeks.

The stage rules are in training/buddy.py. Trained workouts and their weeks come from the
same place as GET /me/week, so the stage and the streak always agree.
"""

import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import Profile, User
from lock_in_mode_api.models.enums import Buddy, BuddyPath
from lock_in_mode_api.schemas.buddy import BuddyMoment, BuddyRead
from lock_in_mode_api.services import events
from lock_in_mode_api.services.profile import ProfileNotFoundError, get_profile
from lock_in_mode_api.services.week import trained_at
from lock_in_mode_api.training import buddy as rules
from lock_in_mode_api.training.week import local_monday

PATHS: dict[BuddyPath, rules.Path] = {BuddyPath.LEAN: "lean", BuddyPath.CHUBBY: "chubby"}


def start_path(profile: Profile) -> rules.Path:
    """The buddy's starting body (ADR 0043): kept once the goal changed after training
    began, else the goal's."""
    kept = PATHS[profile.buddy_path] if profile.buddy_path is not None else None
    return rules.start_path(profile.goal, kept)


async def read_buddy(session: AsyncSession, user_id: uuid.UUID) -> BuddyRead:
    """Raises ProfileNotFoundError before onboarding (the stage-1 body needs the goal)."""
    profile = await get_profile(session, user_id)
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    zone = ZoneInfo(zone_name or "UTC")
    now: datetime | None = await session.scalar(select(func.now()))
    assert now is not None
    times = await trained_at(session, user_id)
    build = rules.build(times, [local_monday(t, zone) for t in times], start_path(profile), now)
    return BuddyRead(
        enabled=settings.buddy_enabled,
        buddy=profile.buddy,
        stage=build.stage,
        path=build.path,
        kept_weeks=build.kept_weeks,
        next_stage_at=build.next_stage_at,
        win_back_left=build.win_back_left,
    )


async def pick(session: AsyncSession, user_id: uuid.UUID, buddy: Buddy) -> BuddyRead:
    """Pick or change the buddy. Progress is the user's, so switching keeps the stage."""
    profile = await get_profile(session, user_id)
    if profile.buddy is not buddy:
        await events.buddy_picked(session, user_id, buddy, changed=profile.buddy is not None)
        profile.buddy = buddy
    await session.commit()
    return await read_buddy(session, user_id)


async def moment(
    session: AsyncSession, user_id: uuid.UUID, finished_at: datetime
) -> BuddyMoment | None:
    """The buddy's moment for the workout that finished at `finished_at` (ADR 0039)."""
    if not settings.buddy_enabled:
        return None
    try:
        profile = await get_profile(session, user_id)
    except ProfileNotFoundError:
        return None
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    zone = ZoneInfo(zone_name or "UTC")
    times = await trained_at(session, user_id)
    path = start_path(profile)
    found = rules.moment(times, [local_monday(t, zone) for t in times], finished_at, path)
    if found is None:
        return None
    return BuddyMoment(
        buddy=profile.buddy,
        path=path,
        stage_before=found.stage_before,
        stage_after=found.stage_after,
        won_back=found.won_back,
        comeback=found.comeback,
    )
