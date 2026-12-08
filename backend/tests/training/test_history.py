"""Deeper progress rules (ADR 0041): one lift over time, its bests, and the block totals.
Pure: no database."""

from datetime import UTC, datetime, timedelta

from lock_in_mode_api.training import bests
from lock_in_mode_api.training import history as rules
from lock_in_mode_api.training.bests import SetValues

DAY0 = datetime(2026, 11, 2, 18, 0, tzinfo=UTC)


def _at(day: int) -> datetime:
    return DAY0 + timedelta(days=day)


def _lift(kg: float, reps: int) -> SetValues:
    return SetValues(kg, reps, None)


def _reps(reps: int) -> SetValues:
    return SetValues(None, reps, None)


def _hold(seconds: int) -> SetValues:
    return SetValues(None, None, seconds)


def _workout(day: int, *sets: SetValues) -> rules.WorkoutSets:
    return rules.WorkoutSets(_at(day), list(sets))


# --- the measure -----------------------------------------------------------------------


def test_ever_lifted_with_weight_means_weight() -> None:
    workouts = [_workout(0, _reps(12)), _workout(2, _lift(10, 8))]
    assert rules.measure_of(workouts) == "weight"


def test_bodyweight_means_reps_and_holds_mean_seconds() -> None:
    assert rules.measure_of([_workout(0, _reps(12))]) == "reps"
    assert rules.measure_of([_workout(0, _hold(30))]) == "seconds"
    assert rules.measure_of([]) is None


# --- the points ------------------------------------------------------------------------


def test_one_point_per_workout_at_its_top_set_with_its_volume() -> None:
    workouts = [
        _workout(3, _lift(42.5, 6), _lift(40, 8)),
        _workout(0, _lift(40, 8), _lift(40, 7)),  # given out of order: drawn in order
    ]
    drawn = rules.points(workouts, "weight")
    assert [(p.finished_at, p.value, p.sets, p.volume) for p in drawn] == [
        (_at(0), 40.0, 2, 600.0),  # 40×8 + 40×7
        (_at(3), 42.5, 2, 575.0),  # 42.5×6 + 40×8
    ]


def test_a_workout_with_nothing_in_the_measure_isnt_drawn_as_zero() -> None:
    workouts = [_workout(0, _lift(20, 10)), _workout(2, _reps(15)), _workout(4, _lift(22.5, 8))]
    assert [p.value for p in rules.points(workouts, "weight")] == [20.0, 22.5]


def test_reps_ignore_weighted_sets_and_holds_count_seconds() -> None:
    reps = rules.points([_workout(0, _reps(10), _reps(12))], "reps")
    assert [(p.value, p.volume) for p in reps] == [(12.0, 22.0)]
    holds = rules.points([_workout(0, _hold(30), _hold(45))], "seconds")
    assert [(p.value, p.volume) for p in holds] == [(45.0, 75.0)]


# --- every best, as the finish screens showed them ---------------------------------------


def test_bests_only_beat_earlier_workouts_and_the_first_time_is_never_one() -> None:
    workouts = [
        _workout(0, _reps(8)),  # the first time: nothing to beat
        _workout(2, _reps(8)),  # a tie isn't a best
        _workout(4, _reps(11)),
        _workout(6, _reps(10)),
        _workout(8, _reps(12)),
    ]
    steps = rules.best_steps(workouts)
    assert [(s.at, s.kind, s.value, s.previous) for s in steps] == [
        (_at(4), "reps", 11, 8),
        (_at(8), "reps", 12, 11),
    ]


def test_workouts_synced_together_dont_count_against_each_other() -> None:
    # Two workouts finished at the same moment (a weekend offline): both beat day 0 only.
    workouts = [_workout(0, _reps(8)), _workout(5, _reps(10)), _workout(5, _reps(12))]
    steps = rules.best_steps(workouts)
    assert [(s.value, s.previous) for s in steps] == [(10, 8), (12, 8)]


def test_weight_comes_first_like_the_finish_screen() -> None:
    workouts = [_workout(0, _lift(20, 10)), _workout(2, _lift(25, 6))]
    [step] = rules.best_steps(workouts)
    assert (step.kind, step.value, step.previous) == ("weight", 25, 20)


def test_the_timeline_matches_the_finish_screens_count() -> None:
    sequence = [8, 9, 9, 7, 12, 13, 13, 15]
    workouts = [_workout(day, _reps(reps)) for day, reps in enumerate(sequence)]
    batches = [[{"x": list(w.sets)}] for w in workouts]
    assert len(rules.best_steps(workouts)) == bests.count_bests(batches) == 4


# --- blocks ----------------------------------------------------------------------------


def test_new_best_counts_keep_the_shape_and_add_up_to_the_tile() -> None:
    batches = [
        [{"a": [_reps(8)], "b": [_hold(30)]}],
        [{"a": [_reps(10)], "b": [_hold(40)]}, {"a": [_reps(9)]}],  # same moment
        [{"a": [_reps(9)]}],
    ]
    assert bests.new_best_counts(batches) == [[0], [2, 1], [0]]
    assert bests.count_bests(batches) == 3


def test_block_totals_add_up_each_blocks_work() -> None:
    sets = [
        (1, "w1", _lift(40, 8)),
        (1, "w1", _reps(12)),
        (1, "w2", _hold(30)),
        (2, "w3", _lift(50, 5)),
        (2, "w3", _lift(50, 5)),
    ]
    totals = rules.block_totals(sets, {"w1": 0, "w2": 1, "w3": 2})
    assert [
        (t.block, t.workouts, t.sets, t.reps, t.volume_kg, t.hold_seconds, t.bests) for t in totals
    ] == [
        (1, 2, 3, 20, 320.0, 30, 1),
        (2, 1, 2, 10, 500.0, 0, 2),
    ]
