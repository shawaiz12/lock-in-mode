"""Skill tracks (ADR 0048): the steps, who can start which, earning a step, and the practice
sets inside the plan's workouts. Real library, pure."""

from dataclasses import replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    Focus,
    Goal,
    Location,
    MovementSlot,
    SkillTrack,
    WorkoutFormat,
)
from lock_in_mode_api.training import tracks as rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import BUILD_WEEKS, Workout
from lock_in_mode_api.training.routine import choose_routine
from lock_in_mode_api.training.sessions import (
    _group,
    _with_tracks,
    build_block,
    main_budget_seconds,
)
from lock_in_mode_api.training.timing import estimate_seconds
from tests.training.test_blocks import LIBRARY, Answers

T = SkillTrack
GYM = Answers(level=FitnessLevel.SOME_EXPERIENCE, days_per_week=3, minutes_per_session=45)
HOME_BAR = Answers(
    level=FitnessLevel.SOME_EXPERIENCE,
    location=Location.HOME,
    equipment=("pull_up_bar",),
    days_per_week=3,
    minutes_per_session=45,
)


def _block(
    answers: Answers, tracks: list[tuple[SkillTrack, str]], first_block: bool = False
) -> list[list[Workout]]:
    return build_block(
        answers,
        choose_routine(answers),
        LIBRARY,
        BUILD_WEEKS,
        first_block=first_block,
        recovery_week=True,
        tracks=tracks,
    )


# --- who can start which -------------------------------------------------------------


def test_every_track_at_the_gym() -> None:
    by_slug = Picker(GYM, LIBRARY).by_slug
    assert [rules.why_not(t, GYM, by_slug) for t in T] == [None, None, None]
    assert [s.slug for s in rules.steps_for(T.PULL_UP, by_slug)] == [
        "dead-hang",
        "negative-pull-up",
        "assisted-pull-up-machine",  # the gym's version of the assisted step
        "chin-up",
        "pull-up",
    ]
    bands = replace(HOME_BAR, equipment=("pull_up_bar", "resistance_bands"))
    assert "band-assisted-pull-up" in [
        s.slug for s in rules.steps_for(T.PULL_UP, Picker(bands, LIBRARY).by_slug)
    ]


def test_home_kit_decides_the_pull_up_track() -> None:
    no_bar = replace(HOME_BAR, equipment=())
    assert rules.why_not(T.PULL_UP, no_bar, Picker(no_bar, LIBRARY).by_slug) == (
        "Needs a pull-up bar."
    )
    by_slug = Picker(HOME_BAR, LIBRARY).by_slug
    assert rules.why_not(T.PULL_UP, HOME_BAR, by_slug) is None
    # No band: that step is skipped, the rest stay.
    assert "band-assisted-pull-up" not in [s.slug for s in rules.steps_for(T.PULL_UP, by_slug)]
    assert rules.next_step(T.PULL_UP, "negative-pull-up", by_slug) == rules.step_of(
        T.PULL_UP, "chin-up"
    )


def test_the_handstand_track_has_a_safety_gate() -> None:
    by_slug = Picker(GYM, LIBRARY).by_slug
    beginner = replace(GYM, level=FitnessLevel.BEGINNER)
    assert rules.why_not(T.HANDSTAND_PUSH_UP, beginner, by_slug) == (
        "Opens up once you move past beginner."
    )
    low = replace(GYM, needs_low_intensity=True)
    assert rules.why_not(T.HANDSTAND_PUSH_UP, low, by_slug) == (
        "Not with your safety check: it loads your shoulders overhead."
    )
    sore = replace(GYM, limits=("shoulders",))
    assert rules.why_not(T.HANDSTAND_PUSH_UP, sore, Picker(sore, LIBRARY).by_slug) == (
        "Not while you train around your shoulders."
    )
    # The push-up track is for everyone, beginners first of all.
    assert rules.why_not(T.PUSH_UP, beginner, Picker(beginner, LIBRARY).by_slug) is None


# --- earning a step ---------------------------------------------------------------------


def test_both_sets_at_the_target_is_a_hit() -> None:
    wall = rules.step_of(T.PUSH_UP, "wall-push-up")
    assert rules.hit(wall, [(15, None), (15, None)])
    assert rules.hit(wall, [(16, None), (20, None), (3, None)])
    assert not rules.hit(wall, [(15, None), (14, None)])
    assert not rules.hit(wall, [(15, None)])
    hang = rules.step_of(T.PULL_UP, "dead-hang")
    assert rules.hit(hang, [(None, 30), (None, 31)])
    assert not rules.hit(hang, [(None, 30), (None, 25)])


def test_the_last_step_has_no_next() -> None:
    by_slug = Picker(GYM, LIBRARY).by_slug
    assert rules.next_step(T.PUSH_UP, "push-up", by_slug) is None
    assert rules.next_step(T.PUSH_UP, "knee-push-up", by_slug) == rules.step_of(
        T.PUSH_UP, "push-up"
    )


def test_practice_sets_aim_up_to_the_target() -> None:
    by_slug = Picker(GYM, LIBRARY).by_slug
    item = rules.item(
        T.PUSH_UP, rules.step_of(T.PUSH_UP, "incline-push-up"), by_slug["incline-push-up"]
    )
    assert (item.sets, item.reps_min, item.reps_max, item.track) == (2, 6, 12, T.PUSH_UP)
    hang = rules.item(T.PULL_UP, rules.step_of(T.PULL_UP, "dead-hang"), by_slug["dead-hang"])
    assert (hang.reps_min, hang.reps_max, hang.seconds) == (None, None, 30)


# --- inside the plan --------------------------------------------------------------------


def test_the_sets_start_the_workouts_that_train_the_movement() -> None:
    block = _block(GYM, [(T.PUSH_UP, "knee-push-up")])
    for week in block:
        for workout in week:
            pushes = any(
                e.movement == MovementSlot.HORIZONTAL_PUSH and e.track is None
                for e in workout.exercises
            )
            tracked = [e for e in workout.exercises if e.track is not None]
            if pushes:
                assert workout.exercises[0].track == T.PUSH_UP
                assert workout.exercises[0].slug == "knee-push-up"
            else:
                assert tracked == []


def test_never_on_the_strength_test_and_never_the_test() -> None:
    block = _block(GYM, [(T.PUSH_UP, "push-up")], first_block=True)
    test_day = next(w for w in block[0] if any(e.test for e in w.exercises))
    assert all(e.track is None for e in test_day.exercises)
    for week in block:
        for workout in week:
            assert not any(e.test and e.track is not None for e in workout.exercises)


def test_the_recovery_week_practises_lighter() -> None:
    block = _block(GYM, [(T.PUSH_UP, "knee-push-up")])
    item = next(e for w in block[-1] for e in w.exercises if e.track is not None)
    assert item.sets == 1


def test_never_past_the_minutes() -> None:
    for minutes in (20, 30, 45, 60):
        answers = replace(GYM, days_per_week=4, minutes_per_session=minutes)
        routine = choose_routine(answers)
        block = _block(answers, [(T.PUSH_UP, "push-up"), (T.PULL_UP, "negative-pull-up")])
        for week in block[:BUILD_WEEKS]:
            for planned, workout in zip(routine.sessions, week, strict=True):
                budget = main_budget_seconds(answers, planned)
                balanced = build_block(answers, routine, LIBRARY, 1)[0]
                limit = max(
                    budget or 10**9,
                    max(estimate_seconds(b.exercises, b.format) for b in balanced),
                )
                assert estimate_seconds(workout.exercises, workout.format) <= limit


def test_two_tracks_take_turns_when_only_one_fits() -> None:
    """A workout with room for one track's sets: the tracks take turns, workout by workout."""
    by_slug = Picker(GYM, LIBRARY).by_slug
    main = [
        rules.item(T.PUSH_UP, rules.step_of(T.PUSH_UP, "push-up"), by_slug["dumbbell-bench-press"]),
        rules.item(T.PULL_UP, rules.step_of(T.PULL_UP, "chin-up"), by_slug["lat-pulldown"]),
        rules.item(T.PUSH_UP, rules.step_of(T.PUSH_UP, "push-up"), by_slug["goblet-squat"]),
    ]
    main = [replace(e, track=None, sets=3) for e in main]
    fmt = WorkoutFormat.STRAIGHT_SETS
    one = estimate_seconds(_group([*main[:1], *main], fmt), fmt)  # room for 3 more sets, not 4
    tracks = [
        (T.PUSH_UP, rules.step_of(T.PUSH_UP, "push-up"), by_slug["push-up"]),
        (T.PULL_UP, rules.step_of(T.PULL_UP, "chin-up"), by_slug["chin-up"]),
    ]
    first = _with_tracks(main, fmt, one, tracks, turn=0)
    second = _with_tracks(main, fmt, one, tracks, turn=1)
    assert [e.track for e in first if e.track] == [T.PUSH_UP]
    assert [e.track for e in second if e.track] == [T.PULL_UP]
    assert len(first) == len(main) + 1  # nothing dropped: the first three are the session


def test_with_time_both_tracks_go_in() -> None:
    answers = replace(GYM, days_per_week=4, minutes_per_session=None)
    week = _block(answers, [(T.PUSH_UP, "push-up"), (T.PULL_UP, "negative-pull-up")])[0]
    uppers = [w for w in week if w.kind.value == "upper"]
    for workout in uppers:
        assert {e.track for e in workout.exercises[:2]} == {T.PUSH_UP, T.PULL_UP}


def test_not_in_circuits() -> None:
    stamina = replace(GYM, goal=Goal.STAMINA)
    block = _block(stamina, [(T.PUSH_UP, "push-up")])
    for week in block:
        for workout in week:
            if workout.format == WorkoutFormat.CIRCUIT:
                assert all(e.track is None for e in workout.exercises)


def test_a_focus_never_adds_to_track_sets() -> None:
    answers = replace(GYM, days_per_week=4, minutes_per_session=60)
    block = build_block(
        answers,
        choose_routine(answers),
        LIBRARY,
        1,
        focus=Focus.CHEST,
        tracks=[(T.PUSH_UP, "push-up")],
    )
    assert all(e.sets == rules.TRACK_SETS for w in block[0] for e in w.exercises if e.track)


def test_the_lift_keeps_its_practice_sets() -> None:
    week = _block(GYM, [(T.PUSH_UP, "knee-push-up")])[0]
    for workout in week:
        if workout.exercises and workout.exercises[0].track is not None:
            assert workout.exercises[0].practice_sets == 0
            assert workout.exercises[1].practice_sets >= 1


def test_tracks_take_the_place_of_two_moves_at_most() -> None:
    """The plan stays the plan: never the first three, at most 2 moves a workout."""
    for minutes in (20, 30, 45, 60):
        for days in (3, 4, 5):
            answers = replace(GYM, days_per_week=days, minutes_per_session=minutes)
            tracks = [(T.PUSH_UP, "push-up"), (T.PULL_UP, "negative-pull-up")]
            plain, tracked = _block(answers, []), _block(answers, tracks)
            for b, t in zip(plain[0], tracked[0], strict=True):
                kept = [e.slug for e in t.exercises if e.track is None]
                assert 0 <= len(b.exercises) - len(kept) <= 2
                assert kept == [e.slug for e in b.exercises][: len(kept)]
                assert len(kept) >= min(3, len(b.exercises))
