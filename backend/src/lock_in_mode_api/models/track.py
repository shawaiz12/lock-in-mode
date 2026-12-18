"""Skill tracks (ADR 0048, Lock In Pro).

skill_tracks   one row per track a user has started: the step they're on, whether it's
               running now (at most two are), when this step started (hits count from
               then) and when the track was finished. Stopping keeps the row, so progress
               comes back when they start it again. Erased with the account (CASCADE) and
               in "Download my data".
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from lock_in_mode_api.models.base import Base, enum_column
from lock_in_mode_api.models.enums import SkillTrack


class SkillTrackProgress(Base):
    __tablename__ = "skill_tracks"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    track: Mapped[SkillTrack] = mapped_column(enum_column(SkillTrack), primary_key=True)
    step: Mapped[str] = mapped_column(String(80))  # the exercise slug of the current step
    active: Mapped[bool] = mapped_column(default=True, server_default=false())
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    step_started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
