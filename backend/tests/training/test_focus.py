"""Focus blocks (ADR 0046): the same routine plus extra weekly sets for one area, inside the
KB's weekly volume, the sets an exercise should have, and the minutes they chose.
Real library, pure."""

import itertools
from collections.abc import Sequence

import pytest

from lock_in_mode_api.models.enums import FitnessLevel, Focus, Goal, Location, MuscleGroup
from lock_in_mode_api.training import focus as rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import BUILD_WEEKS, ExerciseInfo, Workout
from lock_in_mode_api.training.routine import choose_routine
from lock_in_mode_api.training.sessions import build_block, main_budget_seconds
from lock_in_mode_api.training.templates import STRENGTH_KINDS
from lock_in_mode_api.training.timing import estimate_seconds
from tests.training.test_blocks import LIBRARY, Answers

UPPER_LOWER = Answers(level=FitnessLevel.SOME_EXPERIENCE, days_per_week=4, minutes_per_session=60)


def _block(answers: Answers, focus: Focus | None, first_block: bool = False) -> list[list[Workout]]:
    return build_block(
        answers,
        choose_routine(answers),
        LIBRARY,
        BUILD_WEEKS,
        first_block=first_block,
        recovery_week=True,
        focus=focus,
    )


def _by_slug(answers: Answers) -> dict[str, ExerciseInfo]:
    return Picker(answers, LIBRARY).by_slug


def _extra(answers: Answers, focus: Focus) -> list[int]:
    """Extra focus sets per build-up week."""
    by_slug = _by_slug(answers)
    balanced, focused = _block(answers, None), _block(answers, focus)
    return [
        rules.focus_sets(focused[w], focus, by_slug) - rules.focus_sets(balanced[w], focus, by_slug)
        for w in range(BUILD_WEEKS)
    ]


def test_arms_adds_six_sets_a_week_to_upper_lower() -> None:
    assert _extra(UPPER_LOWER, Focus.ARMS) == [6, 6, 6, 6]


def test_beginners_get_up_to_four() -> None:
    beginner = Answers(level=FitnessLevel.BEGINNER, days_per_week=3, minutes_per_session=45)
    extra = _extra(beginner, Focus.LEGS)
    assert max(extra) <= rules.GENTLE_EXTRA_SETS
    assert extra == [4, 4, 4, 4]


def test_only_sets_change_never_the_exercises() -> None:
    """Same routine, same exercises in the same order: every head is still trained."""
    balanced, focused = _block(UPPER_LOWER, None), _block(UPPER_LOWER, Focus.ARMS)
    for week_b, week_f in zip(balanced, focused, strict=True):
        for b, f in zip(week_b, week_f, strict=True):
            assert (b.kind, b.letter, b.title) == (f.kind, f.letter, f.title)
            assert [e.slug for e in b.exercises] == [e.slug for e in f.exercises]
            assert [e.slug for e in b.warm_up] == [e.slug for e in f.warm_up]
            assert [e.reps_min for e in b.exercises] == [e.reps_min for e in f.exercises]


def test_the_recovery_week_stays_the_same() -> None:
    assert _block(UPPER_LOWER, Focus.ARMS)[-1] == _block(UPPER_LOWER, None)[-1]


def test_extra_sets_go_on_the_focus_muscle_only_when_there_is_time() -> None:
    by_slug = _by_slug(UPPER_LOWER)
    balanced, focused = _block(UPPER_LOWER, None), _block(UPPER_LOWER, Focus.ARMS)
    for b, f in zip(balanced[0], focused[0], strict=True):
        for eb, ef in zip(b.exercises, f.exercises, strict=True):
            if ef.sets > eb.sets:
                assert by_slug[ef.slug].primary_muscle in (MuscleGroup.BICEPS, MuscleGroup.TRICEPS)
        assert f.total_minutes >= b.total_minutes  # the time shown is the real time


def test_spread_over_the_sessions_at_most_three_each() -> None:
    balanced, focused = _block(UPPER_LOWER, None), _block(UPPER_LOWER, Focus.ARMS)
    per_session = [
        sum(ef.sets - eb.sets for eb, ef in zip(b.exercises, f.exercises, strict=True))
        for b, f in zip(balanced[0], focused[0], strict=True)
    ]
    assert max(per_session) <= 3
    assert sum(1 for n in per_session if n > 0) >= 2  # both upper days, not one


def test_stamina_circuits_get_nothing() -> None:
    circuits = Answers(goal=Goal.STAMINA, days_per_week=3, minutes_per_session=30)
    for focus in Focus:
        assert _extra(circuits, focus) == [0, 0, 0, 0]


def test_low_intensity_keeps_its_gentle_limits() -> None:
    gentle = Answers(
        level=FitnessLevel.SOME_EXPERIENCE,
        days_per_week=3,
        minutes_per_session=60,
        needs_low_intensity=True,
    )
    by_slug = _by_slug(gentle)
    for focus in Focus:
        balanced, focused = _block(gentle, None), _block(gentle, focus)
        for week_b, week_f in zip(balanced[:BUILD_WEEKS], focused[:BUILD_WEEKS], strict=True):
            before = rules.weekly_sets(week_b, by_slug)
            after = rules.weekly_sets(week_f, by_slug)
            for group in rules.FOCUS_GROUPS[focus]:
                assert after[group] <= max(before[group], rules.GENTLE_WEEKLY_CAP)
            for workout in week_f:
                assert all(e.sets <= rules.GENTLE_EXERCISE_MAX_SETS for e in workout.exercises)


def test_the_strength_test_keeps_its_open_sets() -> None:
    balanced = _block(UPPER_LOWER, None, first_block=True)
    focused = _block(UPPER_LOWER, Focus.CHEST, first_block=True)
    first_b, first_f = balanced[0][0], focused[0][0]
    tests = [(b, f) for b, f in zip(first_b.exercises, first_f.exercises, strict=True) if b.test]
    assert any(t.movement.value == "horizontal_push" for t, _ in tests)  # the bench press
    assert all(b.sets == f.sets for b, f in tests)


def test_no_session_runs_past_its_minutes() -> None:
    short = Answers(level=FitnessLevel.SOME_EXPERIENCE, days_per_week=3, minutes_per_session=30)
    routine = choose_routine(short)
    focused = _block(short, Focus.LEGS)
    for week in focused[:BUILD_WEEKS]:
        for planned, workout in zip(routine.sessions, week, strict=True):
            budget = main_budget_seconds(short, planned)
            assert budget is not None
            assert estimate_seconds(workout.exercises, workout.format) <= budget


def test_a_full_short_session_moves_a_set_instead_of_running_long() -> None:
    """30 minutes has no spare time: legs get sets moved from a smaller move of another
    muscle, which keeps 2 or more."""
    short = Answers(level=FitnessLevel.SOME_EXPERIENCE, days_per_week=3, minutes_per_session=30)
    assert min(_extra(short, Focus.LEGS)) >= 4
    by_slug = _by_slug(short)
    balanced, focused = _block(short, None), _block(short, Focus.LEGS)
    moved = 0
    for b, f in zip(balanced[0], focused[0], strict=True):
        for eb, ef in zip(b.exercises, f.exercises, strict=True):
            if ef.sets < eb.sets:
                moved += 1
                assert by_slug[ef.slug].primary_muscle not in rules.FOCUS_GROUPS[Focus.LEGS]
                assert ef.sets >= 2  # KB: never fewer than 2 sets
    assert moved > 0


GRID = list(
    itertools.product(
        [Goal.BUILD_MUSCLE, Goal.STRENGTH, Goal.LOSE_FAT, Goal.STAY_ACTIVE],
        list(FitnessLevel),
        [Location.GYM, Location.HOME],
        [2, 3, 4, 5],
        [20, 45, None],
    )
)


@pytest.mark.parametrize("focus", list(Focus))
def test_every_plan_stays_inside_the_rules(focus: Focus) -> None:
    """A sweep: weekly volume, sets per exercise, session time, recovery week, exercises."""
    for goal, level, location, days, minutes in GRID:
        answers = Answers(
            goal=goal,
            level=level,
            location=location,
            equipment=("dumbbells",) if location == Location.HOME else (),
            days_per_week=days,
            minutes_per_session=minutes,
        )
        routine = choose_routine(answers)
        by_slug = _by_slug(answers)
        balanced, focused = _block(answers, None), _block(answers, focus)
        assert focused[-1] == balanced[-1]
        cap = rules.weekly_cap(answers)
        most = rules.exercise_max_sets(answers)
        for week_b, week_f in zip(balanced[:BUILD_WEEKS], focused[:BUILD_WEEKS], strict=True):
            before, after = rules.weekly_sets(week_b, by_slug), rules.weekly_sets(week_f, by_slug)
            added = rules.focus_sets(week_f, focus, by_slug) - rules.focus_sets(
                week_b, focus, by_slug
            )
            assert 0 <= added <= rules.extra_target(answers)
            for group, value in after.items():
                limit = cap if group in rules.FOCUS_GROUPS[focus] else rules.HELPER_CEILING
                assert value <= max(before[group], limit), (answers, focus, group)
            for planned, b, f in zip(routine.sessions, week_b, week_f, strict=True):
                assert [e.slug for e in b.exercises] == [e.slug for e in f.exercises]
                pairs = zip(b.exercises, f.exercises, strict=True)
                for eb, ef in pairs:
                    assert ef.sets >= min(eb.sets, 2)  # a moved set never leaves fewer than 2
                    assert ef.sets <= eb.sets or ef.sets <= most
                budget = main_budget_seconds(answers, planned)
                if budget is not None:
                    assert estimate_seconds(f.exercises, f.format) <= max(
                        budget, estimate_seconds(b.exercises, b.format)
                    )
                if b.kind not in STRENGTH_KINDS:
                    assert f == b


def _weeks(block: Sequence[Sequence[Workout]]) -> int:
    return len(block)


def test_a_block_still_has_its_five_weeks() -> None:
    assert _weeks(_block(UPPER_LOWER, Focus.CHEST)) == _weeks(_block(UPPER_LOWER, None)) == 5


def test_no_session_takes_more_than_three_extra_sets() -> None:
    """Bro split: the arms day is the only one with arm work, so it takes 3, not all 6."""
    bro = Answers(level=FitnessLevel.SOME_EXPERIENCE, days_per_week=5, prefers_bro_split=True)
    for answers, focus in ((bro, Focus.ARMS), (UPPER_LOWER, Focus.LEGS)):
        balanced, focused = _block(answers, None), _block(answers, focus)
        for b, f in zip(balanced[0], focused[0], strict=True):
            extra = sum(ef.sets - eb.sets for eb, ef in zip(b.exercises, f.exercises, strict=True))
            assert extra <= 3, (answers, focus, f.title)
