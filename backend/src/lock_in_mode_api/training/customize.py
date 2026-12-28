"""Changing a workout yourself (ADR 0057). Pure: no database.

Free: one workout, once. Lock In Pro: kept for every week, saved per day of their plan
("every Push day") as plain items, and put into each block when it's built.

The app still does its part around what they pick: the warm-up and cool-down follow the
muscles, the minutes are counted again, the recovery week stays lighter, and an exercise
that hurt gets a stand-in. Three kinds of rows stay as they are: the strength test, a skill
track's practice and a finisher (each has its own rules and its own screen).
"""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Self

from lock_in_mode_api.models.enums import Caution, MovementSlot, SessionKind, WorkoutFormat
from lock_in_mode_api.training import sessions
from lock_in_mode_api.training.exercise_rules import can_do, cautions
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import (
    LEVEL_MAX_DIFFICULTY,
    BuildInputs,
    ExerciseInfo,
    PlannedExercise,
    Workout,
)
from lock_in_mode_api.training.swaps import replacement
from lock_in_mode_api.training.templates import STRENGTH_KINDS

MOST_EXERCISES = 12
MOST_SETS = 10
NOT_STRENGTH = frozenset({MovementSlot.CONDITIONING, MovementSlot.WARM_UP, MovementSlot.COOL_DOWN})


@dataclass(frozen=True)
class Item:
    """One exercise of a kept workout, as saved in profiles.kept_workouts."""

    slug: str
    sets: int
    reps_min: int | None
    reps_max: int | None
    seconds: int | None
    rest_seconds: int
    group: int

    def to_json(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "sets": self.sets,
            "reps_min": self.reps_min,
            "reps_max": self.reps_max,
            "seconds": self.seconds,
            "rest_seconds": self.rest_seconds,
            "group": self.group,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Self:
        return cls(**data)

    @classmethod
    def of(cls, e: PlannedExercise) -> Self:
        return cls(e.slug, e.sets, e.reps_min, e.reps_max, e.seconds, e.rest_seconds, e.group)


type Kept = Mapping[str, Sequence[Item]]


def kept_from_json(saved: Mapping[str, Sequence[Mapping[str, Any]]] | None) -> Kept:
    return {day: [Item.from_json(i) for i in items] for day, items in (saved or {}).items()}


def day_key(kind: SessionKind, letter: str, title: str) -> str:
    """Which day of their plan a workout is: "push", "upper:A", or a day of their own split
    by what it trains, "custom:Chest and triceps". The same day next week or in the next
    block has the same key."""
    if kind == SessionKind.CUSTOM:
        return f"{kind.value}:{title}"
    return f"{kind.value}:{letter}" if letter else kind.value


def can_change(kind: SessionKind) -> bool:
    """Strength days. Cardio, HIIT and mobility run on timing rules of their own."""
    return kind in STRENGTH_KINDS


def locked(e: PlannedExercise) -> bool:
    return e.test or e.track is not None or e.burnout


# --- what they can pick ---------------------------------------------------------------------


def choosable(
    answers: BuildInputs, library: Sequence[ExerciseInfo], excluded: Collection[str]
) -> dict[str, ExerciseInfo]:
    """Every strength exercise their kit allows. Wider than the plan's own list: a sore
    knee or shoulder is a warning here, not a no. Still a no: jumping after a "yes" on the
    safety check, and what they swapped out because it hurt (until they bring it back)."""
    return {
        e.slug: e
        for e in library
        if e.movement_slot not in NOT_STRENGTH
        and e.slug not in excluded
        and can_do(e, answers)
        and Caution.LOW_INTENSITY not in cautions(e, answers)
    }


def is_hard(answers: BuildInputs, exercise: ExerciseInfo) -> bool:
    """Above what the plan would give their level: said, never blocked."""
    return exercise.difficulty > LEVEL_MAX_DIFFICULTY[answers.level]


# --- putting a workout together -------------------------------------------------------------


def arrange(items: Sequence[PlannedExercise], fmt: WorkoutFormat) -> list[PlannedExercise]:
    """In order, with the groups counted again: a pair stays a pair while both halves are
    there and next to each other, a circuit stays one round. A skill track comes first and
    a finisher last, always."""
    ordered = sorted(items, key=lambda e: 0 if e.track is not None else 2 if e.burnout else 1)
    if fmt == WorkoutFormat.CIRCUIT:
        return [replace(e, group=0) for e in ordered]
    result: list[PlannedExercise] = []
    group = -1
    previous: PlannedExercise | None = None
    for e in ordered:
        together = (
            previous is not None
            and e.group >= 0  # new ones have none: they stand alone
            and e.group == previous.group
        )
        group += not together
        previous = e
        result.append(replace(e, group=group))
    return result


def apply(
    workout: Workout,
    kept: Kept,
    answers: BuildInputs,
    picker: Picker,
    library: Sequence[ExerciseInfo],
) -> Workout:
    """A generated workout with their own exercises in it, if they keep that day. Never the
    strength test: it places them. An exercise they can't do now (it hurt, or their kit
    changed) gets the best stand-in; if nothing is left, the plan's own workout stays."""
    items = kept.get(day_key(workout.kind, workout.letter, workout.title))
    if not items or any(e.test for e in workout.exercises):
        return workout
    allowed = choosable(answers, library, picker.excluded)
    everything = {e.slug: e for e in library}
    used = {i.slug for i in items}
    main: list[PlannedExercise] = []
    circuit = workout.format == WorkoutFormat.CIRCUIT
    for item in items:
        exercise = allowed.get(item.slug)
        if exercise is None and item.slug in everything:
            exercise = replacement(picker, everything[item.slug], used)
        if exercise is None:
            continue
        used.add(exercise.slug)
        planned = replace(
            sessions.suggest(answers, exercise, recovery=False),
            sets=item.sets,
            reps_min=item.reps_min,
            reps_max=item.reps_max,
            seconds=item.seconds,
            rest_seconds=item.rest_seconds,
            group=item.group,
            own_pick=True,
        )
        main.append(sessions.lighter(planned) if workout.recovery else planned)
    if not main:
        return workout
    if circuit:  # one number of rounds for everyone
        main = [replace(e, sets=main[0].sets) for e in main]
    own_rules = [replace(e, group=-1) for e in workout.exercises if locked(e)]
    return sessions.with_main(
        answers, workout, arrange([*own_rules, *main], workout.format), picker
    )


# --- friendly notes -------------------------------------------------------------------------


def _sets_per_muscle(
    main: Sequence[PlannedExercise], library: Mapping[str, ExerciseInfo]
) -> Counter[str]:
    found: Counter[str] = Counter()
    for e in main:
        exercise = library.get(e.slug)
        if exercise is not None and exercise.primary_muscle is not None:
            found[exercise.primary_muscle.value] += e.sets
    return found


def tips(
    before: Workout,
    after: Workout,
    library: Mapping[str, ExerciseInfo],
    wanted: int | None,
    weekly_cap: float,
) -> list[str]:
    """Said next to the workout, never in the way: longer than they asked for, or more for
    one muscle in a day than their level needs in a whole week (KB section 3). Only for what
    their change added: the plan's own long day is no reason to warn them."""
    found = []
    minutes = after.total_minutes
    if wanted is not None and minutes > max(wanted, before.total_minutes):
        found.append(f"About {minutes} minutes. You asked for {wanted}.")
    was, now = (_sets_per_muscle(w.exercises, library) for w in (before, after))
    for muscle, sets in now.most_common(1):
        if sets > max(weekly_cap, was[muscle]):
            found.append(
                f"{sets} sets for {muscle} in one workout. At your level "
                f"{weekly_cap:.0f} in a whole week is plenty."
            )
    return found
