"""The buddy's build stage (ADR 0038): kept weeks, the quiet long-break drop, the win-back."""

from datetime import UTC, date, datetime, timedelta

import pytest

from lock_in_mode_api.models.enums import Goal
from lock_in_mode_api.training import buddy as rules
from lock_in_mode_api.training.week import monday

START = datetime(2026, 1, 5, 18, 0, tzinfo=UTC)  # a Monday evening


def kept_weeks_of(n: int, start: datetime = START, per_week: int = 2) -> list[datetime]:
    """`n` kept weeks in a row: `per_week` workouts each, a day apart."""
    return [start + timedelta(weeks=w, days=d) for w in range(n) for d in range(per_week)]


def build(times: list[datetime], now: datetime, goal: Goal = Goal.BUILD_MUSCLE) -> rules.Build:
    return rules.build(times, [monday(t.date()) for t in times], rules.path_for(goal), now)


def after(times: list[datetime], days: int = 1) -> datetime:
    return max(times) + timedelta(days=days)


@pytest.mark.parametrize(
    ("kept", "stage", "next_at"),
    [(0, 1, 4), (3, 1, 4), (4, 2, 12), (11, 2, 12), (12, 3, None), (40, 3, None)],
)
def test_the_stage_follows_kept_weeks(kept: int, stage: int, next_at: int | None) -> None:
    times = kept_weeks_of(kept)
    b = build(times, after(times) if times else START)
    assert (b.stage, b.kept_weeks, b.next_stage_at) == (stage, kept, next_at)


def test_a_week_with_one_workout_does_not_count() -> None:
    times = kept_weeks_of(5, per_week=1)
    assert build(times, after(times)).kept_weeks == 0


def test_gaps_pause_the_count_and_never_reset_it() -> None:
    first = kept_weeks_of(2)
    # two weeks off (short of a long break), then two more kept weeks
    later = kept_weeks_of(2, start=max(first) + timedelta(days=20))
    b = build(first + later, after(later))
    assert (b.kept_weeks, b.stage) == (4, 2)


def test_the_week_in_progress_counts_once_its_kept() -> None:
    times = kept_weeks_of(4)
    in_progress = times[:-1]  # this week has 1 workout so far
    assert build(in_progress, after(in_progress, 0)).stage == 1
    assert build(times, after(times, 0)).stage == 2


def test_the_fat_loss_goal_starts_on_the_chubby_path() -> None:
    assert build([], START, Goal.LOSE_FAT).path == "chubby"
    for goal in Goal:
        if goal is not Goal.LOSE_FAT:
            assert build([], START, goal).path == "lean"


def test_a_long_break_drops_one_stage_quietly() -> None:
    times = kept_weeks_of(12)
    assert build(times, after(times, 28)).stage == 3  # 28 days: still the easy-week band
    away = build(times, after(times, 29))
    assert (away.stage, away.resting_drop, away.win_back_left) == (2, True, 3)
    assert away.kept_weeks == 12  # the count itself is never touched


def test_never_below_stage_one() -> None:
    times = kept_weeks_of(2)
    away = build(times, after(times, 60))
    assert (away.stage, away.resting_drop, away.win_back_left) == (1, False, 0)


def test_three_workouts_win_the_stage_back() -> None:
    before = kept_weeks_of(4)
    back = [max(before) + timedelta(days=40 + d) for d in range(3)]
    for n, left in ((1, 2), (2, 1), (3, 0)):
        b = build(before + back[:n], after(back[:n]))
        assert b.win_back_left == left
        assert b.stage == (1 if left else 2)


def test_only_the_latest_break_counts() -> None:
    before = kept_weeks_of(12)
    once = [max(before) + timedelta(days=40 + d) for d in range(3)]  # won back
    again = [max(once) + timedelta(days=50)]  # a second break, one workout back
    b = build(before + once + again, after(again))
    assert (b.stage, b.win_back_left) == (2, 2)  # one stage down at most, never two


def test_kept_weeks_counts_by_calendar_week() -> None:
    sunday, next_monday = date(2026, 1, 11), date(2026, 1, 12)
    assert rules.kept_weeks([monday(sunday), monday(next_monday)]) == 0
    assert rules.kept_weeks([monday(sunday), monday(sunday)]) == 1


# --- the finish screen's moment (ADR 0039) ------------------------------------------------


def moment(times: list[datetime], this: datetime | None = None) -> rules.Moment | None:
    return rules.moment(times, [monday(t.date()) for t in times], this or max(times), "lean")


def test_a_plain_finish_changes_nothing() -> None:
    times = kept_weeks_of(1)
    assert moment(times) == rules.Moment(1, 1, won_back=False, comeback=False)


def test_the_workout_that_keeps_the_4th_week_is_the_new_stage() -> None:
    times = kept_weeks_of(4)
    assert moment(times) == rules.Moment(1, 2, won_back=False, comeback=False)
    assert moment(times, times[-2]) == rules.Moment(1, 1, won_back=False, comeback=False)


def test_the_first_workout_after_two_weeks_away_is_a_comeback() -> None:
    times = kept_weeks_of(1)
    back = max(times) + timedelta(days=14)
    m = moment([*times, back])
    assert m is not None and m.comeback
    nearly = max(times) + timedelta(days=13)
    m = moment([*times, nearly])
    assert m is not None and not m.comeback
    again = moment([*times, back, back + timedelta(days=1)])
    assert again is not None and not again.comeback  # once per break


def test_the_third_workout_back_wins_the_stage_back() -> None:
    before = kept_weeks_of(4)
    back = [max(before) + timedelta(days=40 + d) for d in range(3)]
    first = moment(before + back[:1])
    assert first == rules.Moment(1, 1, won_back=False, comeback=True)  # the drop stays quiet
    third = moment(before + back)
    assert third == rules.Moment(1, 2, won_back=True, comeback=False)


def test_a_workout_with_nothing_ticked_has_no_moment() -> None:
    times = kept_weeks_of(1)
    assert moment(times, max(times) + timedelta(hours=1)) is None


def test_a_late_synced_older_workout_sees_its_own_time() -> None:
    times = kept_weeks_of(4)
    # the 7th workout finished offline and synced after the 8th: it didn't keep week 4 yet
    assert moment(times, times[-2]) == rules.Moment(1, 1, won_back=False, comeback=False)


# --- the starting body kept (ADR 0043) ----------------------------------------------------


def test_the_starting_body_follows_the_goal_until_one_is_kept() -> None:
    assert rules.start_path(Goal.LOSE_FAT, None) == "chubby"
    assert rules.start_path(Goal.STRENGTH, None) == "lean"
    assert rules.start_path(Goal.STRENGTH, "chubby") == "chubby"
    assert rules.start_path(Goal.LOSE_FAT, "lean") == "lean"


@pytest.mark.parametrize(
    ("old", "new", "kept", "trained", "result"),
    [
        # After training starts, a goal with the other body keeps the one they started with.
        (Goal.LOSE_FAT, Goal.BUILD_MUSCLE, None, True, "chubby"),
        (Goal.STRENGTH, Goal.LOSE_FAT, None, True, "lean"),
        # Before workout 1 there's no buddy yet to keep: the body follows the goal.
        (Goal.LOSE_FAT, Goal.BUILD_MUSCLE, None, False, None),
        # Same body either way: nothing to keep.
        (Goal.STRENGTH, Goal.STAMINA, None, True, None),
        # Once kept, kept (even going back to the first goal).
        (Goal.BUILD_MUSCLE, Goal.LOSE_FAT, "chubby", True, "chubby"),
        (Goal.LOSE_FAT, Goal.STAMINA, "lean", True, "lean"),
    ],
)
def test_which_body_is_kept_when_the_goal_changes(
    old: Goal, new: Goal, kept: rules.Path | None, trained: bool, result: rules.Path | None
) -> None:
    assert rules.path_to_keep(old, new, kept, trained) == result
