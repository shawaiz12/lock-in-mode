"""Skill tracks (ADR 0048, Lock In Pro): steps to one move, practised inside the plan. Pure.

A track is a short ladder of exercises from the library. Its current step is practised for
2 sets at the start of workouts that already train that movement (a push-up track goes where
there's a horizontal push). Hitting the step's target on both sets in 2 workouts earns the
next step; the last step's target done twice finishes the track.

Up to two tracks at once (his pick). A workout never runs past its minutes for them: when
both don't fit, it does one, and the tracks take turns (sessions.build_session).
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from lock_in_mode_api.models.enums import FitnessLevel, MovementSlot, SkillTrack
from lock_in_mode_api.training.plan_types import BuildInputs, ExerciseInfo, PlannedExercise

T = SkillTrack
M = MovementSlot

TRACK_SETS = 2
TRACK_REST_SECONDS = 90
TRACK_REPS_IN_RESERVE = 1  # close to the target: the reps are the test
HITS_TO_MOVE_UP = 2
MAX_ACTIVE = 2


@dataclass(frozen=True)
class Step:
    slug: str
    reps: int | None = None  # the target on both sets
    seconds: int | None = None  # holds (dead hang)

    @property
    def target(self) -> str:
        return f"{self.seconds} s" if self.seconds is not None else f"{self.reps} reps"


@dataclass(frozen=True)
class Track:
    movement: MovementSlot
    steps: tuple[Step, ...]
    needs_some_experience: bool = False
    shoulders: bool = False  # loads the shoulders overhead: not with a shoulder limit


TRACKS: dict[SkillTrack, Track] = {
    T.PULL_UP: Track(
        M.VERTICAL_PULL,
        (
            Step("dead-hang", seconds=30),
            Step("negative-pull-up", reps=5),
            Step("band-assisted-pull-up", reps=6),  # home with a band
            Step("assisted-pull-up-machine", reps=8),  # the gym's version of the same step
            Step("chin-up", reps=5),
            Step("pull-up", reps=5),
        ),
    ),
    T.PUSH_UP: Track(
        M.HORIZONTAL_PUSH,
        (
            Step("wall-push-up", reps=15),
            Step("incline-push-up", reps=12),
            Step("knee-push-up", reps=12),
            Step("push-up", reps=8),
        ),
    ),
    T.HANDSTAND_PUSH_UP: Track(
        M.VERTICAL_PUSH,
        (
            Step("pike-push-up", reps=10),
            Step("feet-elevated-pike-push-up", reps=8),
            Step("wall-handstand-push-up", reps=5),
        ),
        needs_some_experience=True,
        shoulders=True,
    ),
}


def steps_for(track: SkillTrack, usable: Mapping[str, ExerciseInfo]) -> list[Step]:
    """The steps they can do with their kit and limits: a band at home, the machine at the
    gym; a missing band skips that step."""
    return [step for step in TRACKS[track].steps if step.slug in usable]


def why_not(
    track: SkillTrack, answers: BuildInputs, usable: Mapping[str, ExerciseInfo]
) -> str | None:
    """None: they can start it. Else the reason, in plain words."""
    spec = TRACKS[track]
    if spec.shoulders and "shoulders" in answers.limits:
        return "Not while you train around your shoulders."
    if spec.shoulders and answers.needs_low_intensity:
        return "Not with your safety check: it loads your shoulders overhead."
    if spec.needs_some_experience and answers.level == FitnessLevel.BEGINNER:
        return "Opens up once you move past beginner."
    steps = steps_for(track, usable)
    if not steps or steps[-1].slug != spec.steps[-1].slug:
        return "Needs a pull-up bar." if track == T.PULL_UP else "Not with your kit."
    return None


def item(track: SkillTrack, step: Step, exercise: ExerciseInfo) -> PlannedExercise:
    """The practice sets: up to the target, 2 sets."""
    if step.seconds is not None:
        reps_min = reps_max = None
    else:
        assert step.reps is not None
        reps_min, reps_max = max(1, math.ceil(step.reps / 2)), step.reps
    return PlannedExercise(
        slug=exercise.slug,
        name=exercise.name,
        movement=exercise.movement_slot,
        sets=TRACK_SETS,
        reps_min=reps_min,
        reps_max=reps_max,
        seconds=step.seconds,
        rest_seconds=TRACK_REST_SECONDS,
        reps_in_reserve=TRACK_REPS_IN_RESERVE,
        rest_floor=60,
        track=track,
    )


def hit(step: Step, logged: Sequence[tuple[int | None, int | None]]) -> bool:
    """Both sets at the target: (reps, seconds) per logged set."""
    good = [
        (step.seconds is not None and (seconds or 0) >= step.seconds)
        or (step.reps is not None and (reps or 0) >= step.reps)
        for reps, seconds in logged
    ]
    return sum(good) >= TRACK_SETS


def index_of(track: SkillTrack, slug: str) -> int:
    return next(i for i, s in enumerate(TRACKS[track].steps) if s.slug == slug)


def next_step(track: SkillTrack, slug: str, usable: Mapping[str, ExerciseInfo]) -> Step | None:
    """The step after this one they can do. None: this was the last (the track is done)."""
    later = TRACKS[track].steps[index_of(track, slug) + 1 :]
    return next((s for s in later if s.slug in usable), None)


def first_step(track: SkillTrack, usable: Mapping[str, ExerciseInfo]) -> Step:
    return steps_for(track, usable)[0]


def step_of(track: SkillTrack, slug: str) -> Step:
    return TRACKS[track].steps[index_of(track, slug)]


def step_of_any(slug: str) -> Step:
    """A step by its slug, whatever the track (the slugs don't repeat across tracks)."""
    return next(s for t in TRACKS.values() for s in t.steps if s.slug == slug)
