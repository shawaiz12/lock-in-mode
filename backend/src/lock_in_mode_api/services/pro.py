"""Lock In Pro (ADR 0041): who is Pro, what the Pro screen offers, and passes given by hand.

Free stays free: nothing that was free before Pro asks this module anything. Only what
Pro adds (deeper progress so far; the wardrobe and new program styles later) checks it,
through the `ProUser` dependency (api/deps.py).

Buying opens with store billing (a later stage). Until then the only passes are promos
given with `python -m lock_in_mode_api.pro_grant`, and "Get Pro" records interest.
"""

import uuid
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import ProPass
from lock_in_mode_api.models.enums import ProPlacement, ProPlan, ProSource
from lock_in_mode_api.schemas.pro import ProPlanRead, ProRead
from lock_in_mode_api.services import events


def _running(user_id: uuid.UUID) -> ColumnElement[bool]:
    now = func.now()
    return and_(
        ProPass.user_id == user_id,
        ProPass.starts_at <= now,
        or_(ProPass.ends_at.is_(None), ProPass.ends_at > now),
    )


async def running_pass(session: AsyncSession, user_id: uuid.UUID) -> ProPass | None:
    """The running pass that lasts longest (no end first), or None: free."""
    return await session.scalar(
        select(ProPass)
        .where(_running(user_id))
        .order_by(ProPass.ends_at.desc().nulls_first())
        .limit(1)
    )


async def is_pro(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return await running_pass(session, user_id) is not None


async def read_pro(session: AsyncSession, user_id: uuid.UUID) -> ProRead:
    found = await running_pass(session, user_id)
    return ProRead(
        pro=found is not None,
        source=None if found is None else found.source,
        ends_at=None if found is None else found.ends_at,
        plans=[
            ProPlanRead(
                plan=ProPlan.YEARLY,
                price_usd=settings.pro_yearly_price_usd,
                trial_days=settings.pro_trial_days,
            ),
            ProPlanRead(
                plan=ProPlan.MONTHLY, price_usd=settings.pro_monthly_price_usd, trial_days=0
            ),
        ],
        founding_discount_percent=settings.waitlist_founding_discount_percent,
    )


async def say_interest(
    session: AsyncSession, user_id: uuid.UUID, plan: ProPlan, placement: ProPlacement
) -> None:
    """ "Get Pro" tapped before buying is open: counted, so launch day has a real number."""
    await events.pro_interest(session, user_id, plan, placement)
    await session.commit()


# --- passes given by hand (pro_grant) ------------------------------------------------------


async def grant_promo(
    session: AsyncSession, user_id: uuid.UUID, days: int | None, *, now: datetime | None = None
) -> ProPass:
    """A promo pass from now: `days` long, or with no end (None). Commits."""
    if days is not None and days < 1:
        raise ValueError("days must be at least 1")
    start = now or await _db_now(session)
    found = ProPass(
        user_id=user_id,
        source=ProSource.PROMO,
        starts_at=start,
        ends_at=None if days is None else start + timedelta(days=days),
    )
    session.add(found)
    await session.commit()
    return found


async def end_promos(session: AsyncSession, user_id: uuid.UUID) -> int:
    """End every running promo pass now (bought passes are the store's). Returns how many.
    A pass that hasn't really started yet (same moment) is removed instead: an end can't
    come before its start."""
    now = func.now()
    removed = await session.execute(
        delete(ProPass)
        .where(_running(user_id), ProPass.source == ProSource.PROMO, ProPass.starts_at >= now)
        .returning(ProPass.id)
    )
    ended = await session.execute(
        update(ProPass)
        .where(_running(user_id), ProPass.source == ProSource.PROMO)
        .values(ends_at=now)
        .returning(ProPass.id)
    )
    count = len(removed.all()) + len(ended.all())
    await session.commit()
    return count


async def _db_now(session: AsyncSession) -> datetime:
    now: datetime | None = await session.scalar(select(func.now()))
    assert now is not None
    return now
