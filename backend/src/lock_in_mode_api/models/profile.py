import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, false, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lock_in_mode_api.models.base import Base, enum_column
from lock_in_mode_api.models.enums import (
    Buddy,
    BuddyBand,
    BuddyPath,
    BuddyTee,
    FitnessLevel,
    Focus,
    Goal,
    Location,
    RoutineKind,
    ShoulderDay,
)

# Session lengths a user can pick. NULL in the column means "no limit" (ADR 0012).
SESSION_MINUTES = (10, 20, 30, 45, 60, 75, 90)


class Profile(Base):
    """Onboarding answers (ADR 0012). One row per user, created by PUT /me/profile."""

    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("days_per_week BETWEEN 2 AND 6", name="days_per_week_range"),
        CheckConstraint(
            "minutes_per_session IS NULL OR minutes_per_session IN "
            f"({', '.join(map(str, SESSION_MINUTES))})",
            name="minutes_per_session_allowed",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    goal: Mapped[Goal] = mapped_column(enum_column(Goal))
    level: Mapped[FitnessLevel] = mapped_column(enum_column(FitnessLevel))
    location: Mapped[Location] = mapped_column(enum_column(Location))
    equipment: Mapped[list[str]] = mapped_column(
        ARRAY(String(30)), default=list, server_default="{}"
    )
    limits: Mapped[list[str]] = mapped_column(ARRAY(String(30)), default=list, server_default="{}")
    days_per_week: Mapped[int]
    # None = no limit: the plan generator fills the template without trimming it.
    minutes_per_session: Mapped[int | None]
    women_home_track: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Used only when the user qualifies for a bro split (services/profile.py).
    prefers_bro_split: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Used only when the routine is push pull legs.
    shoulder_day: Mapped[ShoulderDay] = mapped_column(
        enum_column(ShoulderDay), default=ShoulderDay.PUSH, server_default=ShoulderDay.PUSH.value
    )
    obstacles: Mapped[list[str]] = mapped_column(
        ARRAY(String(30)), default=list, server_default="{}"
    )
    # Set only by POST /me/safety-screen. The raw answers are never stored.
    needs_low_intensity: Mapped[bool] = mapped_column(default=False, server_default=false())
    safety_screened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set once by POST /me/pact (ADR 0036): the Lock In pact, the last onboarding step.
    pact_signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set by PUT /me/buddy (ADR 0038): Mr. or Ms. Locked-In. None until they pick on Home.
    # Not an onboarding answer, so PUT /me/profile never touches it.
    buddy: Mapped[Buddy | None] = mapped_column(enum_column(Buddy))
    # The buddy's starting body, kept (ADR 0043). None: it follows the goal, as it always
    # did. Set once, when the goal changes to one with the other body after the first
    # trained workout, so the buddy they started with never changes shape.
    buddy_path: Mapped[BuddyPath | None] = mapped_column(enum_column(BuddyPath))
    # The buddy's look, saved in the wardrobe (ADR 0045). None: the usual look (gold band,
    # orange tee). Kept when Pro ends: the app quietly draws the usual look for an item that's
    # locked again, and the saved one comes back with Pro.
    buddy_band: Mapped[BuddyBand | None] = mapped_column(enum_column(BuddyBand))
    buddy_tee: Mapped[BuddyTee | None] = mapped_column(enum_column(BuddyTee))
    # The focus picked for the next blocks (ADR 0046, Pro). None: balanced. Used when a block
    # is BUILT, never mid-block; kept when Pro ends (blocks are then built balanced) and used
    # again with Pro. Not a plan answer: changing it never rebuilds the current block.
    focus: Mapped[Focus | None] = mapped_column(enum_column(Focus))
    # ADR 0047: a split they picked (None: ours, chosen from their answers). A ready-made one
    # is free; CUSTOM = their own days below (Lock In Pro when a block is built). Both are plan
    # answers: changing them starts a new block. Kept when Pro ends or answers change; used
    # again whenever they fit.
    split: Mapped[RoutineKind | None] = mapped_column(enum_column(RoutineKind))
    custom_split: Mapped[list[list[str]] | None] = mapped_column(JSONB)  # areas per day
    # ADR 0050: their finishers (Lock In Pro), a move per day they turned one on:
    # {"chest+triceps": "push-up"} (training/finishers.py day_key). Built in while Pro; kept
    # when Pro ends. Not a plan answer: saving rebuilds the workouts still to do.
    finishers: Mapped[dict[str, str] | None] = mapped_column(JSONB)
    # ADR 0057: workouts they changed for every week (Lock In Pro), one per day of their plan:
    # {"push": [{"slug": "...", "sets": 3, ...}]} (training/customize.py). Built in while Pro;
    # kept when Pro ends. Not a plan answer: saving rebuilds the workouts still to do.
    kept_workouts: Mapped[dict[str, list[dict[str, Any]]] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
