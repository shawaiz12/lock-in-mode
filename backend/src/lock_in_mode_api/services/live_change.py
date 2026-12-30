"""Changing a workout while they train (ADR 0061): pick another exercise instead of this one,
or add one, in the middle of the workout or once everything is done.

Lock In Pro, or the month's free change (services/customizing.py). The free ways out of an
exercise stay in services/swaps.py: "this hurts" and "show another".

Everything here is for today only: the plan, its later workouts and their progress stay as
they are. An added exercise is `typed` (its numbers are shown exactly as saved, and doing it
tired at the end is no step in its progress) and `added` (the workout never asked for it).
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Exercise
from lock_in_mode_api.schemas.plan import WorkoutDetail
from lock_in_mode_api.schemas.workout_edit import LiveChoices
from lock_in_mode_api.services import customizing, events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import swaps as swap_service
from lock_in_mode_api.services import workout_edit as edit_service
from lock_in_mode_api.services.workout_edit import EditNotPossibleError, NotEditableError, Opened
from lock_in_mode_api.training import customize as rules
from lock_in_mode_api.training.plan_types import is_weighted


async def _opened(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> Opened:
    now = await edit_service.open_workout(session, user_id, workout_id, live=True)
    if now.why_not() is not None:
        raise NotEditableError
    return now


async def choices(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> LiveChoices:
    now = await _opened(session, user_id, workout_id)
    return LiveChoices(
        circuit=now.circuit,
        trains=edit_service.trains(now),
        choices=edit_service.choices_of(now, await edit_service.showing_of(session, now)),
    )


def _picked(now: Opened, exercise_id: uuid.UUID) -> Exercise:
    allowed = rules.choosable(now.answers, now.library, now.picker.excluded)
    found = next((e for e in now.library if e.id == exercise_id), None)
    if found is None or found.slug not in allowed:
        raise EditNotPossibleError("You can't use that exercise right now")
    if any(r.exercise_id == exercise_id and not r.swapped_out for r in now.main):
        raise EditNotPossibleError(f"{found.name} is already in this workout")
    return found


async def replace(
    session: AsyncSession,
    user_id: uuid.UUID,
    workout_id: uuid.UUID,
    planned_exercise_id: uuid.UUID,
    exercise_id: uuid.UUID,
    pick: uuid.UUID,
) -> WorkoutDetail:
    """The sets already done stay with the old exercise; the new one gets the sets left, with
    the plan's numbers for it."""
    now = await _opened(session, user_id, workout_id)
    row = next((r for r in now.main if r.id == planned_exercise_id), None)
    if row is None:
        raise swap_service.PlannedExerciseNotFoundError
    if row.exercise_id != exercise_id or row.swapped_out:
        raise swap_service.ExerciseChangedError
    if rules.locked(plan_service.as_planned(row)):
        raise EditNotPossibleError(f"{row.exercise.name} has to stay in this workout")
    exercise = _picked(now, pick)
    done = await swap_service.sets_done(session, workout_id, row)
    shown = (await plan_service.asked_sets(session, user_id, workout_id))[row.id]
    if done >= shown:
        raise EditNotPossibleError(f"You finished {row.exercise.name}. Add an exercise instead")
    # Reading the numbers above reloaded the workout; from here it's changed.
    now = await _opened(session, user_id, workout_id)
    row = next(r for r in now.main if r.id == planned_exercise_id)
    await customizing.use(session, user_id, now.workout)
    numbers = edit_service.suggested(now, exercise)
    if done == 0:
        new = row
        if not now.circuit:
            row.sets = numbers.sets
    else:
        row.swapped_out = True
        row.sets = done
        new = await swap_service.insert_after(session, row, exercise, shown - done)
    new.exercise = exercise
    new.reps_min, new.reps_max = numbers.reps_min, numbers.reps_max
    new.seconds = numbers.seconds
    new.reps_in_reserve, new.effort = numbers.reps_in_reserve, numbers.effort
    if done > 0 or not is_weighted(exercise):
        new.practice_sets = 0  # light sets first: only before a first set with weight
    new.typed, new.own_pick = False, True
    now.workout.edited = True
    await events.workout_changed_live(session, user_id, what="replaced")
    await session.commit()
    return await plan_service.get_workout(session, user_id, workout_id)


async def add(
    session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID, pick: uuid.UUID
) -> WorkoutDetail:
    """One more exercise at the end of the main block, before a finisher they picked. In a
    circuit it joins the rounds."""
    now = await _opened(session, user_id, workout_id)
    if sum(not r.swapped_out for r in now.main) >= rules.MOST_EXERCISES:
        raise EditNotPossibleError(f"{rules.MOST_EXERCISES} exercises is the most in a workout")
    exercise = _picked(now, pick)
    showing = await edit_service.showing_of(session, now)
    planned = edit_service.suggested(now, exercise)
    shown = edit_service.seen_as(planned, exercise, now, showing)
    await customizing.use(session, user_id, now.workout)
    last = [r for r in now.main if not r.is_burnout][-1]
    new = await swap_service.insert_after(session, last, exercise, shown.sets)
    new.reps_min, new.reps_max, new.seconds = shown.reps_min, shown.reps_max, shown.seconds
    new.rest_seconds = shown.rest_seconds
    new.reps_in_reserve, new.effort = planned.reps_in_reserve, planned.effort
    new.group_number = 0 if now.circuit else max(r.group_number for r in now.main) + 1
    new.is_test = False
    new.typed, new.own_pick, new.added = True, True, True
    now.workout.edited = True
    await events.workout_changed_live(session, user_id, what="added")
    await session.commit()
    return await plan_service.get_workout(session, user_id, workout_id)
