"""Deeper progress (ADR 0041). Reads only.

The list of trained exercises (first top set → best so far) is free; one lift's history
and the block trends are Pro (the routes check, through `ProUser`). The rules are pure
(training/history.py, training/bests.py); this module feeds them every ticked set of the
main part and finishers of finished workouts, like the finish screen's new bests.
"""

import uuid
from collections import defaultdict
from datetime import datetime
from itertools import groupby
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Exercise,
    Plan,
    PlannedWorkout,
    PlannedWorkoutExercise,
    SetLog,
    WorkoutSession,
)
from lock_in_mode_api.models.enums import WorkoutStatus
from lock_in_mode_api.schemas.exercise import ExerciseRef
from lock_in_mode_api.schemas.history import (
    BestRead,
    BlocksRead,
    BlockTrend,
    ExerciseHistory,
    ExerciseProgress,
    HistoryPoint,
    HistoryRead,
)
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.services.bests import COUNTED_PARTS
from lock_in_mode_api.training import bests as best_rules
from lock_in_mode_api.training import history as rules


class ExerciseNotTrainedError(Exception):
    """This user never logged a set of this exercise (or it doesn't exist)."""


async def _sets(session: AsyncSession, user_id: uuid.UUID, *where: Any) -> list[Any]:
    """Every counted set of the user's finished workouts, in the order they were done."""
    rows = await session.execute(
        select(
            PlannedWorkoutExercise.exercise_id,
            Exercise.slug,
            SetLog.session_id,
            WorkoutSession.finished_at,
            Plan.block_number,
            SetLog.weight_kg,
            SetLog.reps,
            SetLog.seconds,
        )
        .join(PlannedWorkoutExercise, PlannedWorkoutExercise.id == SetLog.planned_exercise_id)
        .join(Exercise, Exercise.id == PlannedWorkoutExercise.exercise_id)
        .join(WorkoutSession, WorkoutSession.id == SetLog.session_id)
        .join(PlannedWorkout, PlannedWorkout.id == WorkoutSession.planned_workout_id)
        .join(Plan, Plan.id == PlannedWorkout.plan_id)
        .where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.finished_at.is_not(None),
            PlannedWorkoutExercise.part.in_(COUNTED_PARTS),
            *where,
        )
        .order_by(
            WorkoutSession.finished_at, SetLog.session_id, SetLog.logged_at, SetLog.set_number
        )
    )
    return list(rows)


def _values(row: Any) -> best_rules.SetValues:
    return best_rules.logged(row.slug, row.weight_kg, row.reps, row.seconds)


def _workouts_by_exercise(rows: list[Any]) -> dict[uuid.UUID, list[rules.WorkoutSets]]:
    """{exercise: [its sets in each workout]}, workouts in the order they were finished."""
    found: dict[uuid.UUID, dict[uuid.UUID, tuple[datetime, list[best_rules.SetValues]]]] = (
        defaultdict(dict)
    )
    for row in rows:
        workout = found[row.exercise_id].setdefault(row.session_id, (row.finished_at, []))
        workout[1].append(_values(row))
    return {
        exercise_id: [rules.WorkoutSets(at, sets) for at, sets in workouts.values()]
        for exercise_id, workouts in found.items()
    }


async def _refs(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, ExerciseRef]:
    return {
        e.id: ExerciseRef.model_validate(e)
        for e in await session.scalars(select(Exercise).where(Exercise.id.in_(ids)))
    }


async def read_history(session: AsyncSession, user_id: uuid.UUID) -> HistoryRead:
    by_exercise = _workouts_by_exercise(await _sets(session, user_id))
    refs = await _refs(session, list(by_exercise))
    exercises = []
    for exercise_id, workouts in by_exercise.items():
        measure = rules.measure_of(workouts)
        if measure is None:
            continue
        drawn = rules.points(workouts, measure)
        best = rules.value_of(best_rules.best_of(s for w in workouts for s in w.sets), measure)
        if not drawn or best is None:
            continue
        exercises.append(
            ExerciseProgress(
                exercise=refs[exercise_id],
                measure=measure,
                first=drawn[0].value,
                best=best,
                workouts=len(drawn),
                last_trained_at=drawn[-1].finished_at,
            )
        )
    exercises.sort(key=lambda e: (e.last_trained_at, e.exercise.name), reverse=True)
    return HistoryRead(pro=await pro_service.is_pro(session, user_id), exercises=exercises)


async def read_exercise(
    session: AsyncSession, user_id: uuid.UUID, exercise_id: uuid.UUID
) -> ExerciseHistory:
    """Raises ExerciseNotTrainedError when nothing was ever logged for it."""
    rows = await _sets(session, user_id, PlannedWorkoutExercise.exercise_id == exercise_id)
    workouts = _workouts_by_exercise(rows).get(exercise_id, [])
    measure = rules.measure_of(workouts)
    if measure is None:
        raise ExerciseNotTrainedError
    refs = await _refs(session, [exercise_id])
    return ExerciseHistory(
        exercise=refs[exercise_id],
        measure=measure,
        points=[
            HistoryPoint(finished_at=p.finished_at, value=p.value, sets=p.sets, volume=p.volume)
            for p in rules.points(workouts, measure)
        ],
        bests=[
            BestRead(at=b.at, kind=b.kind, value=b.value, previous=b.previous)
            for b in rules.best_steps(workouts)
        ],
    )


async def read_blocks(session: AsyncSession, user_id: uuid.UUID) -> BlocksRead:
    rows = await _sets(session, user_id)
    # New bests per workout, counted exactly like the "new bests" tile on Home.
    batches: list[list[tuple[uuid.UUID, dict[str, list[best_rules.SetValues]]]]] = []
    for _, same_moment in groupby(rows, key=lambda r: r.finished_at):
        workouts: dict[uuid.UUID, dict[str, list[best_rules.SetValues]]] = defaultdict(dict)
        for row in same_moment:
            workouts[row.session_id].setdefault(str(row.exercise_id), []).append(_values(row))
        batches.append(list(workouts.items()))
    counts = best_rules.new_best_counts([[sets for _, sets in batch] for batch in batches])
    bests_by_workout = {
        str(session_id): count
        for batch, batch_counts in zip(batches, counts, strict=True)
        for (session_id, _), count in zip(batch, batch_counts, strict=True)
    }
    totals = {
        t.block: t
        for t in rules.block_totals(
            ((row.block_number, str(row.session_id), _values(row)) for row in rows),
            bests_by_workout,
        )
    }
    plans = await session.execute(
        select(
            Plan.block_number,
            Plan.created_at,
            Plan.ended_at,
            select(func.count())
            .where(
                PlannedWorkout.plan_id == Plan.id,
                PlannedWorkout.status != WorkoutStatus.REPLACED_BY_FIT,  # ADR 0055
            )
            .correlate(Plan)
            .scalar_subquery(),
        )
        .where(Plan.user_id == user_id)
        .order_by(Plan.block_number)
    )
    blocks = []
    for block, started_at, ended_at, planned in plans:
        t = totals.get(block)
        blocks.append(
            BlockTrend(
                block=block,
                started_at=started_at,
                current=ended_at is None,
                workouts_planned=planned,
                workouts=0 if t is None else t.workouts,
                sets=0 if t is None else t.sets,
                reps=0 if t is None else t.reps,
                volume_kg=0 if t is None else t.volume_kg,
                hold_seconds=0 if t is None else t.hold_seconds,
                bests=0 if t is None else t.bests,
            )
        )
    return BlocksRead(blocks=blocks)
