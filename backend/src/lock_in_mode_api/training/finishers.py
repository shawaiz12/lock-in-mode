"""Build-your-own finishers (ADR 0050, Lock In Pro): a burnout for the day's muscle. Pure.

A burnout is one bodyweight move done for as many good reps as they can, 1-2 sets, at the
end of a strength workout: push-ups after chest, pull-ups or a hang after back, pike
push-ups after shoulders, lunges or squats after legs, dips after triceps, chin-ups after
biceps (his call: push-ups and pull-ups belong here at the gym, never as the main lifts).

Pro users turn one on per day of their week and pick the move; days are matched by what
they train (`day_key`), so a finisher follows the day when the week is laid out again.
It counts in the day's minutes like every move (the main block makes room for it), and
there is none on the strength test, in the recovery week, in circuits, or for anyone with
a "yes" on the safety check.
"""

from collections.abc import Mapping, Sequence

from lock_in_mode_api.models.enums import FitnessLevel, SessionKind, ShoulderDay, SplitArea
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import ExerciseInfo, PlannedExercise
from lock_in_mode_api.training.routine import PlannedSession
from lock_in_mode_api.training.templates import STRENGTH_KINDS

A = SplitArea
S = SessionKind

# Each area's burnout moves, easiest first. Only the ones they can do (kit, safety) and not
# far past their level are offered.
MOVES: dict[SplitArea, tuple[str, ...]] = {
    A.CHEST: (
        "wall-push-up",
        "incline-push-up",
        "knee-push-up",
        "push-up",
        "close-grip-push-up",
        "decline-push-up",
    ),
    A.BACK: (
        "dead-hang",
        "negative-pull-up",
        "band-assisted-pull-up",
        "table-row",
        "chin-up",
        "pull-up",
    ),
    A.SHOULDERS: ("pike-push-up", "feet-elevated-pike-push-up"),
    A.LEGS: ("bodyweight-squat", "reverse-lunge", "walking-lunge", "one-and-a-half-squat"),
    A.TRICEPS: ("bench-dip", "close-grip-push-up", "bodyweight-triceps-extension"),
    A.BICEPS: ("underhand-table-row", "chin-up", "band-curl"),
}
STRETCH = 1  # a move may be this much harder than their level: it's one set to the end
SETS = {FitnessLevel.BEGINNER: 1, FitnessLevel.SOME_EXPERIENCE: 2, FitnessLevel.EXPERIENCED: 2}
# "As many good reps as you can": beginners stop 2 short, others 1, experienced at the end.
REPS_IN_RESERVE = {
    FitnessLevel.BEGINNER: 2,
    FitnessLevel.SOME_EXPERIENCE: 1,
    FitnessLevel.EXPERIENCED: 0,
}
REST_SECONDS = 60
SET_SECONDS = 45  # a set to the end takes a little longer than a planned one
NO_FINISHER_KINDS = frozenset({S.CIRCUIT})


def day_key(session: PlannedSession) -> str | None:
    """What a day trains, as a key: "chest+triceps" for a day of their own split, else the
    session kind ("push", "upper", "full_body"). None: not a strength day."""
    if session.kind not in STRENGTH_KINDS or session.kind in NO_FINISHER_KINDS:
        return None
    if session.kind == S.CUSTOM:
        return "+".join(a.value for a in session.areas)
    return session.kind.value


def day_areas(session: PlannedSession, shoulder_day: ShoulderDay) -> split_rules.Day:
    """The areas a strength day trains, its main one first."""
    if session.kind in split_rules.DEEP_KINDS:
        return split_rules.deep_areas(session.kind, shoulder_day)
    return split_rules.areas_of(session.kind, session.areas)


def choices(picker: Picker, areas: Sequence[SplitArea]) -> list[ExerciseInfo]:
    """The moves this user can do as a burnout on a day of these areas, main area first."""
    found: list[ExerciseInfo] = []
    for area in areas:
        for slug in MOVES[area]:
            move = picker.by_slug.get(slug)
            if move is None or move in found:
                continue
            if move.difficulty <= picker.cap + STRETCH:
                found.append(move)
    return found


def default_move(picker: Picker, areas: Sequence[SplitArea]) -> ExerciseInfo | None:
    """The app's pick for the main area: at home, the step the strength test placed them
    on; else one step under their level's hardest (a push-up for some experience), as a
    burnout is done to the end."""
    for area in areas:
        mine = choices(picker, (area,))
        if mine:

            def distance(move: ExerciseInfo) -> tuple[int, int]:
                target = picker.rungs.get(move.movement_slot, picker.cap - 1)
                return abs(move.difficulty - target), -move.difficulty

            return min(mine, key=distance)
    return None


def chosen_move(
    picker: Picker, session: PlannedSession, picks: Mapping[str, str], shoulder_day: ShoulderDay
) -> ExerciseInfo | None:
    """The burnout this day gets: their pick for the day, if they can still do it (else the
    app's pick for the day). None: they haven't turned one on, or it's no strength day."""
    key = day_key(session)
    if key is None or key not in picks:
        return None
    areas = day_areas(session, shoulder_day)
    offered = {m.slug: m for m in choices(picker, areas)}
    return offered.get(picks[key]) or default_move(picker, areas)


def burnout(move: ExerciseInfo, level: FitnessLevel) -> PlannedExercise:
    """1 set for beginners, 2 for others, as many good reps (or seconds) as they can."""
    return PlannedExercise(
        slug=move.slug,
        name=move.name,
        movement=move.movement_slot,
        sets=SETS[level],
        reps_min=None,
        reps_max=None,
        seconds=None,
        rest_seconds=REST_SECONDS,
        reps_in_reserve=REPS_IN_RESERVE[level],
        rest_floor=REST_SECONDS,
        burnout=True,
    )


def seconds_for(level: FitnessLevel) -> int:
    """How long a burnout takes: its sets and the rests between them."""
    return SETS[level] * (SET_SECONDS + REST_SECONDS)
