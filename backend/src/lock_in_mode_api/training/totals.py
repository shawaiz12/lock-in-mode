"""Lifetime totals (ADR 0053): numbers that only go up, so there's no finish line and
nothing to lose. Pure rules, no database."""

FIRST_MILESTONES = frozenset({10, 25})
MILESTONE_EVERY = 50


def is_milestone(workouts: int) -> bool:
    """10, 25, 50, then every 50 (100, 150, 200 …): the finish screen's gold line."""
    return workouts in FIRST_MILESTONES or (workouts > 0 and workouts % MILESTONE_EVERY == 0)
