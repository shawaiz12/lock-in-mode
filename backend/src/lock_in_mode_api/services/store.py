"""What the store sold → Pro passes (ADR 0054).

One rule: whatever happens (someone buys, a renewal, a refund, a webhook, a restore), we ask
RevenueCat "what does this person have now?" and copy the answer into `pro_passes`. So a
webhook that comes twice, late, out of order or from a stranger can't give or take Pro: it
only makes us look. There is no other way for a store pass to exist.

    app bought something   POST /me/pro/refresh ┐
    RevenueCat's webhook   POST /webhooks/...   ├→ sync(user) → pro_passes
    a renewal we missed    GET /me/pro          ┘

.NET: an application service that reconciles a table with an external system (idempotent).
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.revenuecat import Period, RevenueCat
from lock_in_mode_api.models import ProPass, User
from lock_in_mode_api.models.enums import ProPlan, ProSource
from lock_in_mode_api.services import events

logger = logging.getLogger(__name__)

# The subscription's id in Google Play. Its base plans are called "yearly" and "monthly".
# Stores without base plans (RevenueCat's Test Store, later the App Store) have one product
# per plan: "lock_in_pro_yearly" and "lock_in_pro_monthly".
PRODUCT = "lock_in_pro"

# A renewal we haven't heard about: look again at most every CHECK_EVERY, for LOOK_FOR.
CHECK_EVERY = timedelta(minutes=10)
LOOK_FOR = timedelta(days=3)
_A_MOMENT = timedelta(seconds=1)


def plan_of(product: str, plan: str | None) -> ProPlan | None:
    """Which of our plans this is; None: not something that gives Pro."""
    name, _, joined = product.partition(":")  # some places write "lock_in_pro:yearly"
    if name == PRODUCT:
        value = plan or joined
    else:
        value = name.removeprefix(f"{PRODUCT}_") if name.startswith(f"{PRODUCT}_") else ""
    return next((p for p in ProPlan if p.value == value), None)


def _source(kind: str) -> ProSource:
    if kind == "trial":
        return ProSource.TRIAL
    # The only discounted first periods we sell are the founding members' (deploy.md §11).
    return ProSource.FOUNDING if kind == "intro" else ProSource.STORE


async def sync(session: AsyncSession, store: RevenueCat, user_id: uuid.UUID) -> None:
    """Make this user's store passes match what RevenueCat says now. Commits.
    Raises StoreUnavailableError with nothing changed."""
    # Give the database connection back while we wait for another company's server.
    await session.commit()
    customer = await store.customer(user_id)

    # Lock the person's row: two syncs at once take turns, and someone erased in the
    # meantime is simply nobody.
    here = await session.scalar(
        select(User.id).where(User.id == user_id).with_for_update(key_share=True)
    )
    if here is None:
        await session.commit()
        return

    owned: list[str] = []
    for period in customer.periods:
        plan = plan_of(period.product, period.plan)
        if plan is None:
            logger.warning("Unknown product from the store: %s / %s", period.product, period.plan)
            continue
        if period.sandbox and not settings.revenuecat_sandbox:
            continue
        owned.append(f"{PRODUCT}:{plan.value}")
        await _save(session, user_id, plan, period, customer.asked_at)

    # Something running that they no longer have: moved to another account with "Restore
    # purchases", or changed from monthly to yearly.
    at = customer.asked_at
    await session.execute(
        update(ProPass)
        .where(
            ProPass.user_id == user_id,
            ProPass.store_product.is_not(None),
            ProPass.store_product.not_in(owned),
            ProPass.ends_at > at,
            ProPass.checked_at <= at,
        )
        .values(
            ends_at=func.greatest(at, ProPass.starts_at + _A_MOMENT), renews=False, checked_at=at
        )
    )
    await session.commit()


async def _save(
    session: AsyncSession, user_id: uuid.UUID, plan: ProPlan, period: Period, at: datetime
) -> None:
    source = _source(period.kind)
    product = f"{PRODUCT}:{plan.value}"
    first = not await session.scalar(
        select(
            select(ProPass.id)
            .where(
                ProPass.user_id == user_id,
                ProPass.store_product == product,
                (ProPass.source == ProSource.TRIAL)
                if source is ProSource.TRIAL
                else (ProPass.source != ProSource.TRIAL),
            )
            .exists()
        )
    )
    ends_at = period.expires_at
    if period.refunded_at is not None:
        ends_at = min(ends_at, period.refunded_at)
    values = {
        "source": source,
        # A pass can't end before it starts, not even one refunded at once.
        "ends_at": max(ends_at, period.starts_at + _A_MOMENT),
        "renews": not period.cancelled and period.refunded_at is None,
        "payment_failed": period.payment_failed,
        "checked_at": at,
    }
    await session.execute(
        insert(ProPass)
        .values(user_id=user_id, store_product=product, starts_at=period.starts_at, **values)
        .on_conflict_do_update(
            constraint="uq_pro_passes_period",
            set_=values,
            where=ProPass.checked_at <= at,  # older news never overwrites newer
        )
    )
    if first:
        await events.pro_started(session, user_id, plan, source)


async def renewal_due(session: AsyncSession, user_id: uuid.UUID) -> bool:
    """Their Pro should have renewed by now and nobody told us (webhooks can fail)."""
    found: uuid.UUID | None = await session.scalar(
        select(ProPass.id)
        .where(
            ProPass.user_id == user_id,
            ProPass.renews.is_(True),
            ProPass.ends_at <= func.now(),
            ProPass.ends_at > func.now() - LOOK_FOR,
            ProPass.checked_at < func.now() - CHECK_EVERY,
            # Not one that a newer period already followed.
            ~select(ProPass.id)
            .where(ProPass.user_id == user_id, ProPass.store_product.is_not(None))
            .where(ProPass.ends_at > func.now())
            .correlate(None)
            .exists(),
        )
        .limit(1)
    )
    return found is not None


async def known(session: AsyncSession, ids: set[uuid.UUID]) -> list[uuid.UUID]:
    """Which of these are our users (a webhook may name people erased since)."""
    return list(await session.scalars(select(User.id).where(User.id.in_(ids)).order_by(User.id)))
