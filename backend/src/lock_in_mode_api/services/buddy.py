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
from lock_in_mode_api.models.enums import Buddy, BuddyBand, BuddyPath, BuddyTee
from lock_in_mode_api.schemas.buddy import (
    BuddyLook,
    BuddyMoment,
    BuddyRead,
    Wardrobe,
    WardrobeBand,
    WardrobeTee,
)
from lock_in_mode_api.services import events, pro
from lock_in_mode_api.services.profile import ProfileNotFoundError, get_profile
from lock_in_mode_api.services.week import trained_at
from lock_in_mode_api.training import buddy as rules
from lock_in_mode_api.training import wardrobe as closet
from lock_in_mode_api.training.week import local_monday


class LockedLookError(Exception):
    """A colour that needs Lock In Pro (or a stage not earned yet) was asked for."""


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
    worn = await _wardrobe(session, user_id, profile, build.kept_weeks)
    return BuddyRead(
        enabled=settings.buddy_enabled,
        buddy=profile.buddy,
        stage=build.stage,
        path=build.path,
        kept_weeks=build.kept_weeks,
        next_stage_at=build.next_stage_at,
        win_back_left=build.win_back_left,
        look=BuddyLook(band=worn.band, tee=worn.tee),
        wardrobe=Wardrobe(
            bands=[WardrobeBand(**vars(i)) for i in worn.bands],
            tees=[WardrobeTee(**vars(i)) for i in worn.tees],
        ),
    )


async def _wardrobe(
    session: AsyncSession, user_id: uuid.UUID, profile: Profile, kept_weeks: int
) -> closet.Wardrobe:
    is_pro = await pro.is_pro(session, user_id)
    return closet.wardrobe(kept_weeks, is_pro, profile.buddy_band, profile.buddy_tee)


async def dress(
    session: AsyncSession, user_id: uuid.UUID, band: BuddyBand, tee: BuddyTee
) -> BuddyRead:
    """Save a new look (ADR 0045). Raises LockedLookError for a colour they can't wear yet
    (the app lets them try it on, never save it), ProfileNotFoundError before onboarding."""
    profile = await get_profile(session, user_id)
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    times = await trained_at(session, user_id)
    kept = rules.kept_weeks(local_monday(t, ZoneInfo(zone_name or "UTC")) for t in times)
    if not closet.can_wear(await _wardrobe(session, user_id, profile, kept), band, tee):
        raise LockedLookError
    new_band = None if band is closet.USUAL_BAND else band
    new_tee = None if tee is closet.USUAL_TEE else tee
    if (new_band, new_tee) != (profile.buddy_band, profile.buddy_tee):
        await events.buddy_dressed(session, user_id, band, tee)
        profile.buddy_band, profile.buddy_tee = new_band, new_tee
    await session.commit()
    return await read_buddy(session, user_id)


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
