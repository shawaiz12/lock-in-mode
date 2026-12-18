"""Build-your-own finishers through the API (ADR 0050): free to look at, Pro to save; the
workouts still to do get them; never progressed; none on a low-intensity plan."""

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event, PlannedWorkoutExercise
from lock_in_mode_api.models.enums import EventName, WorkoutPart
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro
from lock_in_mode_api.services import progress as progress_service
from tests.api.test_account_deletion import _train
from tests.api.test_tracks import ALL_NO, PLANS, _make_pro, _user_id

FINISHERS = "/api/v1/me/finishers"
GYM4: dict[str, Any] = {
    "goal": "build_muscle",
    "level": "some_experience",
    "location": "gym",
    "days_per_week": 4,
    "minutes_per_session": 60,
}

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


async def _guest(client: AsyncClient, safety: Json = ALL_NO) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=GYM4, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=safety, headers=headers)).is_success
    assert (await client.post(PLANS, headers=headers)).status_code == 201
    return headers


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    return await _guest(client)


async def _burnouts(client: AsyncClient, headers: Headers) -> list[Json]:
    """Finisher rows of the pending workouts, with their workout's title."""
    plan = (await client.get(f"{PLANS}/current", headers=headers)).json()
    found = []
    for w in plan["workouts"]:
        if w["status"] != "pending":
            continue
        detail = (await client.get(f"/api/v1/workouts/{w['id']}", headers=headers)).json()
        found += [r | {"title": w["title"]} for r in detail["main"] if r["is_burnout"]]
    return found


async def test_the_finishers_screen_is_free_to_look_at(client: AsyncClient, guest: Headers) -> None:
    body = (await client.get(FINISHERS, headers=guest)).json()
    assert (body["available"], body["why_not"], body["pro"]) == (True, None, False)
    assert (body["sets"], body["minutes"]) == (2, 4)
    days = {d["key"]: d for d in body["days"]}
    assert set(days) == {"upper", "lower"}  # each day of the week once
    upper = days["upper"]
    assert upper["title"].startswith("Upper") and len(upper["weekdays"]) == 2  # noqa: PLR2004
    assert upper["move"] is None and upper["app_pick"] == "push-up"
    slugs = [c["slug"] for c in upper["choices"]]
    assert "push-up" in slugs and "pull-up" in slugs and "pike-push-up" in slugs
    hang = next(c for c in upper["choices"] if c["slug"] == "dead-hang")
    assert hang["hold"] is True
    saved = await client.put(FINISHERS, json={"days": {"upper": "push-up"}}, headers=guest)
    assert (saved.status_code, saved.json()["code"]) == (403, "pro_required")


async def test_saving_puts_them_in_the_workouts_still_to_do(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    got = await client.put(FINISHERS, json={"days": {"upper": "pull-up"}}, headers=guest)
    assert got.status_code == 200, got.text
    assert {d["key"]: d["move"] for d in got.json()["days"]} == {"upper": "pull-up", "lower": None}
    rows = await _burnouts(client, guest)
    assert rows and {r["exercise"]["slug"] for r in rows} == {"pull-up"}
    # The strength test (block 1's first workout) stays the test: no finisher in it.
    plan = (await client.get(f"{PLANS}/current", headers=guest)).json()
    for w in plan["workouts"]:
        main = (await client.get(f"/api/v1/workouts/{w['id']}", headers=guest)).json()["main"]
        if any(r["is_test"] for r in main):
            assert not any(r["is_burnout"] for r in main)
    assert all(r["title"].startswith("Upper") for r in rows)
    assert all(r["reps_min"] is None and r["sets"] == 2 for r in rows)  # noqa: PLR2004
    events = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.FINISHERS_SET)
    )
    assert list(events) == [{"days": {"upper": "pull-up"}}]

    # None at all: they leave again.
    cleared = await client.put(FINISHERS, json={"days": {}}, headers=guest)
    assert all(d["move"] is None for d in cleared.json()["days"])
    assert await _burnouts(client, guest) == []


async def test_only_their_days_and_moves(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    for days in ({"push": "push-up"}, {"upper": "barbell-bench-press"}, {"lower": "push-up"}):
        got = await client.put(FINISHERS, json={"days": days}, headers=guest)
        assert (got.status_code, got.json()["code"]) == (409, "finisher_not_available"), days
    assert all(
        d["move"] is None for d in (await client.get(FINISHERS, headers=guest)).json()["days"]
    )


async def test_a_finisher_is_never_progressed(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """Trained three times: still as many as they can, same sets."""
    await _make_pro(client, db_session, guest)
    await client.put(
        FINISHERS, json={"days": {"upper": "push-up", "lower": "walking-lunge"}}, headers=guest
    )
    for _ in range(3):
        await _train(client, guest)
    rows = await _burnouts(client, guest)
    assert rows and all(r["reps_min"] is None and r["sets"] == 2 for r in rows)  # noqa: PLR2004
    stored = await db_session.scalars(
        select(PlannedWorkoutExercise).where(PlannedWorkoutExercise.is_burnout)
    )
    assert all(not plan_service.progresses(row) for row in stored)
    assert all(row.part == WorkoutPart.MAIN for row in stored)
    # A pair of taps steps the rest of the plan (ADR 0019): never the finishers.
    plan = await plan_service.current_plan(db_session, await _user_id(client, guest))
    assert plan is not None
    rest = await progress_service._rest_of_plan(db_session, plan.id)  # noqa: SLF001
    assert rest and not any(row.is_burnout for row, _ in rest)


async def test_when_pro_ends_the_next_rebuild_leaves_them_out(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _make_pro(client, db_session, guest)
    await client.put(FINISHERS, json={"days": {"upper": "push-up"}}, headers=guest)
    await pro.end_promos(db_session, user_id)
    await plan_service.rebuild_pending(db_session, user_id)
    assert await _burnouts(client, guest) == []
    body = (await client.get(FINISHERS, headers=guest)).json()
    assert {d["key"]: d["move"] for d in body["days"]}["upper"] == "push-up"  # kept for later
    assert body["pro"] is False


async def test_none_on_a_low_intensity_plan(client: AsyncClient, db_session: AsyncSession) -> None:
    headers = await _guest(client, ALL_NO | {"heart_condition": True})
    await pro.grant_promo(db_session, await _user_id(client, headers), 60)
    body = (await client.get(FINISHERS, headers=headers)).json()
    assert (body["available"], body["days"]) == (False, [])
    assert body["why_not"].startswith("From your safety check")
    got = await client.put(FINISHERS, json={"days": {"full_body": "push-up"}}, headers=headers)
    assert got.status_code == 409  # noqa: PLR2004
