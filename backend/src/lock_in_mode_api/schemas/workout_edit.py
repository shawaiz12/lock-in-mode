"""Changing a workout yourself (ADR 0057): what they can pick, a check while they edit, and
saving it for this workout (free once a month, ADR 0061) or for every week (Lock In Pro)."""

import uuid
from datetime import date
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from lock_in_mode_api.models.enums import Caution, MovementSlot, MuscleGroup, MuscleHead
from lock_in_mode_api.schemas.exercise import ExerciseRef
from lock_in_mode_api.training.customize import MOST_EXERCISES, MOST_SETS


class EditItem(BaseModel):
    """One exercise of the main block, in the order they want it."""

    model_config = ConfigDict(extra="forbid")

    planned_exercise_id: uuid.UUID | None = Field(
        default=None,
        description="The row it comes from, also when they picked another exercise for it. "
        "null: added. The strength test, a skill track and a finisher must come back as they "
        "were; their numbers here are ignored.",
    )
    exercise_id: uuid.UUID
    sets: int = Field(ge=1, le=MOST_SETS, description="Rounds in a circuit: the same for all.")
    reps_min: int | None = Field(default=None, ge=1, le=100)
    reps_max: int | None = Field(default=None, ge=1, le=100)
    seconds: int | None = Field(default=None, ge=5, le=600)
    rest_seconds: int = Field(ge=0, le=600)

    @model_validator(mode="after")
    def _one_target(self) -> Self:
        if (self.reps_min is None) != (self.reps_max is None):
            raise ValueError("Send reps_min and reps_max together")
        if self.reps_min is not None and self.reps_max is not None:
            if self.seconds is not None:
                raise ValueError("Send reps or seconds, not both")
            if self.reps_min > self.reps_max:
                raise ValueError("reps_min can't be more than reps_max")
        return self


class EditCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercises: list[EditItem] = Field(min_length=1, max_length=MOST_EXERCISES)

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        if len({e.exercise_id for e in self.exercises}) != len(self.exercises):
            raise ValueError("Each exercise can be in the workout once")
        rows = [e.planned_exercise_id for e in self.exercises if e.planned_exercise_id]
        if len(set(rows)) != len(rows):
            raise ValueError("Each row can come back once")
        return self


class WorkoutEdit(EditCheck):
    every_week: bool = Field(
        default=False, description="Keep it for this day in every week and block (Pro)."
    )


class EditCheckRead(BaseModel):
    minutes: int = Field(description="The whole workout with these exercises.")
    tips: list[str] = Field(description="Friendly notes. They never stop a save.")


class EditChoice(BaseModel):
    """An exercise they can put in, with the numbers the plan would give it."""

    exercise: ExerciseRef
    muscle: MuscleGroup | None
    heads: list[MuscleHead] = Field(description="Which parts of the muscles it trains.")
    movement: MovementSlot
    is_timed: bool
    hard: bool = Field(description="Harder than the plan would pick at their level.")
    cautions: list[Caution] = Field(description="Sore areas it can bother. A warning, not a no.")
    sets: int
    reps_min: int | None
    reps_max: int | None
    seconds: int | None
    rest_seconds: int


class EditTrains(BaseModel):
    """What an exercise in the workout trains now: offer the same muscles first."""

    exercise_id: uuid.UUID
    muscle: MuscleGroup | None
    heads: list[MuscleHead]
    movement: MovementSlot


class LiveChoices(BaseModel):
    """While they train (ADR 0061): what they can pick instead, or add."""

    circuit: bool = Field(description="Everyone does the same number of rounds.")
    trains: list[EditTrains]
    choices: list[EditChoice] = Field(description="Best first.")


class LivePick(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exercise_id: uuid.UUID = Field(
        description="The exercise in that place now. Another one there: 409 `exercise_changed`."
    )
    pick: uuid.UUID = Field(description="The one they want instead, from `choices`.")


class LiveAdd(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pick: uuid.UUID


class CustomizingRead(BaseModel):
    """May they change a workout (ADR 0061)? Pro always; free: one workout a month."""

    pro: bool
    workout_ids: list[uuid.UUID] = Field(
        description="The workouts open for changes: the one with this month's free change, and "
        "those opened by watching a video. In them, anything goes."
    )
    free_used: bool = Field(description="This month's free change has gone to a workout.")
    videos_left: int = Field(
        description="How many more workouts they can open this month by watching a video."
    )
    next_on: date = Field(description="The day the next free change comes.")


class WorkoutEditRead(BaseModel):
    """The edit screen of one workout. Its rows are `main` of GET /workouts/{id}."""

    can_edit: bool
    why_not: str | None = Field(description="Said when it can't be changed.")
    day: str = Field(description='"Push": the day "every week" is about.')
    can_keep: bool = Field(description="May it be kept for every week (with Pro)?")
    why_not_keep: str | None
    pro: bool
    edited: bool = Field(description="This one workout was changed by them.")
    kept: bool = Field(description="This day is kept their way every week, now.")
    circuit: bool = Field(description="Everyone does the same number of rounds.")
    trains: list[EditTrains]
    choices: list[EditChoice] = Field(description="Best first. Empty when it can't be changed.")
