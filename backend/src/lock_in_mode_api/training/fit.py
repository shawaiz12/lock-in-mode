"""A week that fits (ADR 0055): "I can do 3 workouts this week". Pure.

Life changes a week (a trip, exams, a wedding), not the plan. So one week of the block is
swapped for a week built for the workouts they can do now, and the block carries on as it
was after it. Nothing here touches their answers.

What they can pick (`options`, the first one recommended):

- **What's left**: they already trained this week, and the areas not trained yet fit in the
  workouts they have ("Push is done, 2 left" -> back and biceps, legs).
- 1 workout: full body. 2: full body twice (whole even if one falls through) or upper/lower.
- 3: push pull legs, his pick for people who train more days (their split's days, once
  each), or full body. Without pulling kit or time, or for strength: full body.
- 4 and more: the splits those days allow, ours first (ADR 0047).

Goals whose week has one right shape (lose fat, stamina, stay active), beginners, low
intensity and short sessions get one option: the week the app would build for those days,
so every safety rule still holds.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from typing import Any, Self

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    FitSplit,
    RoutineKind,
    SessionKind,
    SplitArea,
)
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.plan_types import PlanAnswers
from lock_in_mode_api.training.routine import (
    PREFERRED_DAYS,
    SHORT_SESSION_MINUTES,
    SPLIT_GOALS,
    PlannedSession,
    Routine,
    choose_routine,
    deepen,
    ppl_allowed,
    split_options,
)

S = SessionKind
A = SplitArea

MAX_WORKOUTS = 6  # a week always has a rest day (KB section 4)
MIN_PLAN_DAYS = 2  # the fewest days the routine rules know
FEW = 3  # up to this many, the shapes below; more, the ready-made splits
DAYS_IN_WEEK = 7
PUSH = (A.CHEST, A.SHOULDERS, A.TRICEPS)
PULL = (A.BACK, A.BICEPS)
LEGS = (A.LEGS,)


@dataclass(frozen=True)
class FittedWeek:
    """What a week was fitted to, saved with each of its workouts (planned_workouts.fitted)
    so the workouts still waiting can be built again when a swap or a new rung changes them."""

    week_start: date  # the calendar week (its Monday) it was made for
    target: int  # workouts that week in all, trained before it included: the ring's goal
    workouts: int  # workouts it was built with
    split: FitSplit
    trained: tuple[SplitArea, ...]  # areas already trained that week

    def to_json(self, index: int) -> dict[str, Any]:
        """`index`: which workout of the fitted week this row is (from 0)."""
        return {
            "week_start": self.week_start.isoformat(),
            "target": self.target,
            "workouts": self.workouts,
            "split": self.split.value,
            "trained": [a.value for a in self.trained],
            "index": index,
        }

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Self:
        return cls(
            week_start=date.fromisoformat(data["week_start"]),
            target=data["target"],
            workouts=data["workouts"],
            split=FitSplit(data["split"]),
            trained=tuple(SplitArea(a) for a in data["trained"]),
        )


# --- how many fit ------------------------------------------------------------------------


@dataclass(frozen=True)
class Room:
    """How many more workouts this calendar week can hold. None left: it's about next week."""

    most: int
    next_week: bool


def room(today: date, *, done: int, trained_today: bool) -> Room:
    """One workout a day at most, 6 a week, from today (from tomorrow if trained today)."""
    days_left = DAYS_IN_WEEK - today.weekday() - (1 if trained_today else 0)
    most = min(days_left, MAX_WORKOUTS - done)
    return Room(most, False) if most > 0 else Room(MAX_WORKOUTS, True)


# --- what's left of this week ------------------------------------------------------------


def whats_left(trained: Collection[SplitArea], workouts: int) -> tuple[split_rules.Day, ...] | None:
    """The areas not trained yet this week, over exactly `workouts` days: push, pull and legs
    days, put together when there are fewer. None: nothing trained yet, no big muscle left,
    or too few areas left for that many days (then a fresh week is the better one)."""
    if not trained:
        return None
    groups = [[a for a in group if a not in trained] for group in (PUSH, PULL, LEGS)]
    big = [g for g in groups if any(a in split_rules.BIG_AREAS for a in g)]
    if not big:
        return None
    for lone in groups:  # only an arm left of a day: it joins the first one
        if lone and lone not in big:
            big[0] = [*big[0], *lone]
    if len(big) < workouts:
        return None
    while len(big) > workouts:
        big = [[*big[0], *big[1]], *big[2:]]
    return tuple(split_rules.normalize(g) for g in big)


# --- the options and their weeks -----------------------------------------------------------


def _has_choice(answers: PlanAnswers) -> bool:
    minutes = answers.minutes_per_session
    return (
        answers.goal in SPLIT_GOALS
        and answers.level != FitnessLevel.BEGINNER
        and not answers.needs_low_intensity
        and (minutes is None or minutes > SHORT_SESSION_MINUTES)
    )


def _for_days(answers: PlanAnswers, workouts: int) -> PlanAnswers:
    """Their answers with these days. Their own split is for their usual days, so it's left
    out; a ready-made one they picked stays when these days allow it."""
    fewer = replace(answers, days_per_week=max(workouts, MIN_PLAN_DAYS), custom_split=None)
    return fewer if fewer.split in split_options(fewer) else replace(fewer, split=None)


def options(
    answers: PlanAnswers, workouts: int, trained: Collection[SplitArea] = ()
) -> tuple[FitSplit, ...]:
    """The weeks they can pick for this many workouts, the recommended one first."""
    days = _for_days(answers, workouts)
    ours = FitSplit(choose_routine(days).kind.value)
    if not _has_choice(answers):
        return (ours,)
    if workouts > FEW:
        found = [ours, *(FitSplit(k.value) for k in split_options(days))]
    elif workouts == FEW and ppl_allowed(answers):
        found = [FitSplit.PUSH_PULL_LEGS, FitSplit.FULL_BODY]
    elif workouts == MIN_PLAN_DAYS:
        found = [FitSplit.FULL_BODY, FitSplit.UPPER_LOWER]
    else:
        found = [FitSplit.FULL_BODY]
    if whats_left(trained, workouts) is not None:
        found.insert(0, FitSplit.WHATS_LEFT)
    return tuple(dict.fromkeys(found))


def _areas_first(
    sessions: Sequence[PlannedSession], answers: PlanAnswers, trained: Collection[SplitArea]
) -> list[PlannedSession]:
    """Days with nothing trained yet this week go first: legs before a second push."""

    def again(session: PlannedSession) -> bool:
        areas = split_rules.deep_areas(session.kind, answers.shoulder_day)
        return any(a in trained for a in areas)

    return sorted(sessions, key=again)  # sorted() keeps the order of equals


def _routine(kind: RoutineKind, sessions: Sequence[PlannedSession]) -> Routine:
    weekdays = PREFERRED_DAYS.get(len(sessions), (0,))
    return Routine(kind=kind, sessions=tuple(sessions), weekdays=weekdays, reasons=())


def week(
    answers: PlanAnswers, workouts: int, split: FitSplit, trained: Collection[SplitArea] = ()
) -> Routine:
    """One week's sessions for an option from `options` (ValueError for anything else)."""
    if split not in options(answers, workouts, trained):
        raise ValueError(f"{split.value} is not an option for {workouts} workouts")
    if split == FitSplit.WHATS_LEFT:
        left = whats_left(trained, workouts)
        assert left is not None  # it is an option, checked above
        slots = split_rules.templates(left, split_rules.base_depth(answers.goal, answers.level))
        return _routine(
            RoutineKind.CUSTOM,
            [PlannedSession(S.CUSTOM, areas=a, slots=t) for a, t in zip(left, slots, strict=True)],
        )
    kind = RoutineKind(split.value)
    if _has_choice(answers) and workouts <= FEW:
        kinds = {
            FitSplit.FULL_BODY: [S.FULL_BODY] * workouts,
            FitSplit.UPPER_LOWER: [S.UPPER, S.LOWER],
            FitSplit.PUSH_PULL_LEGS: [S.PUSH, S.PULL, S.LEGS],
        }[split]
        sessions = _areas_first([PlannedSession(k) for k in kinds], answers, trained)
        if split == FitSplit.PUSH_PULL_LEGS:
            return _routine(kind, deepen(sessions, answers))
        return _routine(kind, sessions)
    days = _for_days(answers, workouts)
    if _has_choice(answers):
        days = replace(days, split=kind, prefers_bro_split=False)
    routine = choose_routine(days)
    return routine if workouts >= MIN_PLAN_DAYS else _routine(kind, routine.sessions[:workouts])
