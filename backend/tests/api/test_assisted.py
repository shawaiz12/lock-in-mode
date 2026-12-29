"""The assisted pull-up machine from the first set to the history (ADR 0058), through the
API with the real library."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Exercise, ExerciseTarget, PlannedWorkoutExercise, SetLog
from tests.api.test_comeback import _away
from tests.api.test_past_workouts import (
    GYM,
    ME,
    PAST,
    Headers,
    Json,
    _library,
    _lift,
    _lift_row,
    _next,
    _sign_up,
    _target,
)

__all__ = ["GYM", "_library"]  # the library fixture runs for this file too

TOP = [(40.0, 12), (40.0, 12), (45.0, 12)]


@pytest.fixture
async def user(client: AsyncClient) -> Headers:
    return await _sign_up(client)


@pytest.fixture
async def machine(db_session: AsyncSession) -> str:
    found = await db_session.scalar(
        select(Exercise.id).where(Exercise.slug == "assisted-pull-up-machine")
    )
    return str(found)


async def test_a_good_workout_earns_less_help(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str
) -> None:
    workout_id, _, _, result = await _lift(client, db_session, user, TOP, machine)

    [step] = [p for p in result["progress"] if p["exercise"]["id"] == machine]
    assert (step["change"], step["weight_kg"]) == ("less_help", 40)
    assert step["exercise"]["assisted"] is True
    past = (await client.get(f"{PAST}/{workout_id}", headers=user)).json()
    assert past["volume_kg"] == 0
    assert past["exercises"][0]["exercise"]["assisted"] is True


async def test_too_easy_twice_is_still_one_step(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str
) -> None:
    await _lift(client, db_session, user, [(40, 10)], machine, "too_easy")
    top = [(40.0, 12)] * 3
    *_, result = await _lift(client, db_session, user, top, machine, "too_easy")

    [step] = [p for p in result["progress"] if p["exercise"]["id"] == machine]
    assert (step["change"], step["weight_kg"]) == ("less_help", 35)
    assert await _target(db_session, machine) == 35


async def test_less_help_is_the_new_best_everywhere(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str
) -> None:
    await _lift(client, db_session, user, [(40, 10)], machine)
    *_, more = await _lift(client, db_session, user, [(45, 12)], machine)
    *_, less = await _lift(client, db_session, user, [(35, 8)], machine)

    assert more["new_bests"] == []
    [best] = less["new_bests"]
    assert (best["kind"], best["value"], best["previous"]) == ("help", 35, 40)
    assert (await client.get(f"{ME}/bests", headers=user)).json()["total"] == 1
    [row] = (await client.get(f"{ME}/history", headers=user)).json()["exercises"]
    assert (row["measure"], row["first"], row["best"]) == ("help", 40, 35)


async def test_real_weights_in_the_same_workout_still_count(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str
) -> None:
    workout_id, row_id, *_ = await _lift(client, db_session, user, [(40, 10)], machine)
    other = await db_session.scalar(select(Exercise.id).where(Exercise.slug == "goblet-squat"))
    log = await db_session.scalar(select(SetLog).where(SetLog.planned_exercise_id == row_id))
    assert log is not None
    second = await db_session.scalar(
        select(PlannedWorkoutExercise.id).where(
            PlannedWorkoutExercise.planned_workout_id == workout_id,
            PlannedWorkoutExercise.id != row_id,
        )
    )
    await db_session.execute(
        update(PlannedWorkoutExercise)
        .where(PlannedWorkoutExercise.id == second)
        .values(exercise_id=other)
    )
    db_session.add(
        SetLog(
            session_id=log.session_id,
            planned_exercise_id=second,
            set_number=1,
            reps=10,
            weight_kg=20,
        )
    )
    await db_session.flush()

    [listed] = (await client.get(PAST, headers=user)).json()["workouts"]
    assert (listed["sets"], listed["volume_kg"]) == (2, 200)


async def test_fixing_a_typo_goes_back_to_the_most_help_used(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str
) -> None:
    workout_id, row_id, *_ = await _lift(client, db_session, user, TOP, machine)
    assert await _target(db_session, machine) == 40

    url = f"{PAST}/{workout_id}/sets/{row_id}/3"
    fixed = await client.put(url, json={"weight_kg": 50, "reps": 12}, headers=user)

    assert fixed.status_code == 200, fixed.text
    assert await _target(db_session, machine) == 50


async def _back_after_a_break(
    client: AsyncClient, db: AsyncSession, headers: Headers, machine: str, *, typed: bool
) -> Json:
    await _lift(client, db, headers, [(40, 10)], machine)
    await db.execute(
        update(ExerciseTarget).where(ExerciseTarget.exercise_id == machine).values(weight_kg=40)
    )
    await _away(db, 20)
    row = await _lift_row(db, await _next(client, headers), machine)
    await db.execute(
        update(PlannedWorkoutExercise)
        .where(PlannedWorkoutExercise.id == row["id"])
        .values(typed=typed)
    )
    db.expire_all()
    return dict((await _next(client, headers))["main"][0])


@pytest.mark.parametrize("typed", [False, True])
async def test_after_a_break_there_is_more_help(
    client: AsyncClient, db_session: AsyncSession, user: Headers, machine: str, typed: bool
) -> None:
    row = await _back_after_a_break(client, db_session, user, machine, typed=typed)
    assert row["weight_kg"] == 45
