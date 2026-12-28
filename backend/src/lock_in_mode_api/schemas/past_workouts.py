"""Every past workout, set by set (ADR 0056): GET /me/workouts, one of them, and fixing a
wrong number in it. Free for everyone."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import Feedback, WorkoutPart
from lock_in_mode_api.schemas.exercise import ExerciseRef
from lock_in_mode_api.schemas.session import NewBest, SetValues


class PastWorkout(BaseModel):
    """One row of the list."""

    workout_id: uuid.UUID
    title: str
    block: int
    week: int
    finished_at: datetime
    minutes: int | None = Field(
        description="From start to finish. null when that was over 4 hours: it was left "
        "open and finished later, so the number would mean nothing."
    )
    sets: int = Field(description="Every set ticked, warm-up and extra sets included.")
    volume_kg: float = Field(description="kg × reps over every set with a weight.")


class PastWorkouts(BaseModel):
    """Finished workouts with at least one ticked set, newest first."""

    workouts: list[PastWorkout]
    next: uuid.UUID | None = Field(
        description="Send it as `before` for the next page. null: that was the last one."
    )


class PastSet(BaseModel):
    set_number: int
    reps: int | None
    weight_kg: float | None
    seconds: int | None


class PastSetFix(SetValues):
    """The right numbers for a set of a finished workout: they replace what was there."""


class PastExercise(BaseModel):
    planned_exercise_id: uuid.UUID
    part: WorkoutPart
    exercise: ExerciseRef
    weighted: bool = Field(description="Done with a weight: offer kg when fixing a set.")
    weight_step: float = Field(description="One press of − / + on the weight, in kg.")
    sets: list[PastSet]


class PastWorkoutDetail(PastWorkout):
    feedback: Feedback | None
    exercises: list[PastExercise] = Field(
        description="In the order of the workout. Only what was ticked."
    )
    new_bests: list[NewBest] = Field(description="Bests made in it, from the sets as they are now.")
