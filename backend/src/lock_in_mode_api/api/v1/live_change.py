"""Changing a workout while they train (ADR 0061): Lock In Pro, or the month's free change."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, status

from lock_in_mode_api.api.deps import CurrentUser, DbSession
from lock_in_mode_api.api.errors import (
    EditNotPossible,
    ExerciseChanged,
    FreeChangeUsed,
    NotFound,
    NotNextWorkout,
    NoVideoLeft,
)
from lock_in_mode_api.schemas.plan import WorkoutDetail
from lock_in_mode_api.schemas.workout_edit import (
    CustomizingRead,
    LiveAdd,
    LiveChoices,
    LivePick,
)
from lock_in_mode_api.services import customizing, live_change
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import swaps as swap_service
from lock_in_mode_api.services import workout_edit as edit_service

router = APIRouter(tags=["workout edit"])


def used_up(exc: customizing.FreeChangeUsedError) -> FreeChangeUsed:
    day = exc.next_on
    return FreeChangeUsed(
        f"You changed a workout this month. The next free change is on {day.day} {day:%B}."
    )


def _shown(found: customizing.Customizing) -> CustomizingRead:
    return CustomizingRead(
        pro=found.pro,
        workout_ids=found.workout_ids,
        free_used=found.free_used,
        videos_left=found.videos_left,
        next_on=found.next_on,
    )


@asynccontextmanager
async def _errors() -> AsyncIterator[None]:
    try:
        yield
    except plan_service.WorkoutNotFoundError as exc:
        raise NotFound("No workout with this id in your current block") from exc
    except plan_service.NotNextWorkoutError as exc:
        raise NotNextWorkout("Only the workout you're doing can change now") from exc
    except swap_service.PlannedExerciseNotFoundError as exc:
        raise NotFound("That exercise isn't in this workout") from exc
    except swap_service.ExerciseChangedError as exc:
        raise ExerciseChanged("That exercise was already changed") from exc
    except edit_service.NotEditableError as exc:
        raise EditNotPossible("This workout can't be changed") from exc
    except edit_service.EditNotPossibleError as exc:
        raise EditNotPossible(str(exc)) from exc
    except customizing.FreeChangeUsedError as exc:
        raise used_up(exc) from exc


@router.get("/me/customizing")
async def read_customizing(user: CurrentUser, session: DbSession) -> CustomizingRead:
    """May they change a workout now? Pro always; free: one workout a month, and anything in
    that one. The app keeps it on the phone, for the gym without signal."""
    found = await customizing.read(session, user.id)
    return _shown(found)


@router.post("/workouts/{workout_id}/watched-video")
async def open_by_video(
    user: CurrentUser, workout_id: uuid.UUID, session: DbSession
) -> CustomizingRead:
    """They watched a video, by choice, to change this workout too (ADR 0062). Safe to send
    again. 409 `no_video_left` when this month's are used."""
    async with _errors():
        workout = await plan_service.load_workout(session, user.id, workout_id)
        try:
            return _shown(await customizing.open_by_video(session, user.id, workout))
        except customizing.NoVideoLeftError as exc:
            raise NoVideoLeft("You can open more workouts with a video next month") from exc


@router.get("/workouts/{workout_id}/choices")
async def read_choices(user: CurrentUser, workout_id: uuid.UUID, session: DbSession) -> LiveChoices:
    """Every exercise they can pick or add in the workout they're doing, with the numbers the
    plan would give it. Free to look at."""
    async with _errors():
        return await live_change.choices(session, user.id, workout_id)


@router.post("/workouts/{workout_id}/exercises/{planned_exercise_id}/pick")
async def pick_exercise(
    user: CurrentUser,
    workout_id: uuid.UUID,
    planned_exercise_id: uuid.UUID,
    body: LivePick,
    session: DbSession,
) -> WorkoutDetail:
    """Another exercise in this place, today only. Sets already done stay with the old one;
    the new one gets the sets left. 409 `free_change_used` for a free account that changed
    another workout this month ("this hurts" and "show another" stay free: `/swap`)."""
    async with _errors():
        return await live_change.replace(
            session, user.id, workout_id, planned_exercise_id, body.exercise_id, body.pick
        )


@router.post("/workouts/{workout_id}/exercises", status_code=status.HTTP_201_CREATED)
async def add_exercise(
    user: CurrentUser, workout_id: uuid.UUID, body: LiveAdd, session: DbSession
) -> WorkoutDetail:
    """One more exercise at the end of the main block, today only. It goes in their history
    and bests; it pays no XP, and leaving it undone costs none. 409 `free_change_used`."""
    async with _errors():
        return await live_change.add(session, user.id, workout_id, body.pick)
