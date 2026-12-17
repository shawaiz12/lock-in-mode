"""How long a main block takes (KB section 9). Shared by the builder (sessions.py) and focus
blocks (focus.py). Pure."""

from collections.abc import Sequence

from lock_in_mode_api.models.enums import WorkoutFormat
from lock_in_mode_api.training.plan_types import PlannedExercise

SET_WORK_SECONDS = 40  # one set is about 40 s of work (KB section 9)
SUPERSET_TIME_FACTOR = 0.6  # a superset pair shares its rest: about 40% faster
CIRCUIT_ROUND_REST = 60


def _work_seconds(exercise: PlannedExercise) -> int:
    return exercise.seconds if exercise.seconds is not None else SET_WORK_SECONDS


def timed_seconds(moves: Sequence[PlannedExercise]) -> float:
    """Intervals, continuous cardio, flows, warm-ups and cool-downs: work plus rest, per set."""
    return float(sum(m.sets * ((m.seconds or SET_WORK_SECONDS) + m.rest_seconds) for m in moves))


def estimate_seconds(exercises: Sequence[PlannedExercise], fmt: WorkoutFormat) -> float:
    """Main-block time: a set is ~40 s of work plus its rest; a pair shares its rest."""
    if not exercises:
        return 0.0
    if fmt in (WorkoutFormat.INTERVALS, WorkoutFormat.CONTINUOUS, WorkoutFormat.FLOW):
        return timed_seconds(exercises)
    if fmt == WorkoutFormat.CIRCUIT:
        rounds = exercises[0].sets
        per_round = sum(_work_seconds(e) + e.rest_seconds for e in exercises)
        return rounds * per_round + (rounds - 1) * CIRCUIT_ROUND_REST
    total = 0.0
    for group in sorted({e.group for e in exercises}):
        members = [e for e in exercises if e.group == group]
        seconds = sum(e.sets * (_work_seconds(e) + e.rest_seconds) for e in members)
        total += seconds * (SUPERSET_TIME_FACTOR if len(members) > 1 else 1)
    return total
