"""Ads for free accounts (ADR 0062)."""

from pydantic import BaseModel, Field


class AdUnits(BaseModel):
    """Google's name for each place an ad can show. None: no ad there."""

    full_screen: str | None = Field(description="After a finished workout, on the way Home.")
    card: str | None = Field(description="A card on Your progress and Your workouts.")
    video: str | None = Field(description="Watched by choice, to change one more workout.")


class AdsRead(BaseModel):
    running: bool = Field(description="Free accounts get ads now, so Pro may say it has none.")
    units: AdUnits | None = Field(description="None: no ads for this person.")
