"""Skill tracks (ADR 0048, Lock In Pro): starting, stopping, and earning the next step.

Starting or stopping a track rebuilds the rest of the block (the practice sets come in or go
out of the workouts still to do); a workout already started keeps its rows. A step is earned
in `after_finish`: the step's target on both sets in 2 workouts since it started. The rules
are in training/tracks.py; which workouts get the sets, in training/sessions.py.

Tracks are built into workouts only while Pro (plans.tracks_for_build). When Pro ends, the
next rebuild or block leaves them out; their steps stay saved for later.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Exercise,
    PlannedWorkoutExercise,
    Profile,
    SetLog,
    SkillTrackProgress,
    WorkoutSession,
)
from lock_in_mode_api.models.enums import SkillTrack
from lock_in_mode_api.schemas.tracks import TrackMoment, TrackRead, TracksRead, TrackStepRead
from lock_in_mode_api.services import events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.training import tracks as rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import ExerciseInfo, PlanAnswers


class ProfileNotFoundError(Exception):
    """Before onboarding. Callers answer 404."""


class TrackNotAvailableError(Exception):
    """Not for their kit, limits or level (or an unknown step). Callers answer 409."""


class TooManyTracksError(Exception):
    """Two are running already. Callers answer 409."""


@dataclass(frozen=True)
class _Setup:
    answers: PlanAnswers
    usable: dict[str, ExerciseInfo]


async def _setup(session: AsyncSession, user_id: uuid.UUID) -> _Setup:
    """Raises ProfileNotFoundError before onboarding."""
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ProfileNotFoundError
    answers = PlanAnswers.of(profile)
    library = await plan_service.exercise_library(session)
    return _Setup(answers, Picker(answers, library).by_slug)


async def _rows(session: AsyncSession, user_id: uuid.UUID) -> dict[SkillTrack, SkillTrackProgress]:
    found = await session.scalars(
        select(SkillTrackProgress).where(SkillTrackProgress.user_id == user_id)
    )
    return {row.track: row for row in found}


async def hits(
    session: AsyncSession, user_id: uuid.UUID, track: SkillTrack, slug: str, since: datetime
) -> int:
    """Finished workouts since `since` with this step's target on both sets."""
    step = rules.step_of(track, slug)
    logged = await session.execute(
        select(SetLog.session_id, SetLog.reps, SetLog.seconds)
        .join(PlannedWorkoutExercise, PlannedWorkoutExercise.id == SetLog.planned_exercise_id)
        .join(Exercise, Exercise.id == PlannedWorkoutExercise.exercise_id)
        .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
        .where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.finished_at.is_not(None),
            WorkoutSession.started_at >= since,
            PlannedWorkoutExercise.skill_track == track,
            Exercise.slug == slug,
        )
    )
    per_session: dict[uuid.UUID, list[tuple[int | None, int | None]]] = {}
    for session_id, reps, seconds in logged:
        per_session.setdefault(session_id, []).append((reps, seconds))
    return sum(1 for sets in per_session.values() if rules.hit(step, sets))


def _step_read(slug: str, setup: _Setup) -> TrackStepRead:
    step = rules.step_of_any(slug)
    exercise = setup.usable.get(slug)
    return TrackStepRead(
        slug=slug,
        name=exercise.name if exercise is not None else slug,
        reps=step.reps,
        seconds=step.seconds,
        sets=rules.TRACK_SETS,
    )


async def read_tracks(session: AsyncSession, user_id: uuid.UUID) -> TracksRead:
    """Raises ProfileNotFoundError before onboarding."""
    setup = await _setup(session, user_id)
    rows = await _rows(session, user_id)
    tracks = []
    for track in SkillTrack:
        row = rows.get(track)
        steps = rules.steps_for(track, setup.usable) or list(rules.TRACKS[track].steps)
        slugs = [s.slug for s in steps]
        current = row.step if row is not None else None
        tracks.append(
            TrackRead(
                track=track,
                steps=[_step_read(slug, setup) for slug in slugs],
                why_not=rules.why_not(track, setup.answers, setup.usable),
                active=row is not None and row.active and row.done_at is None,
                step=current,
                step_number=None if current not in slugs else slugs.index(current) + 1,
                hits=0
                if row is None or row.done_at is not None
                else await hits(session, user_id, track, row.step, row.step_started_at),
                hits_needed=rules.HITS_TO_MOVE_UP,
                done_at=None if row is None else row.done_at,
            )
        )
    return TracksRead(
        tracks=tracks,
        pro=await pro_service.is_pro(session, user_id),
        max_active=rules.MAX_ACTIVE,
    )


async def start(
    session: AsyncSession, user_id: uuid.UUID, track: SkillTrack, step: str | None
) -> TracksRead:
    """Start (or go on with) a track, from `step` or where they were (Pro; the route
    checks). The rest of the block gets its practice sets now."""
    setup = await _setup(session, user_id)
    if rules.why_not(track, setup.answers, setup.usable) is not None:
        raise TrackNotAvailableError
    usable_steps = [s.slug for s in rules.steps_for(track, setup.usable)]
    if step is not None and step not in usable_steps:
        raise TrackNotAvailableError
    rows = await _rows(session, user_id)
    running = [r for r in rows.values() if r.active and r.done_at is None and r.track != track]
    if len(running) >= rules.MAX_ACTIVE:
        raise TooManyTracksError
    now = await session.scalar(select(func.now()))
    assert now is not None
    row = rows.get(track)
    if row is None:
        row = SkillTrackProgress(user_id=user_id, track=track, step=step or usable_steps[0])
        session.add(row)
        row.started_at = row.step_started_at = now
    else:
        if row.done_at is not None or (step is not None and step != row.step):
            row.step = step or usable_steps[0]
            row.step_started_at = now
            row.done_at = None
        if not row.active:
            row.started_at = now  # the newest track takes its turn second
        row.active = True
    if row.step not in usable_steps:  # kit changed: the nearest step they can do
        row.step = usable_steps[0]
        row.step_started_at = now
    await session.flush()
    await events.track_started(session, user_id, track.value, row.step)
    await plan_service.rebuild_pending(session, user_id)
    await session.commit()
    return await read_tracks(session, user_id)


async def stop(session: AsyncSession, user_id: uuid.UUID, track: SkillTrack) -> TracksRead:
    """Stop a track (free): its practice sets leave the workouts still to do; the step is
    kept for when they start it again."""
    row = (await _rows(session, user_id)).get(track)
    if row is not None and row.active:
        row.active = False
        await session.flush()
        await plan_service.rebuild_pending(session, user_id)
    await session.commit()
    return await read_tracks(session, user_id)


async def after_finish(
    session: AsyncSession, workout_session: WorkoutSession, main: list[PlannedWorkoutExercise]
) -> list[TrackMoment]:
    """A finished workout with track sets: earned the next step, or finished the track?
    The caller rebuilds the block when anything moved (the new step's sets go in)."""
    user_id = workout_session.user_id
    practised = {row.skill_track for row in main if row.skill_track is not None}
    if not practised:
        return []
    rows = await _rows(session, user_id)
    setup: _Setup | None = None
    moments: list[TrackMoment] = []
    for track in SkillTrack:
        row = rows.get(track)
        if track not in practised or row is None or row.done_at is not None:
            continue
        earned = await hits(session, user_id, track, row.step, row.step_started_at)
        if earned < rules.HITS_TO_MOVE_UP:
            continue
        setup = setup or await _setup(session, user_id)
        before = row.step
        after = rules.next_step(track, before, setup.usable)
        assert workout_session.finished_at is not None
        if after is None:
            row.done_at = workout_session.finished_at
            row.active = False
        else:
            row.step = after.slug
            # The database's clock, like every session's start (never mix in the app's):
            # this workout's own sets are the old step's, so it never counts for the new one.
            row.step_started_at = workout_session.started_at
        slugs = [s.slug for s in rules.steps_for(track, setup.usable)]
        await events.track_stepped(session, user_id, track.value, row.step, after is None)
        moments.append(
            TrackMoment(
                track=track,
                step_from=_step_read(before, setup),
                step_to=None if after is None else _step_read(after.slug, setup),
                step_number=len(slugs) if after is None else slugs.index(after.slug) + 1,
                steps=len(slugs),
                done=after is None,
            )
        )
    await session.flush()
    return moments
