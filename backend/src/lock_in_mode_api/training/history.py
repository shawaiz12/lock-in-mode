"""Deeper progress (ADR 0041, a Pro feature): one exercise over time, every best as it
happened, and how each training block compares. Pure, no database.

It reuses the finish screen's rules (training/bests.py), so the history can never disagree
with what was celebrated: the same "best of a workout", the same "only against workouts
finished BEFORE", the same one best per exercise per workout, weight first.

Each exercise is drawn by one measure, picked from everything ever logged for it:
- weight: it was ever lifted with a weight → the heaviest set of each workout;
- help: an assisted machine → the least help in each workout (less is better);
- reps: done without weight → the most reps in one set;
- seconds: a hold → the longest hold.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import groupby

from lock_in_mode_api.training.bests import Best, BestKind, SetValues, best_of, merge, new_best

type Measure = BestKind


@dataclass(frozen=True)
class WorkoutSets:
    """One finished workout's sets of one exercise (main part and finishers only)."""

    finished_at: datetime
    sets: Sequence[SetValues]


@dataclass(frozen=True)
class Point:
    """One workout on the graph."""

    finished_at: datetime
    value: float  # the workout's top set, in the exercise's measure
    sets: int
    # All the work in the measure: kg × reps (weight), every rep (reps, help), every second.
    volume: float


@dataclass(frozen=True)
class BestStep:
    """A new best, as the finish screen showed it: "New best: 14 push-ups (was 12)"."""

    at: datetime
    kind: BestKind
    value: float
    previous: float


@dataclass(frozen=True)
class BlockTotals:
    block: int
    workouts: int
    sets: int
    reps: int
    volume_kg: float  # kg × reps over the sets with a weight
    hold_seconds: int
    bests: int


def measure_of(workouts: Iterable[WorkoutSets]) -> Measure | None:
    """None: nothing usable was logged (no weight, reps or seconds at all)."""
    sets = [s for w in workouts for s in w.sets]
    if any(s.weight_kg is not None for s in sets):
        return "weight"
    if any(s.help_kg is not None for s in sets):
        return "help"
    if any(s.reps is not None for s in sets):
        return "reps"
    if any(s.seconds is not None for s in sets):
        return "seconds"
    return None


def value_of(best: Best, measure: Measure) -> float | None:
    match measure:
        case "weight":
            return best.weight_kg
        case "help":
            return best.help_kg
        case "reps":
            return None if best.reps is None else float(best.reps)
        case "seconds":
            return None if best.seconds is None else float(best.seconds)


def _volume(sets: Iterable[SetValues], measure: Measure) -> float:
    match measure:
        case "weight":
            return sum(s.weight_kg * s.reps for s in sets if s.weight_kg is not None and s.reps)
        case "help":  # nothing is lifted but themselves: every rep
            return float(sum(s.reps for s in sets if s.help_kg is not None and s.reps))
        case "reps":
            return float(sum(s.reps for s in sets if s.weight_kg is None and s.reps))
        case "seconds":
            return float(sum(s.seconds for s in sets if s.seconds))


def points(workouts: Iterable[WorkoutSets], measure: Measure) -> list[Point]:
    """One point per workout, oldest first. A workout with nothing in this measure (a
    bodyweight day of a weighted lift) is left out rather than drawn as a zero."""
    found = []
    for workout in sorted(workouts, key=lambda w: w.finished_at):
        value = value_of(best_of(workout.sets), measure)
        if value is None:
            continue
        found.append(
            Point(
                finished_at=workout.finished_at,
                value=value,
                sets=len(workout.sets),
                volume=round(_volume(workout.sets, measure), 2),
            )
        )
    return found


def best_steps(workouts: Iterable[WorkoutSets]) -> list[BestStep]:
    """Every new best, oldest first. Workouts finished at the same moment (synced together
    after a weekend offline) don't count against each other, exactly as on their finish
    screens; the first time a move is done is never a best."""
    steps: list[BestStep] = []
    before = Best()
    ordered = sorted(workouts, key=lambda w: w.finished_at)
    for at, batch in groupby(ordered, key=lambda w: w.finished_at):
        bests = [best_of(w.sets) for w in batch]
        for best in bests:
            found = new_best(best, before)
            if found is not None:
                steps.append(BestStep(at, *found))
        for best in bests:
            before = merge(before, best)
    return steps


def block_totals(
    sets: Iterable[tuple[int, str, SetValues]], bests_by_workout: dict[str, int]
) -> list[BlockTotals]:
    """Per block, in block order. `sets`: (block number, workout key, the set);
    `bests_by_workout`: new bests each workout made (training.bests.new_best_counts)."""
    workouts: dict[int, set[str]] = {}
    totals: dict[int, list[float]] = {}
    for block, workout, values in sets:
        workouts.setdefault(block, set()).add(workout)
        t = totals.setdefault(block, [0, 0, 0.0, 0])
        t[0] += 1
        t[1] += values.reps or 0
        if values.weight_kg is not None and values.reps:
            t[2] += values.weight_kg * values.reps
        t[3] += values.seconds or 0
    return [
        BlockTotals(
            block=block,
            workouts=len(workouts[block]),
            sets=int(t[0]),
            reps=int(t[1]),
            volume_kg=round(t[2], 2),
            hold_seconds=int(t[3]),
            bests=sum(bests_by_workout.get(w, 0) for w in workouts[block]),
        )
        for block, t in sorted(totals.items())
    ]
