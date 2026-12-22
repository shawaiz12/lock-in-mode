"""Lifetime totals (ADR 0053): which counts get the gold line."""

from lock_in_mode_api.training.totals import is_milestone


def test_round_numbers_are_milestones_and_never_stop() -> None:
    found = [n for n in range(0, 401) if is_milestone(n)]
    assert found == [10, 25, 50, 100, 150, 200, 250, 300, 350, 400]
