"""GET / PUT /me/buddy (ADR 0038): who the user trains with and the buddy's build stage."""

from typing import Literal

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import Buddy, BuddyBand, BuddyTee


class BuddyLook(BaseModel):
    """What the buddy wears (ADR 0045). The app holds the paint for each colour."""

    band: BuddyBand = Field(
        description="His headband or her scrunchie (with the wristband, sneaker stripe and her "
        'earrings). "gold" is the usual look.'
    )
    tee: BuddyTee = Field(description='The tee. "orange" (the brand colour) is the usual look.')


class WardrobeBand(BaseModel):
    id: BuddyBand
    how: Literal["usual", "earned", "pro"] = Field(
        description="usual: everyone. earned: free once `earned_at` kept weeks are reached, kept "
        "for good. pro: Lock In Pro."
    )
    earned_at: int | None = Field(description="Kept weeks that earn it (earned only).")
    unlocked: bool = Field(description="False: the app lets them try it on, not save it.")


class WardrobeTee(BaseModel):
    id: BuddyTee
    how: Literal["usual", "earned", "pro"]
    earned_at: int | None
    unlocked: bool


class Wardrobe(BaseModel):
    """Every colour in the app's order: the usual one, the earned ones, then Pro's."""

    bands: list[WardrobeBand]
    tees: list[WardrobeTee]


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
    look: BuddyLook = Field(
        description="What to draw now. A saved colour that's locked again (Pro ended) comes back "
        "as the usual look, quietly; the saved choice returns with Pro."
    )
    wardrobe: Wardrobe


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


class BuddyLookWrite(BaseModel):
    """PUT /me/buddy/look: wear these. Both are sent; the usual colours are always allowed."""

    band: BuddyBand
    tee: BuddyTee
