"""Deeper progress (ADR 0041): GET /me/history (everyone), and one lift's history and the
block trends (Pro). Built from the same rules as the finish screen's new bests."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from lock_in_mode_api.schemas.exercise import ExerciseRef

type Measure = Literal["weight", "help", "reps", "seconds"]

MEASURE = (
    'How it\'s measured: "weight" (kg, the heaviest set), "help" (kg of '
    'help on an assisted machine, the least: less is better), "reps" (the most reps in a set '
    'without weight) or "seconds" (the longest hold).'
)


class ExerciseProgress(BaseModel):
    """One row of the list: the first workout's top set and the best so far."""

    exercise: ExerciseRef
    measure: Measure = Field(description=MEASURE)
    first: float = Field(description="The top set of the first workout with it.")
    best: float = Field(description="The best set ever, in the same measure.")
    workouts: int = Field(description="Workouts it was trained in.")
    last_trained_at: datetime


class HistoryRead(BaseModel):
    """Every exercise trained so far (main part and finishers), most recently trained
    first. Free for everyone; tapping one opens its history, which is Pro."""

    pro: bool = Field(description="Pro is running: the history and block trends are open.")
    exercises: list[ExerciseProgress]


class HistoryPoint(BaseModel):
    finished_at: datetime
    value: float = Field(description="The workout's top set, in the exercise's measure.")
    sets: int
    volume: float = Field(
        description="All the work in the measure: kg × reps, every rep, or every second."
    )


class BestRead(BaseModel):
    at: datetime
    kind: Measure = Field(description="Which kind of best, as on the finish screen.")
    value: float
    previous: float


class ExerciseHistory(BaseModel):
    """One lift over time (Pro): a point per workout and every new best as it happened."""

    exercise: ExerciseRef
    measure: Measure = Field(description=MEASURE)
    points: list[HistoryPoint] = Field(description="Oldest first.")
    bests: list[BestRead] = Field(description="Every new best, oldest first.")


class BlockTrend(BaseModel):
    block: int
    started_at: datetime
    current: bool = Field(description="The block being trained now.")
    workouts_planned: int
    workouts: int = Field(description="Workouts trained in it.")
    sets: int
    reps: int
    volume_kg: float = Field(description="kg × reps over every set with a weight.")
    hold_seconds: int
    bests: int = Field(description="New bests made in it.")


class BlocksRead(BaseModel):
    """How each training block compares (Pro), block 1 first."""

    blocks: list[BlockTrend]
