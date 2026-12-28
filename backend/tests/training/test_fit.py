"""A week that fits (ADR 0055): how many workouts still fit, what's left, and what each
option is made of. Real library, pure."""

from dataclasses import replace
from datetime import date, timedelta
from itertools import product

import pytest

from lock_in_mode_api.models.enums import (
    Equipment,
    FitnessLevel,
    FitSplit,
    Goal,
    Location,
    RoutineKind,
    SessionKind,
    ShoulderDay,
    SplitArea,
)
from lock_in_mode_api.training import fit
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.plan_types import PlanAnswers
from lock_in_mode_api.training.routine import is_hard
from lock_in_mode_api.training.sessions import build_block
from tests.training.test_blocks import LIBRARY, Answers

A = SplitArea
F = FitSplit
S = SessionKind
SOME = FitnessLevel.SOME_EXPERIENCE
GYM5 = PlanAnswers.of(Answers(level=SOME, days_per_week=5, minutes_per_session=60))
MONDAY = date(2026, 12, 28)
PUSH_DONE = (A.CHEST, A.SHOULDERS, A.TRICEPS)
PULL_DONE = (A.BACK, A.BICEPS)


def kinds(answers: PlanAnswers, workouts: int, split: F, trained: tuple[A, ...] = ()) -> list[S]:
    return [s.kind for s in fit.week(answers, workouts, split, trained).sessions]


# --- how many fit -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("day", "done", "trained_today", "most", "next_week"),
    [
        (0, 0, False, 6, False),  # Monday: 6 at most, a week always has a rest day
        (0, 1, True, 5, False),
        (3, 0, False, 4, False),  # Thursday: Thu, Fri, Sat, Sun
        (3, 1, True, 3, False),
        (2, 4, False, 2, False),  # 4 done by Wednesday: 2 more, not the 5 days left
        (6, 2, False, 1, False),  # Sunday, not trained yet
        (6, 3, True, 6, True),  # trained on Sunday: it's about next week
        (5, 6, True, 6, True),  # 6 done: the week is full
    ],
)
def test_how_many_workouts_still_fit(
    day: int, done: int, trained_today: bool, most: int, next_week: bool
) -> None:
    found = fit.room(MONDAY + timedelta(days=day), done=done, trained_today=trained_today)
    assert (found.most, found.next_week) == (most, next_week)


# --- what's left of the week ----------------------------------------------------------------


def test_whats_left_is_the_days_not_trained_yet() -> None:
    assert fit.whats_left(PUSH_DONE, 2) == (PULL_DONE, (A.LEGS,))
    # One workout for two days' worth: together.
    assert fit.whats_left(PUSH_DONE, 1) == ((A.LEGS, A.BACK, A.BICEPS),)
    assert fit.whats_left((A.LEGS,), 1) == ((A.CHEST, A.BACK, A.SHOULDERS, A.TRICEPS, A.BICEPS),)
    assert fit.whats_left((A.LEGS,), 2) == (PUSH_DONE, PULL_DONE)


def test_an_arm_left_alone_joins_a_day() -> None:
    # Bro split: chest and back done. Shoulders, legs and both arms are left.
    assert fit.whats_left((A.CHEST, A.BACK), 2) == (
        (A.SHOULDERS, A.TRICEPS, A.BICEPS),
        (A.LEGS,),
    )


@pytest.mark.parametrize(
    ("trained", "workouts"),
    [
        ((), 3),  # nothing trained yet: a fresh week
        (split_rules.AREA_ORDER, 2),  # everything trained already
        ((A.LEGS, A.CHEST, A.BACK, A.SHOULDERS), 1),  # only arms left
        (PUSH_DONE, 3),  # two days' worth can't fill three
    ],
)
def test_when_a_fresh_week_is_better(trained: tuple[A, ...], workouts: int) -> None:
    assert fit.whats_left(trained, workouts) is None


# --- the options -------------------------------------------------------------------------


def test_three_workouts_are_push_pull_legs_his_pick() -> None:
    assert fit.options(GYM5, 3) == (F.PUSH_PULL_LEGS, F.FULL_BODY)
    week = fit.week(GYM5, 3, F.PUSH_PULL_LEGS)
    assert (week.kind, [s.kind for s in week.sessions]) == (
        RoutineKind.PUSH_PULL_LEGS,
        [S.PUSH, S.PULL, S.LEGS],
    )
    # Built area by area like any push pull legs day (ADR 0049), not from the short template.
    assert all(s.slots for s in week.sessions)


def test_fewer_and_more_workouts() -> None:
    assert fit.options(GYM5, 1) == (F.FULL_BODY,)
    assert fit.options(GYM5, 2) == (F.FULL_BODY, F.UPPER_LOWER)
    assert fit.options(GYM5, 4) == (F.UPPER_LOWER, F.FULL_BODY)
    assert fit.options(GYM5, 5)[0] == F.UPPER_LOWER_PPL
    assert F.BRO_SPLIT in fit.options(GYM5, 5)
    assert fit.options(GYM5, 6)[0] == F.PUSH_PULL_LEGS
    assert kinds(GYM5, 1, F.FULL_BODY) == [S.FULL_BODY]
    assert kinds(GYM5, 2, F.UPPER_LOWER) == [S.UPPER, S.LOWER]


def test_the_split_they_picked_comes_first_when_the_days_allow_it() -> None:
    bro = replace(GYM5, split=RoutineKind.BRO_SPLIT, prefers_bro_split=True)
    assert fit.options(bro, 5)[0] == F.BRO_SPLIT
    assert fit.options(bro, 3)[0] == F.PUSH_PULL_LEGS
    assert kinds(bro, 5, F.UPPER_LOWER_PPL)[0] in (S.UPPER, S.LOWER, S.PUSH, S.PULL, S.LEGS)


def test_whats_left_comes_first_once_something_is_trained() -> None:
    assert fit.options(GYM5, 2, PUSH_DONE) == (F.WHATS_LEFT, F.FULL_BODY, F.UPPER_LOWER)
    week = fit.week(GYM5, 2, F.WHATS_LEFT, PUSH_DONE)
    assert [s.areas for s in week.sessions] == [PULL_DONE, (A.LEGS,)]
    assert fit.options(GYM5, 3, PUSH_DONE)[0] == F.PUSH_PULL_LEGS


def test_days_not_trained_yet_go_first() -> None:
    assert kinds(GYM5, 3, F.PUSH_PULL_LEGS, PUSH_DONE) == [S.PULL, S.LEGS, S.PUSH]
    assert kinds(GYM5, 2, F.UPPER_LOWER, PUSH_DONE) == [S.LOWER, S.UPPER]
    on_legs = replace(GYM5, shoulder_day=ShoulderDay.LEGS)  # shoulders train on leg day
    assert kinds(on_legs, 3, F.PUSH_PULL_LEGS, (A.SHOULDERS,)) == [S.PUSH, S.PULL, S.LEGS]


def test_no_push_pull_legs_without_the_kit_the_time_or_for_strength() -> None:
    no_kit = replace(GYM5, location=Location.HOME, equipment=())
    for answers in (no_kit, replace(GYM5, goal=Goal.STRENGTH)):
        assert fit.options(answers, 3) == (F.FULL_BODY,)
    assert fit.options(replace(GYM5, minutes_per_session=20), 3) == (F.FULL_BODY,)


@pytest.mark.parametrize(
    "change",
    [
        {"level": FitnessLevel.BEGINNER},
        {"needs_low_intensity": True},
        {"goal": Goal.LOSE_FAT},
        {"goal": Goal.STAMINA},
        {"goal": Goal.STAY_ACTIVE},
        {"minutes_per_session": 20},
    ],
)
def test_one_right_week_for_the_others_even_after_training(change: dict[str, object]) -> None:
    answers = replace(GYM5, **change)  # type: ignore[arg-type]
    for workouts in range(1, 7):
        assert len(fit.options(answers, workouts, PUSH_DONE)) == 1


def test_anything_else_is_refused() -> None:
    with pytest.raises(ValueError, match="bro_split"):
        fit.week(GYM5, 3, F.BRO_SPLIT)
    with pytest.raises(ValueError, match="whats_left"):
        fit.week(GYM5, 2, F.WHATS_LEFT)


def test_every_option_builds_and_keeps_the_safety_rules() -> None:
    """Every kind of person x every number of workouts x what they trained: the week has
    that many workouts, beginners and low intensity never get more than 3 hard ones, and
    low intensity never gets HIIT or a finisher."""
    trained_cases: tuple[tuple[A, ...], ...] = ((), PUSH_DONE, (A.LEGS,), (A.CHEST, A.BACK))
    built = 0
    for goal, level, gym, minutes, low in product(
        Goal, FitnessLevel, (True, False), (10, 30, 60, None), (False, True)
    ):
        answers = replace(
            GYM5,
            goal=goal,
            level=level,
            location=Location.GYM if gym else Location.HOME,
            equipment=() if gym else (Equipment.DUMBBELLS.value,),
            minutes_per_session=minutes,
            needs_low_intensity=low,
        )
        for workouts, trained in product(range(1, 7), trained_cases):
            for option in fit.options(answers, workouts, trained):
                routine = fit.week(answers, workouts, option, trained)
                assert len(routine.sessions) == workouts
                hard = sum(1 for s in routine.sessions if is_hard(s.kind))
                if level == FitnessLevel.BEGINNER or low:
                    assert hard <= 3, (goal, level, workouts, option)
                if low:
                    assert not any(s.kind == S.HIIT or s.finisher for s in routine.sessions)
                if minutes == 60 and not trained:
                    week = build_block(answers, routine, LIBRARY, 1)[0]
                    assert len(week) == workouts
                    assert all(w.exercises for w in week)
                    built += 1
    assert built > 300


def test_a_saved_week_reads_back_the_same() -> None:
    week = fit.FittedWeek(MONDAY, 4, 3, F.PUSH_PULL_LEGS, (A.LEGS,))
    saved = week.to_json(2)
    assert saved["index"] == 2
    assert fit.FittedWeek.from_json(saved) == week
