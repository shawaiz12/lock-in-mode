"""Lifetime totals (ADR 0053): GET /me/totals and the finish screen's count."""

from pydantic import BaseModel, Field


class TotalsRead(BaseModel):
    """Everything so far. Finished workouts only, so a number is never taken back."""

    workouts: int = Field(description="Trained workouts: finished with a ticked set.")
    sets: int = Field(description="Sets ticked in finished workouts.")
    weeks_kept: int = Field(
        description="Kept weeks in total, not in a row (the buddy grows with the same number)."
    )


class LifetimeMoment(BaseModel):
    """Which workout this was, of all they've ever done."""

    workout_number: int = Field(description="1 = their first trained workout.")
    milestone: bool = Field(description="A round number (10, 25, 50, then every 50).")
