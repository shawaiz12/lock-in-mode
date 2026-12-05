"""GET / PUT /me/buddy (ADR 0038): who the user trains with and the buddy's build stage."""

from typing import Literal

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import Buddy


class BuddyRead(BaseModel):
    """What Home's world card draws. The build follows kept weeks, never the user's body."""

    enabled: bool = Field(
        description="False: the character is switched off (BUDDY_ENABLED); show the plain card."
    )
    buddy: Buddy | None = Field(
        description='"him" (Mr. Locked-In) or "her" (Ms. Locked-In). null: not picked yet.'
    )
    stage: int = Field(ge=1, le=3, description="1 Slim or Chubby, 2 Athletic, 3 Buff.")
    path: Literal["lean", "chubby"] = Field(
        description='The stage-1 body: "chubby" for the fat-loss goal, else "lean".'
    )
    kept_weeks: int = Field(description="Kept weeks in total (2+ workouts); gaps never reset it.")
    next_stage_at: int | None = Field(
        description="Kept weeks that earn the next stage (4, then 12). null at the last stage."
    )
    win_back_left: int = Field(
        description="After a long break: workouts left to win the dropped stage back (0: none). "
        "Never shown as a loss; the app stays quiet about it."
    )


class BuddyMoment(BaseModel):
    """What the buddy celebrates on the finish screen (ADR 0039). The app plays the biggest
    one: comeback > new stage > level-up > new best > a calm, proud stand."""

    buddy: Buddy | None = Field(description="Who they train with; null: not picked yet.")
    path: Literal["lean", "chubby"]
    stage_before: int = Field(ge=1, le=3, description="The stage shown before this workout.")
    stage_after: int = Field(
        ge=1, le=3, description="After it. Higher: the new-stage reveal. Never lower here."
    )
    won_back: bool = Field(
        description="The stage came back after a long break (3 workouts): the same reveal, "
        "with 'muscle memory' words. The drop itself is never shown."
    )
    comeback: bool = Field(
        description="The first workout after 14+ days away (the comeback system's bands): "
        "the welcome-back moment. Never names the gap."
    )


class BuddyWrite(BaseModel):
    buddy: Buddy
