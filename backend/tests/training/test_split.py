"""Picking a split (ADR 0047): ready-made switches inside the rules, and their own split with
the plan check that blocks only three things. Real library, pure."""

from dataclasses import replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    Goal,
    Location,
    MuscleHead,
    RoutineKind,
    SessionKind,
    SplitArea,
)
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import BUILD_WEEKS
from lock_in_mode_api.training.routine import (
    check_custom,
    choose_routine,
    custom_days,
    hard_muscles,
    split_options,
)
from lock_in_mode_api.training.sessions import build_block, main_budget_seconds
from lock_in_mode_api.training.timing import estimate_seconds
from tests.training.test_blocks import LIBRARY, Answers

A = SplitArea
R = RoutineKind
S = SessionKind
SOME = FitnessLevel.SOME_EXPERIENCE
GYM5 = Answers(level=SOME, days_per_week=5, minutes_per_session=60)


def own(answers: Answers, *days: tuple[SplitArea, ...]) -> Answers:
    return replace(
        answers,
        split=R.CUSTOM,
        custom_split=tuple(tuple(a.value for a in day) for day in days),
    )


# --- ready-made splits (free) ----------------------------------------------------------


def test_only_the_splits_the_rules_allow() -> None:
    assert split_options(GYM5) == (R.FULL_BODY, R.UPPER_LOWER, R.UPPER_LOWER_PPL, R.BRO_SPLIT)
    assert split_options(replace(GYM5, days_per_week=4)) == (R.FULL_BODY, R.UPPER_LOWER)
    assert split_options(replace(GYM5, days_per_week=6)) == (
        R.FULL_BODY,
        R.UPPER_LOWER,
        R.PUSH_PULL_LEGS,
    )
    # Strength: no push pull legs (main lifts 2-3 times a week). Home with no pulling kit too.
    assert split_options(replace(GYM5, goal=Goal.STRENGTH, days_per_week=6)) == (
        R.FULL_BODY,
        R.UPPER_LOWER,
    )
    home = replace(GYM5, location=Location.HOME, equipment=(), days_per_week=6)
    assert split_options(home) == (R.FULL_BODY, R.UPPER_LOWER)


def test_one_right_shape_means_no_options() -> None:
    for answers in (
        replace(GYM5, level=FitnessLevel.BEGINNER),  # 3 hard days of full body
        replace(GYM5, needs_low_intensity=True),
        replace(GYM5, days_per_week=3),
        replace(GYM5, minutes_per_session=20),
        replace(GYM5, goal=Goal.LOSE_FAT),
        replace(GYM5, goal=Goal.STAMINA),
        replace(GYM5, goal=Goal.STAY_ACTIVE),
    ):
        assert split_options(answers) == ()


def test_a_picked_split_is_used() -> None:
    for kind in split_options(replace(GYM5, days_per_week=6)):
        routine = choose_routine(replace(GYM5, days_per_week=6, split=kind))
        assert routine.kind == kind
        assert any("as you chose" in reason for reason in routine.reasons)
    full_body = choose_routine(replace(GYM5, days_per_week=4, split=R.FULL_BODY))
    assert [s.kind for s in full_body.sessions].count(S.FULL_BODY) == 3  # 3 hard + easy


def test_a_pick_that_no_longer_fits_falls_back_to_ours() -> None:
    """E.g. push pull legs picked on 6 days, then they change to 4 days."""
    ours = choose_routine(replace(GYM5, days_per_week=4))
    assert choose_routine(replace(GYM5, days_per_week=4, split=R.PUSH_PULL_LEGS)) == ours
    assert choose_routine(replace(GYM5, level=FitnessLevel.BEGINNER, split=R.UPPER_LOWER)).kind == (
        R.FULL_BODY
    )


# --- their own split (Pro) -------------------------------------------------------------

UPPER_DAYS = (
    (A.CHEST, A.SHOULDERS, A.ARMS),
    (A.LEGS,),
    (A.BACK, A.ARMS),
    (A.LEGS,),
    (),
)


def test_their_own_split_needs_own_split_allowed() -> None:
    answers = own(GYM5, *UPPER_DAYS)
    assert choose_routine(answers).kind != R.CUSTOM  # not Pro when the block was built
    routine = choose_routine(answers, own_split=True)
    assert routine.kind == R.CUSTOM
    assert sorted(s.kind for s in routine.sessions) == sorted([*[S.CUSTOM] * 4, S.EASY_CARDIO])


def test_their_days_get_titles_and_keep_muscles_apart() -> None:
    routine = choose_routine(own(GYM5, *UPPER_DAYS), own_split=True)
    by_day = dict(zip(routine.weekdays, routine.sessions, strict=True))
    for day, session in by_day.items():
        tomorrow = by_day.get((day + 1) % 7)
        if tomorrow is not None:
            assert not hard_muscles(session.kind, GYM5.shoulder_day, session.areas) & (
                hard_muscles(tomorrow.kind, GYM5.shoulder_day, tomorrow.areas)
            )
    block = build_block(own(GYM5, *UPPER_DAYS), routine, LIBRARY, 1)
    titles = sorted(w.title for w in block[0])
    assert titles == sorted(
        ["Chest, shoulders and arms", "Legs", "Back and arms", "Legs", "Easy walk"]
    )


def test_every_head_still_trained_in_the_week() -> None:
    """One area a day with no time limit: like the bro split, every head of each area."""
    answers = own(
        replace(GYM5, minutes_per_session=None),
        (A.CHEST,),
        (A.BACK,),
        (A.LEGS,),
        (A.SHOULDERS,),
        (A.ARMS,),
    )
    routine = choose_routine(answers, own_split=True)
    picker = Picker(answers, LIBRARY)
    week = build_block(answers, routine, LIBRARY, 1)[0]
    heads = {h for w in week for e in w.exercises for h in picker.by_slug[e.slug].targets}
    for head in (
        MuscleHead.CHEST_UPPER,
        MuscleHead.CHEST_MID,
        MuscleHead.CHEST_LOWER,
        MuscleHead.DELT_FRONT,
        MuscleHead.DELT_SIDE,
        MuscleHead.DELT_REAR,
        MuscleHead.BICEPS_LONG,
        MuscleHead.BICEPS_SHORT,
        MuscleHead.TRICEPS_LONG,
        MuscleHead.TRICEPS_LATERAL,
        MuscleHead.LATS,
        MuscleHead.MID_BACK,
        MuscleHead.UPPER_TRAPS,
        MuscleHead.LOWER_TRAPS,
        MuscleHead.QUADS_VASTUS,
        MuscleHead.HAMSTRINGS_KNEE,
        MuscleHead.HAMSTRINGS_HIP,
        MuscleHead.GLUTE_MAX,
    ):
        assert head in heads, head
    assert heads & {MuscleHead.GASTROCNEMIUS, MuscleHead.SOLEUS}  # calves


def test_an_area_on_more_days_gets_a_share_each_day() -> None:
    """Weekly, not daily: chest twice = about one full chest day split in two."""
    twice = split_rules.templates([(A.CHEST,), (A.CHEST,)])
    once = split_rules.templates([(A.CHEST,)])
    assert [len(t or ()) - 1 for t in twice] == [2, 2]  # minus the core slot
    assert len(once[0] or ()) - 1 == 3
    moves = {(s.movement, s.prefer) for t in twice for s in (t or ())[:-1]}
    assert moves == {(s.movement, s.prefer) for s in split_rules.AREA_SLOTS[A.CHEST]}


def test_short_days_keep_each_areas_first_move() -> None:
    """30 minutes, 3 areas: trimmed round-robin, so chest, back and arms each keep a move
    (done area by area, dropped from the back, arms would be cut first)."""
    answers = own(
        replace(GYM5, days_per_week=4, minutes_per_session=30),
        (A.CHEST, A.BACK, A.ARMS),
        (A.LEGS, A.SHOULDERS),
        (A.CHEST, A.BACK, A.ARMS),
        (A.LEGS, A.SHOULDERS),
    )
    routine = choose_routine(answers, own_split=True)
    picker = Picker(answers, LIBRARY)
    for planned, workout in zip(
        routine.sessions, build_block(answers, routine, LIBRARY, 1)[0], strict=True
    ):
        budget = main_budget_seconds(answers, planned)
        assert budget is not None
        assert estimate_seconds(workout.exercises, workout.format) <= budget
        groups = {str(picker.by_slug[e.slug].primary_muscle) for e in workout.exercises}
        if A.ARMS in planned.areas:
            assert {"chest", "back"} <= groups
            assert groups & {"biceps", "triceps"}, workout.title
        else:
            assert "shoulders" in groups


def test_saved_for_other_days_falls_back_to_ours() -> None:
    answers = own(replace(GYM5, days_per_week=4), *UPPER_DAYS)  # 5 days saved, 4 trained
    assert custom_days(answers) is None
    assert choose_routine(answers, own_split=True).kind != R.CUSTOM


def test_the_check_blocks_a_missing_area() -> None:
    days = [(A.CHEST,), (A.BACK,), (A.LEGS,), (A.CHEST,), ()]
    result = check_custom(GYM5, days)
    assert [p.code for p in result.problems] == ["missing_area"]
    assert result.problems[0].text == "Add shoulders and arms to a day, so every muscle is trained."
    # Failing the check: never used, even with Pro.
    assert choose_routine(own(GYM5, *days), own_split=True).kind != R.CUSTOM


def test_the_check_blocks_the_same_muscle_two_days_running() -> None:
    every_day = (A.CHEST, A.BACK, A.LEGS, A.SHOULDERS, A.ARMS)
    days = [every_day] * 5  # whole body 5 times: no order keeps a muscle off back-to-back
    assert [p.code for p in check_custom(GYM5, days).problems] == ["back_to_back"]
    # Moved around by the app, it fits: chest/back/arms and legs/shoulders alternate on 4 days.
    four = replace(GYM5, days_per_week=4)
    split = [(A.CHEST, A.BACK, A.ARMS), (A.CHEST, A.BACK, A.ARMS), (A.LEGS, A.SHOULDERS)] + [
        (A.LEGS, A.SHOULDERS)
    ]
    assert check_custom(four, split).ok


def test_beginners_may_build_with_three_hard_days() -> None:
    beginner = replace(GYM5, level=FitnessLevel.BEGINNER, days_per_week=4)
    four_hard = [(A.CHEST, A.SHOULDERS, A.ARMS), (A.LEGS,), (A.BACK, A.ARMS), (A.LEGS,)]
    result = check_custom(beginner, four_hard)
    assert [p.code for p in result.problems] == ["too_many_hard_days"]
    assert result.problems[0].text.startswith("3 training days a week at most at your level")
    three = [(A.CHEST, A.SHOULDERS, A.ARMS), (A.LEGS,), (A.BACK, A.ARMS), ()]
    ok = check_custom(beginner, three)
    assert ok.ok
    assert "At your level, full body usually works best: every muscle 3 times a week." in ok.tips
    routine = choose_routine(own(beginner, *three), own_split=True)
    pairs = zip(routine.weekdays, routine.sessions, strict=True)
    hard_days = sorted(d for d, s in pairs if s.areas)
    assert all(b - a >= 2 for a, b in zip(hard_days, hard_days[1:], strict=False))  # rest days


def test_tips_never_block() -> None:
    result = check_custom(replace(GYM5, minutes_per_session=30), list(UPPER_DAYS))
    assert result.ok
    assert any("once a week: twice usually grows faster" in t for t in result.tips)
    assert any(t.startswith("With 30 minutes, 1 or 2 areas a day fit best") for t in result.tips)


def test_their_split_builds_a_whole_block() -> None:
    answers = own(GYM5, *UPPER_DAYS)
    routine = choose_routine(answers, own_split=True)
    block = build_block(
        answers, routine, LIBRARY, BUILD_WEEKS, first_block=True, recovery_week=True
    )
    assert len(block) == BUILD_WEEKS + 1
    assert any(e.test for w in block[0] for e in w.exercises)  # the strength test still runs
