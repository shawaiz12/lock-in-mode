"""Build-your-own finishers (ADR 0050): a burnout for the day's muscle, as many good reps
as they can, at the end of the day they picked it for."""

from dataclasses import replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    Focus,
    Goal,
    Location,
    RoutineKind,
    SessionKind,
    ShoulderDay,
    SplitArea,
)
from lock_in_mode_api.training import finishers as F
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import Workout
from lock_in_mode_api.training.routine import PlannedSession, choose_routine
from lock_in_mode_api.training.sessions import build_block, main_budget_seconds
from lock_in_mode_api.training.timing import estimate_seconds
from tests.training.test_blocks import LIBRARY, Answers

A = SplitArea
SOME = FitnessLevel.SOME_EXPERIENCE
GYM4 = Answers(level=SOME, days_per_week=4, minutes_per_session=60)
HIS = ((A.CHEST, A.TRICEPS), (A.BACK, A.BICEPS), (A.LEGS,), (A.SHOULDERS, A.TRICEPS, A.BICEPS))
PICKS = {
    "chest+triceps": "push-up",
    "back+biceps": "pull-up",
    "legs": "walking-lunge",
    "shoulders+triceps+biceps": "pike-push-up",
}


def own(answers: Answers, *days: tuple[SplitArea, ...]) -> Answers:
    return replace(
        answers,
        split=RoutineKind.CUSTOM,
        custom_split=tuple(tuple(a.value for a in day) for day in days),
    )


def _week(answers: Answers, picks: dict[str, str], **kwargs: object) -> list[Workout]:
    routine = choose_routine(answers, own_split=True)
    return build_block(answers, routine, LIBRARY, 1, finishers=picks, **kwargs)[0]  # type: ignore[arg-type]


def _burnouts(workout: Workout) -> list[str]:
    return [e.slug for e in workout.exercises if e.burnout]


def test_a_burnout_ends_the_day_they_picked_it_for() -> None:
    week = _week(own(GYM4, *HIS), PICKS)
    by_title = {w.title: w for w in week}
    chest = by_title["Chest and triceps"]
    assert chest.exercises[-1].slug == "push-up" and chest.exercises[-1].burnout
    assert _burnouts(by_title["Back and biceps"]) == ["pull-up"]
    assert _burnouts(by_title["Legs"]) == ["walking-lunge"]
    # Only the days they turned on.
    week = _week(own(GYM4, *HIS), {"legs": "walking-lunge"})
    assert [bool(_burnouts(w)) for w in week if w.kind == SessionKind.CUSTOM].count(True) == 1


def test_as_many_good_reps_as_they_can() -> None:
    """Open target, own group, 1 set for beginners and 2 for others; beginners stop 2
    short, some experience 1, experienced at the end."""
    want = {FitnessLevel.SOME_EXPERIENCE: (2, 1), FitnessLevel.EXPERIENCED: (2, 0)}
    for level, (sets, rir) in want.items():
        answers = own(replace(GYM4, level=level), *HIS)
        row = _week(answers, PICKS)[0].exercises[-1]
        assert row.burnout
        assert (row.sets, row.reps_in_reserve) == (sets, rir), level
        assert (row.reps_min, row.reps_max, row.seconds) == (None, None, None)
        assert row.group not in {e.group for e in _week(answers, PICKS)[0].exercises[:-1]}
    beginner = F.burnout(LIBRARY_BY_SLUG["knee-push-up"], FitnessLevel.BEGINNER)
    assert (beginner.sets, beginner.reps_in_reserve) == (1, 2)


LIBRARY_BY_SLUG = {e.slug: e for e in LIBRARY}


def test_none_on_the_test_the_recovery_week_or_a_low_intensity_plan() -> None:
    answers = own(GYM4, *HIS)
    routine = choose_routine(answers, own_split=True)
    block = build_block(
        answers, routine, LIBRARY, 1, first_block=True, recovery_week=True, finishers=PICKS
    )
    first, recovery = block[0][0], block[1]
    assert any(e.test for e in first.exercises) and not _burnouts(first)
    assert _burnouts(block[0][1])  # the next day has its finisher
    assert not any(_burnouts(w) for w in recovery)
    gentle = replace(answers, needs_low_intensity=True, days_per_week=3)
    assert not any(_burnouts(w) for w in _week(gentle, {"full_body": "push-up"}))


def test_none_in_circuits() -> None:
    stamina = Answers(goal=Goal.STAMINA, level=SOME, days_per_week=3, minutes_per_session=30)
    week = build_block(
        stamina, choose_routine(stamina), LIBRARY, 1, finishers={"circuit": "push-up"}
    )[0]
    assert not any(_burnouts(w) for w in week)
    assert F.day_key(PlannedSession(SessionKind.CIRCUIT)) is None
    # 10-minute workouts are done as a circuit too, whatever the day.
    ten = Answers(level=SOME, days_per_week=3, minutes_per_session=10)
    week = build_block(ten, choose_routine(ten), LIBRARY, 1, finishers={"full_body": "push-up"})[0]
    assert any(w.kind == SessionKind.FULL_BODY for w in week)
    assert not any(_burnouts(w) for w in week)


def test_it_takes_the_intervals_place_on_a_fat_loss_day() -> None:
    fat = Answers(goal=Goal.LOSE_FAT, level=SOME, days_per_week=3, minutes_per_session=45)
    routine = choose_routine(fat)
    plain = build_block(fat, routine, LIBRARY, 1)[0]
    burned = build_block(fat, routine, LIBRARY, 1, finishers={"full_body": "push-up"})[0]
    strength = [i for i, w in enumerate(plain) if w.kind == SessionKind.FULL_BODY]
    assert plain[strength[0]].finisher  # intervals today
    assert not burned[strength[0]].finisher and _burnouts(burned[strength[0]]) == ["push-up"]


def test_it_counts_in_their_minutes() -> None:
    """The main block makes room: never past the time they picked."""
    for minutes in (30, 45, 60):
        answers = own(replace(GYM4, minutes_per_session=minutes), *HIS)
        routine = choose_routine(answers, own_split=True)
        week = build_block(answers, routine, LIBRARY, 1, finishers=PICKS)[0]
        for session, workout in zip(routine.sessions, week, strict=True):
            budget = main_budget_seconds(answers, session)
            assert budget is not None
            assert estimate_seconds(list(workout.exercises), workout.format) <= budget + 60
    tight = own(replace(GYM4, minutes_per_session=45), *HIS)
    without = _week(tight, {})
    with_burnout = _week(tight, PICKS)
    assert sum(w.left_out for w in with_burnout) > sum(w.left_out for w in without)


def test_the_moves_they_can_pick() -> None:
    """Kit, safety and level decide: no bar at home means no pull-ups; a beginner isn't
    offered pull-ups; table rows are home moves."""
    gym = Picker(GYM4, LIBRARY)
    back = [m.slug for m in F.choices(gym, (A.BACK, A.BICEPS))]
    assert "pull-up" in back and "table-row" not in back
    home = Answers(level=SOME, location=Location.HOME, equipment=(), days_per_week=4)
    home_back = [m.slug for m in F.choices(Picker(home, LIBRARY), (A.BACK,))]
    assert "pull-up" not in home_back and "table-row" in home_back
    beginner = Picker(replace(GYM4, level=FitnessLevel.BEGINNER), LIBRARY)
    assert "pull-up" not in [m.slug for m in F.choices(beginner, (A.BACK,))]
    # Main area first: a chest + triceps day lists push-ups before dips.
    chest = [m.slug for m in F.choices(gym, (A.CHEST, A.TRICEPS))]
    assert chest.index("push-up") < chest.index("bench-dip")


def test_the_apps_pick() -> None:
    """One step under the level's hardest at the gym: a push-up for some experience."""
    some = Picker(GYM4, LIBRARY)
    assert getattr(F.default_move(some, (A.CHEST, A.TRICEPS)), "slug", None) == "push-up"
    experienced = Picker(replace(GYM4, level=FitnessLevel.EXPERIENCED), LIBRARY)
    assert getattr(F.default_move(experienced, (A.CHEST,)), "slug", None) == "decline-push-up"


def test_a_pick_they_can_no_longer_do_becomes_the_apps_pick() -> None:
    home = own(Answers(level=SOME, location=Location.HOME, equipment=(), days_per_week=4), *HIS)
    week = _week(home, {"back+biceps": "pull-up"})
    back = next(w for w in week if w.title == "Back and biceps")
    assert _burnouts(back) and _burnouts(back) != ["pull-up"]


def test_days_are_matched_by_what_they_train() -> None:
    assert F.day_key(PlannedSession(SessionKind.CUSTOM, areas=(A.CHEST, A.TRICEPS))) == (
        "chest+triceps"
    )
    assert F.day_key(PlannedSession(SessionKind.PUSH)) == "push"
    assert F.day_key(PlannedSession(SessionKind.EASY_CARDIO)) is None
    assert F.day_areas(PlannedSession(SessionKind.PUSH), ShoulderDay.LEGS) == (A.CHEST, A.TRICEPS)
    # Full body A and B share a key, so one pick covers both.
    fb = Answers(level=SOME, days_per_week=3, minutes_per_session=60)
    week = build_block(fb, choose_routine(fb), LIBRARY, 1, finishers={"full_body": "push-up"})[0]
    assert all(_burnouts(w) == ["push-up"] for w in week if w.kind == SessionKind.FULL_BODY)


def test_a_focus_never_adds_sets_to_a_finisher() -> None:
    answers = Answers(level=SOME, days_per_week=4, minutes_per_session=None)
    routine = choose_routine(answers)
    picks = {"upper": "push-up"}
    block = build_block(answers, routine, LIBRARY, 2, finishers=picks, focus=Focus.CHEST)
    rows = [e for week in block for w in week for e in w.exercises if e.burnout]
    assert rows and all(e.sets == 2 for e in rows)  # noqa: PLR2004
