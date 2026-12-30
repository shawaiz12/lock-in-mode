"""Ads for free accounts (ADR 0062): which ones the app may ask Google for.

The app shows them (Android only); the server only says whether, and with which ad units. So
they can be switched off for everyone at once (ADS_MODE), without waiting for an app update.
Lock In Pro has none. Nothing about the person or their training is part of this.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.schemas.ads import AdsRead, AdUnits
from lock_in_mode_api.services import pro as pro_service

# Google's published test units for Android: always an ad, marked "Test Ad", safe to tap.
# https://developers.google.com/admob/android/test-ads
TEST_UNITS = AdUnits(
    full_screen="ca-app-pub-3940256099942544/1033173712",
    card="ca-app-pub-3940256099942544/2247696110",
    video="ca-app-pub-3940256099942544/5224354917",
)


def units() -> AdUnits | None:
    """The ads that are on now, for anyone who gets ads. None: no ads at all."""
    if settings.ads_mode == "off":
        return None
    if settings.ads_mode == "test":
        return TEST_UNITS
    found = AdUnits(
        full_screen=settings.admob_full_screen_unit,
        card=settings.admob_card_unit,
        video=settings.admob_video_unit,
    )
    return found if found.full_screen or found.card or found.video else None


def videos_on() -> bool:
    now = units()
    return now is not None and now.video is not None


async def read(session: AsyncSession, user_id: uuid.UUID) -> AdsRead:
    now = units()
    mine = None if now is None or await pro_service.is_pro(session, user_id) else now
    return AdsRead(running=now is not None, units=mine)


def publisher() -> str | None:
    """Our AdMob publisher number, read from whichever unit is set: for /app-ads.txt."""
    for unit in (
        settings.admob_full_screen_unit,
        settings.admob_card_unit,
        settings.admob_video_unit,
    ):
        if unit:
            return unit.removeprefix("ca-app-").partition("/")[0]
    return None
