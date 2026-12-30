"""Changing a workout yourself (ADR 0057): one workout a month free (ADR 0061), any workout and
every week with Lock In Pro."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter

from lock_in_mode_api.api.deps import CurrentUser, DbSession
from lock_in_mode_api.api.errors import (
    EditNotPossible,
    NotFound,
    ProRequired,
    SessionInProgress,
)
from lock_in_mode_api.api.v1.live_change import used_up
from lock_in_mode_api.schemas.plan import WorkoutDetail
from lock_in_mode_api.schemas.workout_edit import (
    EditCheck,
    EditCheckRead,
    WorkoutEdit,
    WorkoutEditRead,
)
from lock_in_mode_api.services import customizing
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import workout_edit as edit_service

router = APIRouter(prefix="/workouts/{workout_id}/edit", tags=["workout edit"])


@asynccontextmanager
async def _errors() -> AsyncIterator[None]:
    try:
        yield
    except plan_service.WorkoutNotFoundError as exc:
        raise NotFound("No workout with this id in your current block") from exc
    except plan_service.SessionInProgressError as exc:
        raise SessionInProgress(
            "This workout is started: change it while you train, under More"
        ) from exc
    except edit_service.NotEditableError as exc:
        raise EditNotPossible("This workout can't be changed") from exc
    except edit_service.CantKeepError as exc:
        raise EditNotPossible("This one can only be changed for this workout") from exc
    except edit_service.EditNotPossibleError as exc:
        raise EditNotPossible(str(exc)) from exc
    except customizing.FreeChangeUsedError as exc:
        raise used_up(exc) from exc
    except edit_service.ProNeededError as exc:
        raise ProRequired("Keeping it for every week needs Lock In Pro") from exc


@router.get("")
async def read_edit(
    user: CurrentUser, workout_id: uuid.UUID, session: DbSession
) -> WorkoutEditRead:
    """The edit screen: can it be changed, can it be kept, and every exercise they can put in
    with the numbers the plan would give it. Free. 409 `session_in_progress` once started."""
    async with _errors():
        return await edit_service.read(session, user.id, workout_id)


@router.post("/check")
async def check_edit(
    user: CurrentUser, workout_id: uuid.UUID, body: EditCheck, session: DbSession
) -> EditCheckRead:
    """How long it takes this way, and friendly notes. Saves nothing. Free."""
    async with _errors():
        return await edit_service.check(session, user.id, workout_id, body.exercises)


@router.put("")
async def save_edit(
    user: CurrentUser, workout_id: uuid.UUID, body: WorkoutEdit, session: DbSession
) -> WorkoutDetail:
    """Change the main block of a workout still to do. A free account changes one workout a
    month (409 `free_change_used`); with `every_week` it's kept for this day in every week and
    block (403 `pro_required` when free). Warm-up, cool-down and minutes follow. 409
    `edit_not_possible` says what doesn't work."""
    async with _errors():
        return await edit_service.save(
            session, user.id, workout_id, body.exercises, every_week=body.every_week
        )


@router.delete("")
async def undo_edit(user: CurrentUser, workout_id: uuid.UUID, session: DbSession) -> WorkoutDetail:
    """One step back: this workout's own change if it has one (`edited`), else the way this
    day is `kept` every week. Neither: nothing changes. Free."""
    async with _errors():
        return await edit_service.undo(session, user.id, workout_id)
