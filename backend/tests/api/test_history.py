"""Deeper progress through the API (ADR 0041): the free list, one lift's history and the
block trends (Pro), all agreeing with what each finish screen showed. Real library."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import PlannedWorkoutExercise
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import pro

ME = "/api/v1/me"
HISTORY = "/api/v1/me/history"
BLOCKS = "/api/v1/me/history/blocks"
SESSIONS = "/api/v1/sessions"
NEXT = "/api/v1/plans/current/next"
CURRENT = "/api/v1/plans/current"
ALL_NO = {
    "heart_condition": False,
    "chest_pain_when_active": False,
    "pregnant": False,
    "recent_surgery_or_injury": False,
}
GYM: dict[str, Any] = {
    "goal": "build_muscle",
    "level": "some_experience",
    "location": "gym",
    "days_per_week": 3,
    "minutes_per_session": 60,
}

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.fixture
async def user(client: AsyncClient) -> tuple[Headers, uuid.UUID]:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put(f"{ME}/profile", json=GYM, headers=headers)).is_success
    assert (await client.post(f"{ME}/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201
    me = await client.get(ME, headers=headers)
    return headers, uuid.UUID(me.json()["id"])


def _main(workout: Json) -> list[Json]:
    return [row for row in workout["main"] if not row["swapped_out"]]


async def _do(
    client: AsyncClient,
    db: AsyncSession,
    headers: Headers,
    sets: list[Json],
    exercise_id: str | None = None,
) -> tuple[Json, str]:
    """The next workout with `exercise_id` (or whatever comes first) as its first main
    exercise, these sets ticked on it. Returns the finish result and the exercise id."""
    workout = dict((await client.get(NEXT, headers=headers)).json())
    row = _main(workout)[0]
    if exercise_id is None:
        exercise_id = str(row["exercise"]["id"])
    else:  # the same move every time, so each workout can beat the last
        await db.execute(
            update(PlannedWorkoutExercise)
            .where(PlannedWorkoutExercise.id == row["id"])
            .values(exercise_id=exercise_id)
        )
        await db.flush()
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    assert started.status_code == 201, started.text
    session_id = started.json()["id"]
    for number, values in enumerate(sets, start=1):
        url = f"{SESSIONS}/{session_id}/sets/{row['id']}/{number}"
        assert (await client.put(url, json=values, headers=headers)).status_code == 200
    finished = await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=headers)
    assert finished.status_code == 200, finished.text
    return dict(finished.json()), exercise_id


async def _lifts(client: AsyncClient, db: AsyncSession, headers: Headers) -> tuple[str, list[Json]]:
    """Four workouts of one lift: 40×8, 40×8, 42.5×6, 45×5 (the last two new bests)."""
    results = []
    first, exercise_id = await _do(client, db, headers, [{"weight_kg": 40, "reps": 8}])
    results.append(first)
    for kg, reps in ((40, 8), (42.5, 6), (45, 5)):
        sets: list[Json] = [{"weight_kg": kg, "reps": reps}, {"weight_kg": 40, "reps": 8}]
        result, _ = await _do(client, db, headers, sets, exercise_id)
        results.append(result)
    return exercise_id, results


# --- the free list ---------------------------------------------------------------------


async def test_nothing_trained_yet_is_an_empty_list(
    client: AsyncClient, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, _ = user
    assert (await client.get(HISTORY, headers=headers)).json() == {"pro": False, "exercises": []}


async def test_the_free_list_shows_each_lifts_first_and_best(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, _ = user
    exercise_id, _ = await _lifts(client, db_session, headers)

    body = (await client.get(HISTORY, headers=headers)).json()

    assert body["pro"] is False
    [row] = [e for e in body["exercises"] if e["exercise"]["id"] == exercise_id]
    assert (row["measure"], row["first"], row["best"], row["workouts"]) == ("weight", 40, 45, 4)
    # Most recently trained first.
    times = [e["last_trained_at"] for e in body["exercises"]]
    assert times == sorted(times, reverse=True)


# --- Pro: one lift, every best ------------------------------------------------------------


async def test_free_users_get_pro_required_for_a_lift_and_the_blocks(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, _ = user
    exercise_id, _ = await _lifts(client, db_session, headers)
    for path in (f"{HISTORY}/exercises/{exercise_id}", BLOCKS):
        response = await client.get(path, headers=headers)
        assert response.status_code == 403
        assert response.json()["code"] == "pro_required"


async def test_a_lift_over_time_matches_its_finish_screens(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, user_id = user
    exercise_id, results = await _lifts(client, db_session, headers)
    await pro.grant_promo(db_session, user_id, 30)

    body = (await client.get(f"{HISTORY}/exercises/{exercise_id}", headers=headers)).json()

    assert body["exercise"]["id"] == exercise_id
    assert body["measure"] == "weight"
    assert [(p["value"], p["sets"], p["volume"]) for p in body["points"]] == [
        (40, 1, 320),
        (40, 2, 640),
        (42.5, 2, 575),
        (45, 2, 545),
    ]
    shown = [
        (b["kind"], b["value"], b["previous"])
        for r in results
        for b in r["new_bests"]
        if b["exercise"]["id"] == exercise_id
    ]
    assert [(b["kind"], b["value"], b["previous"]) for b in body["bests"]] == shown
    assert shown == [("weight", 42.5, 40), ("weight", 45, 42.5)]
    assert [b["at"] for b in body["bests"]] == [r["finished_at"] for r in results[2:]]


async def test_a_lift_never_trained_is_not_found(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, user_id = user
    await pro.grant_promo(db_session, user_id, 30)
    response = await client.get(f"{HISTORY}/exercises/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404
    assert response.json()["code"] == "exercise_not_trained"


async def test_warm_ups_and_open_workouts_dont_count(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, user_id = user
    await pro.grant_promo(db_session, user_id, 30)
    workout = dict((await client.get(NEXT, headers=headers)).json())
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    session_id = started.json()["id"]
    warm_up, row = workout["warm_up"][0], _main(workout)[0]
    for planned in (warm_up, row):
        url = f"{SESSIONS}/{session_id}/sets/{planned['id']}/1"
        values = {"seconds": 30} if planned["seconds"] else {"reps": 10}
        assert (await client.put(url, json=values, headers=headers)).status_code == 200

    assert (await client.get(HISTORY, headers=headers)).json()["exercises"] == []  # still open

    await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=headers)
    listed = (await client.get(HISTORY, headers=headers)).json()["exercises"]
    assert [e["exercise"]["id"] for e in listed] == [row["exercise"]["id"]]


# --- Pro: the blocks ----------------------------------------------------------------------


async def test_block_trends_add_up_and_agree_with_the_bests_tile(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, user_id = user
    await _lifts(client, db_session, headers)
    await pro.grant_promo(db_session, user_id, 30)

    [block] = (await client.get(BLOCKS, headers=headers)).json()["blocks"]

    plan = (await client.get(CURRENT, headers=headers)).json()
    assert block["block"] == 1 and block["current"] is True
    assert block["workouts_planned"] == len(plan["workouts"])
    assert (block["workouts"], block["sets"], block["reps"]) == (4, 7, 51)
    # 40×8 + 2×(40×8) + 42.5×6 + 40×8 + 45×5 + 40×8
    assert block["volume_kg"] == 320 + 640 + 575 + 545
    assert block["hold_seconds"] == 0
    total = (await client.get(f"{ME}/bests", headers=headers)).json()["total"]
    assert block["bests"] == total == 2


async def test_a_new_block_starts_at_zero(
    client: AsyncClient, db_session: AsyncSession, user: tuple[Headers, uuid.UUID]
) -> None:
    headers, user_id = user
    await _do(client, db_session, headers, [{"reps": 10}])
    for workout in (await client.get(CURRENT, headers=headers)).json()["workouts"]:
        if workout["status"] == "pending":
            await client.post(f"/api/v1/workouts/{workout['id']}/skip", headers=headers)
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201
    await pro.grant_promo(db_session, user_id, 30)

    blocks = (await client.get(BLOCKS, headers=headers)).json()["blocks"]

    assert [(b["block"], b["current"], b["workouts"], b["sets"]) for b in blocks] == [
        (1, False, 1, 1),
        (2, True, 0, 0),
    ]


@pytest.mark.parametrize("path", [HISTORY, BLOCKS, f"{HISTORY}/exercises/{uuid.uuid4()}"])
async def test_they_need_a_token(client: AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401
