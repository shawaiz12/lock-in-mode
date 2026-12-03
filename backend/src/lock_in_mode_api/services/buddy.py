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
from lock_in_mode_api.models import User
from lock_in_mode_api.models.enums import Buddy
from lock_in_mode_api.schemas.buddy import BuddyRead
from lock_in_mode_api.services import events
from lock_in_mode_api.services.profile import get_profile
from lock_in_mode_api.services.week import trained_at
from lock_in_mode_api.training import buddy as rules
from lock_in_mode_api.training.week import local_monday


async def read_buddy(session: AsyncSession, user_id: uuid.UUID) -> BuddyRead:
    """Raises ProfileNotFoundError before onboarding (the stage-1 body needs the goal)."""
    profile = await get_profile(session, user_id)
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    zone = ZoneInfo(zone_name or "UTC")
    now: datetime | None = await session.scalar(select(func.now()))
    assert now is not None
    times = await trained_at(session, user_id)
    build = rules.build(times, [local_monday(t, zone) for t in times], profile.goal, now)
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
