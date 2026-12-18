"""Picking a split through the API (ADR 0047): ready-made switches (free, a new block now),
their own split (Pro) with the plan check, and Pro ending."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event, Plan, PlannedWorkout, Profile
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro

SPLIT = "/api/v1/me/split"
PLANS = "/api/v1/plans"
ALL_NO = {
    "heart_condition": False,
    "chest_pain_when_active": False,
    "pregnant": False,
    "recent_surgery_or_injury": False,
}
GYM5: dict[str, Any] = {
    "goal": "build_muscle",
    "level": "some_experience",
    "location": "gym",
    "days_per_week": 5,
    "minutes_per_session": 60,
}
OWN = [["chest", "shoulders", "arms"], ["legs"], ["back", "arms"], ["legs"], []]

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=GYM5, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post(PLANS, headers=headers)).status_code == 201
    # Train nothing, but touch the plan so a change is a NEW block (not a silent rebuild).
    plan = (await client.get(f"{PLANS}/current", headers=headers)).json()
    await client.post(f"/api/v1/workouts/{plan['next_workout_id']}/skip", headers=headers)
    return headers


async def _user_id(client: AsyncClient, headers: Headers) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/v1/me", headers=headers)).json()["id"])


async def _plan(client: AsyncClient, headers: Headers) -> Json:
    body: Json = (await client.get(f"{PLANS}/current", headers=headers)).json()
    return body


async def _events(db: AsyncSession) -> list[Any]:
    rows = await db.scalars(
        select(Event.props).where(Event.name == EventName.SPLIT_CHANGED).order_by(Event.at)
    )
    return list(rows)


async def _titles(db: AsyncSession, plan_id: str) -> set[str]:
    rows = await db.scalars(
        select(PlannedWorkout.title).where(PlannedWorkout.plan_id == uuid.UUID(plan_id))
    )
    return set(rows)


async def test_the_split_screen(client: AsyncClient, guest: Headers) -> None:
    body = (await client.get(SPLIT, headers=guest)).json()
    assert body["current"] == "upper_lower_ppl"
    assert (body["split"], body["custom"], body["custom_fits"], body["pro"]) == (
        None,
        None,
        False,
        False,
    )
    assert (body["can_build"], body["days_per_week"]) == (True, 5)
    assert [o["split"] for o in body["options"]] == [
        "full_body",
        "upper_lower",
        "upper_lower_ppl",
        "bro_split",
    ]
    # The builder starts from the week they have (upper/lower + push pull legs).
    assert sorted(map(tuple, body["start_from"])) == sorted(
        [
            ("chest", "back", "shoulders", "arms"),
            ("legs",),
            ("chest", "shoulders", "arms"),
            ("back", "arms"),
            ("legs",),
        ]
    )
    upper_lower = body["options"][1]["sessions"]
    assert sorted(upper_lower) == sorted(["upper", "lower", "full_body", "upper", "lower"])


async def test_switching_to_a_ready_made_split_is_free_and_starts_a_new_block(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    before = await _plan(client, guest)
    got = await client.put(SPLIT, json={"split": "upper_lower"}, headers=guest)
    assert got.status_code == 200, got.text
    assert (got.json()["split"], got.json()["current"]) == ("upper_lower", "upper_lower")
    after = await _plan(client, guest)
    assert after["id"] != before["id"]
    assert after["block_number"] == before["block_number"] + 1
    assert await _events(db_session) == [{"split": "upper_lower", "custom": None}]

    again = await client.put(SPLIT, json={"split": "upper_lower"}, headers=guest)
    assert again.status_code == 200
    assert (await _plan(client, guest))["id"] == after["id"]  # nothing changed, no new block
    assert len(await _events(db_session)) == 1


async def test_only_splits_on_offer(client: AsyncClient, guest: Headers) -> None:
    got = await client.put(SPLIT, json={"split": "push_pull_legs"}, headers=guest)  # 6 days only
    assert (got.status_code, got.json()["code"]) == (409, "split_not_available")
    own = await client.put(SPLIT, json={"split": "custom"}, headers=guest)
    assert (own.status_code, own.json()["code"]) == (409, "split_not_available")


async def test_bro_split_and_back_to_ours(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await client.put(SPLIT, json={"split": "bro_split"}, headers=guest)
    profile = (await client.get("/api/v1/me/profile", headers=guest)).json()
    assert profile["prefers_bro_split"] is True
    assert (await _plan(client, guest))["routine_kind"] == "bro_split"

    got = await client.put(SPLIT, json={"split": None}, headers=guest)
    assert (got.json()["split"], got.json()["current"]) == (None, "upper_lower_ppl")
    profile = (await client.get("/api/v1/me/profile", headers=guest)).json()
    assert profile["prefers_bro_split"] is False


async def test_homes_bro_split_answer_replaces_a_pick(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await client.put(SPLIT, json={"split": "upper_lower"}, headers=guest)
    answers = {**GYM5, "prefers_bro_split": True}
    assert (await client.put("/api/v1/me/profile", json=answers, headers=guest)).is_success
    body = (await client.get(SPLIT, headers=guest)).json()
    assert (body["split"], body["current"]) == (None, "bro_split")


async def test_the_check_is_free_and_says_why(client: AsyncClient, guest: Headers) -> None:
    missing = [["chest"], ["back"], ["legs"], ["chest"], []]
    got = (await client.post(f"{SPLIT}/check", json={"days": missing}, headers=guest)).json()
    assert got["ok"] is False
    assert got["problems"] == [
        {
            "code": "missing_area",
            "text": "Add shoulders and arms to a day, so every muscle is trained.",
        }
    ]
    assert got["week"] == []

    fine = (await client.post(f"{SPLIT}/check", json={"days": OWN}, headers=guest)).json()
    assert (fine["ok"], fine["problems"]) == (True, [])
    assert any("once a week" in tip for tip in fine["tips"])
    assert sorted(d["title"] for d in fine["week"]) == sorted(
        ["Chest, shoulders and arms", "Legs", "Back and arms", "Legs", "Easy walk"]
    )
    weekdays = [d["weekday"] for d in fine["week"]]
    assert weekdays == sorted(weekdays) and len(set(weekdays)) == 5

    wrong = (await client.post(f"{SPLIT}/check", json={"days": OWN[:4]}, headers=guest)).json()
    assert [p["code"] for p in wrong["problems"]] == ["wrong_days"]


async def test_saving_their_own_split_needs_pro(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    got = await client.put(f"{SPLIT}/custom", json={"days": OWN}, headers=guest)
    assert (got.status_code, got.json()["code"]) == (403, "pro_required")
    assert (await client.get(SPLIT, headers=guest)).json()["custom"] is None


async def test_their_own_split_with_pro(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    got = await client.put(f"{SPLIT}/custom", json={"days": OWN}, headers=guest)
    assert got.status_code == 200, got.text
    body = got.json()
    assert (body["split"], body["current"], body["custom_fits"]) == ("custom", "custom", True)
    plan = await _plan(client, guest)
    assert plan["routine_kind"] == "custom"
    assert {"Chest, shoulders and arms", "Legs", "Back and arms", "Easy walk"} <= await _titles(
        db_session, plan["id"]
    )
    assert (await _events(db_session))[-1] == {"split": "custom", "custom": OWN}

    bad = await client.put(f"{SPLIT}/custom", json={"days": [["chest"]] * 5}, headers=guest)
    assert (bad.status_code, bad.json()["code"]) == (409, "split_check_failed")
    assert bad.json()["detail"].startswith("Add legs, back, shoulders and arms")
    assert (await _plan(client, guest))["id"] == plan["id"]  # nothing changed


async def test_when_pro_ends_the_block_keeps_their_split_and_the_next_is_ours(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _user_id(client, guest)
    await pro.grant_promo(db_session, user_id, 60)
    await client.put(f"{SPLIT}/custom", json={"days": OWN}, headers=guest)
    plan = await _plan(client, guest)
    titles = await _titles(db_session, plan["id"])
    await pro.end_promos(db_session, user_id)

    # A swap rebuilds the pending workouts: still their split, and the swap is applied.
    workout = (await client.get(f"{PLANS}/current/next", headers=guest)).json()
    row = workout["main"][0]
    url = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/swap"
    body = {"exercise_id": row["exercise"]["id"], "reason": "hurts"}
    assert (await client.post(url, json=body, headers=guest)).is_success
    assert await _titles(db_session, plan["id"]) == titles
    assert (await _plan(client, guest))["id"] == plan["id"]  # never replaced mid-block
    later = [
        (await client.get(f"/api/v1/workouts/{w['id']}", headers=guest)).json()
        for w in (await _plan(client, guest))["workouts"]
        if w["status"] == "pending" and w["id"] != workout["id"]
    ]
    assert row["exercise"]["id"] not in {r["exercise"]["id"] for w in later for r in w["main"]}

    while (current := await _plan(client, guest))["next_workout_id"] is not None:
        await client.post(f"/api/v1/workouts/{current['next_workout_id']}/skip", headers=guest)
    started = (await client.post(PLANS, headers=guest)).json()
    assert started["routine_kind"] == "upper_lower_ppl"
    body = (await client.get(SPLIT, headers=guest)).json()
    assert (body["split"], body["custom"], body["pro"]) == ("custom", OWN, False)
    assert body["start_from"] == OWN  # still theirs to start from


async def test_their_split_waits_when_their_days_change(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    await client.put(f"{SPLIT}/custom", json={"days": OWN}, headers=guest)
    four = {**GYM5, "days_per_week": 4}
    assert (await client.put("/api/v1/me/profile", json=four, headers=guest)).is_success
    body = (await client.get(SPLIT, headers=guest)).json()
    assert (body["split"], body["custom_fits"], body["current"]) == ("custom", False, "upper_lower")


async def test_plans_built_before_stay_current(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """Split keys are saved only when set: older plans still match their answers."""
    plan = await db_session.scalar(select(Plan).where(Plan.ended_at.is_(None)))
    assert plan is not None
    assert "split" not in plan.generated_from and "custom_split" not in plan.generated_from
    profile = await db_session.get(Profile, plan.user_id)
    assert profile is not None
    assert not await plan_service.is_out_of_date(db_session, profile)
