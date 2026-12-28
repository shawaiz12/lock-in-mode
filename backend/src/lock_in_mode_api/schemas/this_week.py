""" "This week is different" (ADR 0055): one week of the block changed to fit."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from lock_in_mode_api.models.enums import FitSplit
from lock_in_mode_api.training.fit import MAX_WORKOUTS


class WeekSession(BaseModel):
    title: str
    minutes: int


class WeekOption(BaseModel):
    """One way to spend those workouts."""

    split: FitSplit
    sessions: list[WeekSession] = Field(description="In the order the queue would serve them.")


class WeekChoice(BaseModel):
    workouts: int = Field(description="Workouts from now to the end of the week.")
    options: list[WeekOption] = Field(description="The recommended one first.")


class ThisWeekRead(BaseModel):
    week_start: date = Field(description="Monday of the week this is about.")
    next_week: bool = Field(
        description="No room left this calendar week (trained today, a Sunday): this is about "
        "the week that starts next."
    )
    done: int = Field(description="Workouts already trained in that week.")
    planned: int = Field(description="Workouts planned in that week now, `done` included.")
    usual: int = Field(description="Their days a week, untouched by any of this.")
    split: FitSplit | None = Field(description="What the week was changed to. null: as planned.")
    can_undo: bool = Field(
        description="Changed, and none of its workouts started: DELETE brings the normal week back."
    )
    choices: list[WeekChoice] = Field(
        description="For each number of workouts that still fits, what they could be."
    )


class ThisWeekWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workouts: int = Field(ge=1, le=MAX_WORKOUTS, description="Workouts from now on this week.")
    split: FitSplit | None = Field(default=None, description="null: the recommended one.")
