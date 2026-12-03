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


class BuddyWrite(BaseModel):
    buddy: Buddy
