"""Assisted machines (ADR 0058): the kg is help, so progress means less of it."""

from datetime import UTC, datetime, timedelta

import pytest

from lock_in_mode_api.models.enums import Feedback, ProgressChange
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.training import comeback, history
from lock_in_mode_api.training.bests import Best, best_of, logged, merge, new_best
from lock_in_mode_api.training.exercise_rules import ASSISTED
from lock_in_mode_api.training.progression import (
    Logged,
    Move,
    Served,
    Target,
    after_workout,
    step_back,
    step_up,
)

C = ProgressChange
SLUG = "assisted-pull-up-machine"
MACHINE = Move(timed=False, weight_step=5, assisted=True)
SERVED = Served(sets=3, reps_min=8, reps_max=12, seconds=None, weight_kg=40)
NOW = datetime(2026, 12, 29, tzinfo=UTC)


def _sets(*kg: float, reps: int = 12) -> dict[int, Logged]:
    return {n: Logged(reps, w, None) for n, w in enumerate(kg, start=1)}


def test_every_assisted_slug_is_in_the_library() -> None:
    """And every exercise whose steps speak of assistance weight is one."""
    library = load_library().exercises
    assert {e.slug for e in library if "assistance weight" in " ".join(e.steps)} == ASSISTED


# --- progression ---------------------------------------------------------------------------


def test_the_top_on_every_set_means_less_help() -> None:
    step = after_workout(MACHINE, Target(weight_kg=40), SERVED, _sets(40, 40, 40), None)
    assert (step.change, step.target.weight_kg) == (C.LESS_HELP, 35)


def test_the_most_help_used_is_the_base() -> None:
    step = after_workout(MACHINE, Target(weight_kg=30), SERVED, _sets(30, 35, 40), None)
    assert step.target.weight_kg == 35


def test_the_last_pin_earns_a_set_then_stays() -> None:
    step = step_up(MACHINE, Target(weight_kg=5), SERVED, 5)
    assert (step.change, step.target.set_change, step.target.weight_kg) == (C.EXTRA_SET, 1, 5)
    again = step_up(MACHINE, step.target, SERVED, 5)
    assert again.change is None and again.target.weight_kg == 5


def test_stepping_back_is_more_help_after_the_extra_set() -> None:
    extra = step_back(MACHINE, Target(weight_kg=30, set_change=1), SERVED, 30)
    assert extra.change == C.FEWER_SETS
    step = step_back(MACHINE, Target(weight_kg=30), SERVED, 30)
    assert (step.change, step.target.weight_kg) == (C.MORE_HELP, 35)


def test_too_hard_never_takes_help_away() -> None:
    step = after_workout(
        MACHINE, Target(weight_kg=40), SERVED, _sets(40, 40, 40), Feedback.TOO_HARD
    )
    assert step.target.weight_kg == 40


@pytest.mark.parametrize(
    ("ease", "help_kg"),
    [(comeback.EASY_WEEK, 45), (comeback.RAMP[0], 50), (comeback.RAMP[1], 45),
     (comeback.RAMP[2], 45)],
)  # fmt: skip
def test_a_comeback_gives_more_help(ease: comeback.Ease, help_kg: float) -> None:
    eased = comeback.ease(
        SERVED, ease, planned_reps_min=8, timed=False, weight_step=5, assisted=True
    )
    assert eased.weight_kg == help_kg


# --- bests and history --------------------------------------------------------------------


def test_the_least_help_is_the_best() -> None:
    before = best_of([logged(SLUG, 40, 10, None), logged(SLUG, 45, 12, None)])
    assert before == Best(help_kg=40)  # its reps are no bodyweight best either
    assert new_best(best_of([logged(SLUG, 35, 8, None)]), before) == ("help", 35, 40)
    assert new_best(best_of([logged(SLUG, 45, 12, None)]), before) is None
    assert merge(before, Best(help_kg=35)).help_kg == 35


def test_other_lifts_are_as_before() -> None:
    assert best_of([logged("barbell-bench-press", 40, 8, None)]) == Best(weight_kg=40)


def test_the_graph_is_in_help_and_blocks_dont_add_it_up() -> None:
    workouts = [
        history.WorkoutSets(
            NOW + timedelta(days=n), [logged(SLUG, kg, 10, None), logged(SLUG, kg + 5, 8, None)]
        )
        for n, kg in enumerate((40, 45, 35))
    ]
    assert history.measure_of(workouts) == "help"
    points = history.points(workouts, "help")
    assert [(p.value, p.volume) for p in points] == [(40, 18), (45, 18), (35, 18)]
    steps = history.best_steps(workouts)
    assert [(s.kind, s.value, s.previous) for s in steps] == [("help", 35, 40)]
    [total] = history.block_totals(
        [(1, "a", logged(SLUG, 40, 10, None)), (1, "a", logged("goblet-squat", 20, 10, None))], {}
    )
    assert (total.reps, total.volume_kg) == (20, 200)
