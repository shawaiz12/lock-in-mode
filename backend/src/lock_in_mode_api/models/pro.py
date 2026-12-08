"""Lock In Pro (ADR 0041).

pro_passes   one row per stretch of Pro: a store trial, a paid subscription, a founding
             member's first year, or a promo given by hand. Someone is Pro while any of
             their passes is running (`starts_at <= now < ends_at`, or no end).

Rows are added, never edited into something else: a renewal from the store is a new row
(or a later `ends_at` on the same one, decided with billing), so the history of how
someone got Pro stays readable. Erased with the account (CASCADE) and in "Download my
data". Nothing that was free before Pro reads this table (ADR 0041: free stays free).
"""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from lock_in_mode_api.models.base import Base, enum_column
from lock_in_mode_api.models.enums import ProSource


class ProPass(Base):
    __tablename__ = "pro_passes"
    __table_args__ = (
        CheckConstraint("ends_at IS NULL OR ends_at > starts_at", name="ends_after_start"),
        # Only a hand-given promo may run with no end: everything bought runs out.
        CheckConstraint("ends_at IS NOT NULL OR source = 'promo'", name="only_promo_without_end"),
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
