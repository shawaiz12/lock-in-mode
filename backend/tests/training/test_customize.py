"""Changing a workout yourself (ADR 0057): the pure rules."""

from dataclasses import replace

import pytest

from lock_in_mode_api.models.enums import (
    BodyLimit,
    Caution,
    Equipment,
    FitnessLevel,
    Impact,
    Location,
    MovementSlot,
    SessionKind,
    SkillTrack,
    WorkoutFormat,
)
from lock_in_mode_api.training import customize as C
from lock_in_mode_api.training.exercise_rules import cautions
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import PlannedExercise, Workout
from lock_in_mode_api.training.routine import choose_routine
from lock_in_mode_api.training.sessions import build_block, suggest, with_main
from tests.training.test_blocks import LIBRARY, Answers

BY_SLUG = {e.slug: e for e in LIBRARY}
SOME = FitnessLevel.SOME_EXPERIENCE
GYM = Answers(level=SOME, days_per_week=4, minutes_per_session=60)


def _block(answers: Answers, **kwargs: object) -> list[list[Workout]]:
    return build_block(
        answers,
        choose_routine(answers),
        LIBRARY,
        2,
        recovery_week=True,
        **kwargs,  # type: ignore[arg-type]
    )


def _ex(slug: str, group: int = 0, **changes: object) -> PlannedExercise:
    base = suggest(GYM, BY_SLUG[slug], recovery=False)
    return replace(base, group=group, **changes)  # type: ignore[arg-type]


def _item(slug: str, sets: int = 5, group: int = 0) -> C.Item:
    timed = BY_SLUG[slug].is_timed
    reps = None if timed else 6
    return C.Item(slug, sets, reps, None if timed else 9, 45 if timed else None, 75, group)


UPPER_A = "upper:A"
MINE = {
    UPPER_A: [
        _item("barbell-bench-press", 5, 0),
        _item("pull-up", 4, 1),
        _item("dumbbell-curl", 3, 2),
    ]
}


def _apply(workout: Workout, kept: C.Kept, answers: Answers = GYM, **kw: object) -> Workout:
    picker = Picker(answers, LIBRARY, **kw)  # type: ignore[arg-type]
    return C.apply(workout, kept, answers, picker, LIBRARY)


# --- days and items ----------------------------------------------------------------------


def test_the_same_day_has_the_same_key_every_week() -> None:
    keys = [[C.day_key(w.kind, w.letter, w.title) for w in week] for week in _block(GYM)]
    assert keys[0] == [UPPER_A, "lower:A", "upper:B", "lower:B"]
    assert keys[1] == keys[0]
    assert C.day_key(SessionKind.PUSH, "", "Push") == "push"
    assert C.day_key(SessionKind.CUSTOM, "", "Chest and triceps") == "custom:Chest and triceps"


def test_an_item_survives_being_saved() -> None:
    saved = {UPPER_A: [i.to_json() for i in MINE[UPPER_A]]}
    assert C.kept_from_json(saved) == MINE
    assert C.kept_from_json(None) == {}
    assert C.Item.of(_ex("plank", 3)).to_json()["seconds"] == 40


def test_strength_days_only() -> None:
    assert C.can_change(SessionKind.PUSH) and C.can_change(SessionKind.CIRCUIT)
    for kind in (SessionKind.HIIT, SessionKind.STEADY_CARDIO, SessionKind.MOBILITY):
        assert not C.can_change(kind)


# --- what they can pick ---------------------------------------------------------------------


def test_everything_their_kit_allows_but_no_cardio_or_stretches() -> None:
    home = Answers(location=Location.HOME, equipment=(Equipment.DUMBBELLS.value,))
    slugs = C.choosable(home, LIBRARY, ())
    assert "dumbbell-curl" in slugs and "push-up" in slugs
    assert "barbell-bench-press" not in slugs and "pull-up" not in slugs
    none = {MovementSlot.CONDITIONING, MovementSlot.WARM_UP, MovementSlot.COOL_DOWN}
    assert not none & {e.movement_slot for e in slugs.values()}
    assert "push-up" in C.choosable(GYM, LIBRARY, ())  # wider than the plan's own list


def test_a_sore_area_warns_the_safety_check_and_pain_say_no() -> None:
    sore = replace(GYM, limits=(BodyLimit.KNEES.value,))
    allowed = C.choosable(sore, LIBRARY, {"barbell-bench-press"})
    warned = [e for e in allowed.values() if Caution.KNEES in cautions(e, sore)]
    assert warned
    assert "barbell-bench-press" not in allowed
    # The library has no jumping strength move today; one added later must not slip in.
    jump = BY_SLUG["leg-press"].model_copy(update={"slug": "jump-squat", "impact": Impact.HIGH})
    gentle = replace(GYM, needs_low_intensity=True)
    assert "jump-squat" in C.choosable(GYM, [*LIBRARY, jump], ())
    assert "jump-squat" not in C.choosable(gentle, [*LIBRARY, jump], ())


def test_hard_is_said_from_their_level() -> None:
    hard = next(e for e in LIBRARY if e.difficulty == 5)
    assert C.is_hard(GYM, hard)
    assert not C.is_hard(replace(GYM, level=FitnessLevel.EXPERIENCED), hard)


# --- groups -----------------------------------------------------------------------------------


def _groups(items: list[PlannedExercise], fmt: WorkoutFormat) -> list[tuple[str, int]]:
    return [(e.slug, e.group) for e in C.arrange(items, fmt)]


def test_a_pair_stays_a_pair_only_while_it_is_together() -> None:
    a, b, c = _ex("pull-up", 1), _ex("push-up", 1), _ex("dumbbell-curl", -1)
    fmt = WorkoutFormat.SUPERSETS
    assert _groups([a, b, c], fmt) == [("pull-up", 0), ("push-up", 0), ("dumbbell-curl", 1)]
    assert _groups([a, c, b], fmt) == [("pull-up", 0), ("dumbbell-curl", 1), ("push-up", 2)]
    assert _groups([c, _ex("plank", -1)], fmt) == [("dumbbell-curl", 0), ("plank", 1)]
    assert _groups([a, c, b], WorkoutFormat.CIRCUIT) == [
        ("pull-up", 0),
        ("dumbbell-curl", 0),
        ("push-up", 0),
    ]


def test_a_skill_track_is_first_and_a_finisher_last() -> None:
    track = _ex("chin-up", 9, track=SkillTrack.PULL_UP)
    finisher = _ex("push-up", 8, burnout=True)
    order = [e.slug for e in C.arrange([finisher, _ex("plank"), track], WorkoutFormat.CIRCUIT)]
    assert order == ["chin-up", "plank", "push-up"]


# --- a kept day in a block --------------------------------------------------------------------


def test_a_kept_day_is_theirs_and_the_others_are_the_plans() -> None:
    first, *_ = _block(GYM)
    mine = _apply(first[0], MINE)
    assert [(e.slug, e.sets, e.reps_min, e.reps_max, e.rest_seconds) for e in mine.exercises] == [
        ("barbell-bench-press", 5, 6, 9, 75),
        ("pull-up", 4, 6, 9, 75),
        ("dumbbell-curl", 3, 6, 9, 75),
    ]
    assert all(e.own_pick and not e.typed and e.reps_in_reserve == 2 for e in mine.exercises)
    assert mine.exercises[0].practice_sets > 0  # the first lift still gets lighter sets first
    assert mine.warm_up and mine.cool_down
    assert mine.main_minutes < first[0].main_minutes
    assert mine.total_minutes >= mine.main_minutes
    assert (mine.title, mine.letter, mine.kind) == (first[0].title, "A", SessionKind.UPPER)
    for other in first[1:]:
        assert _apply(other, MINE) == other


def test_the_warm_up_follows_the_muscles() -> None:
    first = _block(GYM)[0][0]
    picker = Picker(GYM, LIBRARY)
    same = with_main(GYM, first, first.exercises[::-1], picker)
    assert (same.warm_up, same.cool_down) == (first.warm_up, first.cool_down)
    legs = with_main(GYM, first, [_ex("leg-press"), _ex("barbell-romanian-deadlift", 1)], picker)
    assert {e.slug for e in legs.cool_down} != {e.slug for e in first.cool_down}


def test_the_recovery_week_stays_lighter() -> None:
    recovery = _block(GYM)[-1][0]
    mine = _apply(recovery, MINE)
    assert [e.sets for e in mine.exercises] == [3, 2, 2]  # half, rounded up
    assert all(e.reps_in_reserve == 4 for e in mine.exercises)


def test_the_strength_test_stays_the_test() -> None:
    test = _block(GYM, first_block=True)[0][0]
    assert any(e.test for e in test.exercises)
    assert _apply(test, MINE) == test


def test_what_hurts_gets_a_stand_in_and_comes_back_later() -> None:
    first = _block(GYM)[0][0]
    mine = _apply(first, MINE, excluded=("barbell-bench-press",))
    stand_in = mine.exercises[0]
    assert stand_in.slug != "barbell-bench-press"
    assert BY_SLUG[stand_in.slug].movement_slot == MovementSlot.HORIZONTAL_PUSH
    assert stand_in.sets == 5
    assert _apply(first, MINE).exercises[0].slug == "barbell-bench-press"


def test_nothing_left_of_it_keeps_the_plans_workout() -> None:
    first = _block(GYM)[0][0]
    pull = {UPPER_A: [_item("pull-up")]}
    every = [e.slug for e in LIBRARY if e.movement_slot == MovementSlot.VERTICAL_PULL]
    assert _apply(first, pull, excluded=tuple(every)) == first
    two = {UPPER_A: [_item("pull-up"), _item("dumbbell-curl")]}
    left = _apply(first, two, excluded=tuple(every))
    assert [e.slug for e in left.exercises] == ["dumbbell-curl"]


def test_a_skill_track_and_a_finisher_stay_around_their_exercises() -> None:
    first = _block(GYM)[0][0]
    track = _ex("chin-up", 0, track=SkillTrack.PULL_UP)
    burn = _ex("push-up", 9, burnout=True)
    picker = Picker(GYM, LIBRARY)
    planned = with_main(GYM, first, [track, *first.exercises, burn], picker)
    mine = _apply(planned, MINE)
    slugs = [e.slug for e in mine.exercises]
    assert slugs == ["chin-up", "barbell-bench-press", "pull-up", "dumbbell-curl", "push-up"]
    assert [e.group for e in mine.exercises] == [0, 1, 2, 3, 4]
    assert mine.exercises[0].track and mine.exercises[-1].burnout


def test_a_circuit_keeps_one_number_of_rounds() -> None:
    quick = replace(GYM, minutes_per_session=10)
    first = _block(quick)[0][0]
    assert first.format == WorkoutFormat.CIRCUIT
    key = C.day_key(first.kind, first.letter, first.title)
    mine = _apply(first, {key: [_item("push-up", 3), _item("plank", 2)]}, quick)
    assert {(e.sets, e.group) for e in mine.exercises} == {(3, 0)}


# --- friendly notes ---------------------------------------------------------------------------


@pytest.mark.parametrize(("minutes", "wanted", "said"), [(61, 60, 1), (60, 60, 0), (90, None, 0)])
def test_longer_than_they_asked_for_is_said(minutes: int, wanted: int | None, said: int) -> None:
    before = replace(_block(GYM)[0][0], total_minutes=50)
    after = replace(before, total_minutes=minutes)
    assert len(C.tips(before, after, BY_SLUG, wanted, 99)) == said


def test_a_plan_that_was_long_already_is_no_reason_to_warn() -> None:
    before = replace(_block(GYM)[0][0], total_minutes=65)
    assert C.tips(before, replace(before, total_minutes=65), BY_SLUG, 60, 99) == []
    assert C.tips(before, replace(before, total_minutes=66), BY_SLUG, 60, 99) == [
        "About 66 minutes. You asked for 60."
    ]


def test_too_much_for_one_muscle_is_said_once_and_only_for_what_they_added() -> None:
    plan = _block(GYM)[0][0]
    ten = replace(plan, exercises=(_ex("barbell-bench-press", sets=10),))
    fifteen = replace(
        plan, exercises=(_ex("barbell-bench-press", sets=10), _ex("push-up", 1, sets=5))
    )
    assert C.tips(ten, fifteen, BY_SLUG, None, 14) == [
        "15 sets for chest in one workout. At your level 14 in a whole week is plenty."
    ]
    assert C.tips(ten, fifteen, BY_SLUG, None, 15) == []
    assert C.tips(fifteen, fifteen, BY_SLUG, None, 14) == []
