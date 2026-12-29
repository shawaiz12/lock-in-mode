"""Every past workout, set by set, and fixing a wrong number in one (ADR 0056).

Nothing is saved to make the list: it is read from the sets, so a fixed number is right
everywhere that reads them (bests, graphs, totals, the pre-fill) at once.

What a fix never touches: XP, levels, streaks and the week. Those were earned by training,
and fixing a typo is not training. What it does touch: the weight suggested next time,
because 100 typed instead of 10 must not come back as "try 102.5 kg".
"""

import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import Integer, Select, cast, func, or_, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Exercise,
    ExerciseTarget,
    Plan,
    PlannedWorkout,
    PlannedWorkoutExercise,
    SetLog,
    WorkoutSession,
)
from lock_in_mode_api.models.enums import WorkoutPart
from lock_in_mode_api.schemas.exercise import ExerciseRef
from lock_in_mode_api.schemas.past_workouts import (
    PastExercise,
    PastSet,
    PastSetFix,
    PastWorkout,
    PastWorkoutDetail,
    PastWorkouts,
)
from lock_in_mode_api.services import bests as bests_service
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.training.exercise_rules import ASSISTED
from lock_in_mode_api.training.plan_types import is_weighted
from lock_in_mode_api.training.progression import weight_step

LONGEST = timedelta(hours=4)  # longer than this: left open, not trained
_ORDER = tuple(WorkoutPart)  # warm-up, main, finisher, cool-down


class PastWorkoutNotFoundError(Exception):
    """No finished workout of this user with this id and a ticked set. Callers answer 404."""


class SetNotLoggedError(Exception):
    """That set wasn't ticked in that workout. Callers answer 404."""


def _finished(user_id: uuid.UUID) -> Select[*tuple[Any, ...]]:
    """Finished workouts with their numbers. The join on the sets drops unticked ones."""
    return (
        select(
            WorkoutSession.id,
            WorkoutSession.planned_workout_id,
            WorkoutSession.started_at,
            WorkoutSession.finished_at,
            WorkoutSession.feedback,
            PlannedWorkout.title,
            PlannedWorkout.week,
            Plan.block_number,
            func.count(SetLog.id).label("sets"),
            func.coalesce(
                func.sum(SetLog.weight_kg * cast(SetLog.reps, Integer)).filter(
                    Exercise.slug.not_in(ASSISTED)  # help isn't weight lifted (ADR 0058)
                ),
                0,
            ).label("volume"),
        )
        .join(SetLog, SetLog.session_id == WorkoutSession.id)
        .join(PlannedWorkoutExercise, PlannedWorkoutExercise.id == SetLog.planned_exercise_id)
        .join(Exercise, Exercise.id == PlannedWorkoutExercise.exercise_id)
        .join(PlannedWorkout, PlannedWorkout.id == WorkoutSession.planned_workout_id)
        .join(Plan, Plan.id == PlannedWorkout.plan_id)
        .where(WorkoutSession.user_id == user_id, WorkoutSession.finished_at.is_not(None))
        .group_by(WorkoutSession.id, PlannedWorkout.id, Plan.id)
    )


def minutes_between(started_at: datetime, finished_at: datetime) -> int | None:
    took = finished_at - started_at
    return None if took > LONGEST else max(1, round(took.total_seconds() / 60))


def _row(found: Any) -> PastWorkout:
    return PastWorkout(
        workout_id=found.planned_workout_id,
        title=found.title,
        block=found.block_number,
        week=found.week,
        finished_at=found.finished_at,
        minutes=minutes_between(found.started_at, found.finished_at),
        sets=found.sets,
        volume_kg=float(found.volume),
    )


async def read_page(
    session: AsyncSession, user_id: uuid.UUID, before: uuid.UUID | None, limit: int
) -> PastWorkouts:
    """Newest first. `before`: the `next` of the page before, a workout's id."""
    query = _finished(user_id)
    if before is not None:
        last = (
            await session.execute(
                select(WorkoutSession.finished_at, WorkoutSession.id).where(
                    WorkoutSession.user_id == user_id,
                    WorkoutSession.planned_workout_id == before,
                    WorkoutSession.finished_at.is_not(None),
                )
            )
        ).one_or_none()
        if last is None:
            raise PastWorkoutNotFoundError
        # Both columns: two workouts finished in the same instant are never skipped.
        query = query.where(tuple_(WorkoutSession.finished_at, WorkoutSession.id) < tuple(last))
    rows = (
        await session.execute(
            query.order_by(WorkoutSession.finished_at.desc(), WorkoutSession.id.desc()).limit(
                limit + 1  # one more, to know if there's another page
            )
        )
    ).all()
    page = [_row(r) for r in rows[:limit]]
    return PastWorkouts(
        workouts=page, next=page[-1].workout_id if page and len(rows) > limit else None
    )


async def read_one(
    session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID
) -> PastWorkoutDetail:
    found = (
        await session.execute(
            _finished(user_id).where(WorkoutSession.planned_workout_id == workout_id)
        )
    ).one_or_none()
    if found is None:
        raise PastWorkoutNotFoundError
    logged: dict[uuid.UUID, list[SetLog]] = defaultdict(list)
    for log in await session.scalars(
        select(SetLog)
        .where(SetLog.session_id == found.id)
        .order_by(SetLog.set_number)
        .execution_options(populate_existing=True)
    ):
        logged[log.planned_exercise_id].append(log)
    workout = await plan_service.load_workout(session, user_id, workout_id)
    return PastWorkoutDetail(
        **_row(found).model_dump(),
        feedback=found.feedback,
        exercises=[
            PastExercise(
                planned_exercise_id=row.id,
                part=row.part,
                exercise=ExerciseRef.model_validate(row.exercise),
                weighted=is_weighted(row.exercise),
                weight_step=weight_step(
                    row.exercise.equipment, row.exercise.also_needs, row.exercise.movement_slot
                ),
                sets=[
                    PastSet(
                        set_number=s.set_number,
                        reps=s.reps,
                        weight_kg=s.weight_kg,
                        seconds=s.seconds,
                    )
                    for s in logged[row.id]
                ],
            )
            for part in _ORDER
            for row in workout.exercises
            if row.part == part and row.id in logged
        ],
        new_bests=await bests_service.new_bests(session, user_id, found.id, found.finished_at),
    )


# --- fixing a number ------------------------------------------------------------------------


async def _easiest(
    session: AsyncSession, session_id: uuid.UUID, row: PlannedWorkoutExercise
) -> float | None:
    """What progression works from (ADR 0019): the lightest planned set with a weight, or
    the most help on an assisted machine (ADR 0058).
    Extra sets don't count: an easy last set isn't what they lift."""
    easiest = func.max if row.exercise.assisted else func.min
    found = await session.scalar(
        select(easiest(SetLog.weight_kg)).where(
            SetLog.session_id == session_id,
            SetLog.planned_exercise_id == row.id,
            SetLog.set_number <= row.sets,
            SetLog.weight_kg > 0,
        )
    )
    return None if found is None else float(found)


async def _trained_later(
    session: AsyncSession, workout_session: WorkoutSession, exercise_id: uuid.UUID
) -> bool:
    """A later workout (or the one in progress) already has sets of this exercise: the
    suggested weight comes from there now."""
    later = (
        select(SetLog.id)
        .join(PlannedWorkoutExercise, PlannedWorkoutExercise.id == SetLog.planned_exercise_id)
        .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
        .where(
            WorkoutSession.user_id == workout_session.user_id,
            WorkoutSession.id != workout_session.id,
            PlannedWorkoutExercise.exercise_id == exercise_id,
            or_(
                WorkoutSession.finished_at.is_(None),
                WorkoutSession.finished_at > workout_session.finished_at,
            ),
        )
    )
    return bool(await session.scalar(select(later.exists())))


async def fix_set(
    session: AsyncSession,
    user_id: uuid.UUID,
    workout_id: uuid.UUID,
    planned_exercise_id: uuid.UUID,
    set_number: int,
    values: PastSetFix,
) -> PastWorkoutDetail:
    """Put the right numbers on a set of a finished workout. When it was done stays as it
    was, or an old set would become "last time".

    The suggested weight follows when it came from this workout and the working weight
    turns out different: next time starts at what they really lifted. (It never goes up
    a step here: a typo fixed is not a set earned.) Recovery weeks and comebacks never
    moved it, so fixing them doesn't either.
    """
    workout_session = await session.scalar(
        select(WorkoutSession)
        .where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.planned_workout_id == workout_id,
            WorkoutSession.finished_at.is_not(None),
        )
        .with_for_update()
    )
    if workout_session is None:
        raise PastWorkoutNotFoundError
    log = await session.scalar(
        select(SetLog).where(
            SetLog.session_id == workout_session.id,
            SetLog.planned_exercise_id == planned_exercise_id,
            SetLog.set_number == set_number,
        )
    )
    if log is None:
        raise SetNotLoggedError
    workout = await plan_service.load_workout(session, user_id, workout_id)
    row = next(r for r in workout.exercises if r.id == planned_exercise_id)
    before = await _easiest(session, workout_session.id, row)
    await session.execute(
        update(SetLog)
        .where(SetLog.id == log.id)
        .values(**values.model_dump(), logged_at=SetLog.logged_at)
    )
    after = await _easiest(session, workout_session.id, row)
    if (
        after != before
        and plan_service.progresses(row)
        and not workout.recovery
        and workout_session.comeback_id is None
        and not await _trained_later(session, workout_session, row.exercise_id)
    ):
        await session.execute(
            update(ExerciseTarget)
            .where(
                ExerciseTarget.user_id == user_id,
                ExerciseTarget.exercise_id == row.exercise_id,
                ExerciseTarget.weight_kg.is_not(None),
            )
            .values(weight_kg=after)
        )
    await session.commit()
    return await read_one(session, user_id, workout_id)
