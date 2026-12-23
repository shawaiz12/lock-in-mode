"""Lock In Pro (ADR 0041).

pro_passes   one row per stretch of Pro: a store trial, a paid subscription, a founding
             member's first year, or a promo given by hand. Someone is Pro while any of
             their passes is running (`starts_at <= now < ends_at`, or no end).

Rows are added, never edited into something else: every period the store starts (the trial,
each paid year or month) is its own row, so the history of how someone got Pro stays
readable. Only that period's own end can move: extra days while a card is retried, a refund.
The store's rows are a copy of what RevenueCat says (ADR 0054, services/store.py). Erased
with the account (CASCADE) and in "Download my data". Nothing that was free before Pro reads
this table (ADR 0041: free stays free).
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from lock_in_mode_api.models.base import Base, enum_column
from lock_in_mode_api.models.enums import ProSource


class ProPass(Base):
    __tablename__ = "pro_passes"
    __table_args__ = (
        CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="ends_after_start"),
        # Only a hand-given promo may run with no end: everything bought runs out.
        CheckConstraint("ends_at IS NOT NULL OR source = 'promo'", name="only_promo_without_end"),
        # One row per period the store started, however often RevenueCat tells us about it.
        # A promo has no product, and NULLs never clash.
        UniqueConstraint("user_id", "store_product", "starts_at", name="uq_pro_passes_period"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4, server_default=func.gen_random_uuid()
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[ProSource] = mapped_column(enum_column(ProSource))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # NULL: no end (a promo only, see the CHECK above).
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # --- only on what the store sold (NULL on promos) ---
    # "lock_in_pro:yearly" or "lock_in_pro:monthly".
    store_product: Mapped[str | None] = mapped_column(String(64))
    # It will renew by itself: false once they cancelled (Pro still runs to `ends_at`).
    renews: Mapped[bool | None]
    # The store couldn't take the payment and is trying again.
    payment_failed: Mapped[bool | None]
    # When RevenueCat said all this (its clock): older news never overwrites newer.
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
