"""The buddy on Home through the API (ADR 0038): the pick, the build stage from kept weeks,
the quiet long-break drop, the kill switch, the event and the export; and the wardrobe
(ADR 0045): the usual look, earned colours, Pro colours."""

import uuid
from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import Event, WorkoutSession
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import pro

BUDDY = "/api/v1/me/buddy"
LOOK = "/api/v1/me/buddy/look"
PROFILE = "/api/v1/me/profile"
SESSIONS = "/api/v1/sessions"
NEXT = "/api/v1/plans/current/next"
ALL_NO = {
    "heart_condition": False,
    "chest_pain_when_active": False,
    "pregnant": False,
    "recent_surgery_or_injury": False,
}
HOME: dict[str, Any] = {
    "goal": "build_muscle",
    "level": "beginner",
    "location": "home",
    "days_per_week": 3,
    "minutes_per_session": 30,
}

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


async def _guest(client: AsyncClient, **answers: Any) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put(PROFILE, json=HOME | answers, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201
    return headers


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    return await _guest(client)


async def _train(client: AsyncClient, headers: Headers) -> Json:
    workout = (await client.get(NEXT, headers=headers)).json()
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    session_id = started.json()["id"]
    row = next(r for r in workout["main"] if not r["swapped_out"])
    body = {"seconds": row["seconds"]} if row["seconds"] else {"reps": 10}
    url = f"{SESSIONS}/{session_id}/sets/{row['id']}/1"
    assert (await client.put(url, json=body, headers=headers)).status_code == 200
    finished = await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=headers)
    assert finished.status_code == 200, finished.text
    result: Json = finished.json()
    return result


async def _spread(db: AsyncSession, kept: int, weeks_back: int = 1) -> None:
    """Move the finished workouts into `kept` past calendar weeks (UTC, the guest's zone),
    two each (Tuesday and Wednesday noon), the newest week `weeks_back` weeks ago."""
    now = await db.scalar(select(func.now()))
    assert now is not None
    this_monday = (now - timedelta(days=now.weekday())).replace(
        hour=12, minute=0, second=0, microsecond=0
    )
    times = [
        this_monday - timedelta(weeks=weeks_back + w) + timedelta(days=d)
        for w in range(kept - 1, -1, -1)
        for d in (1, 2)
    ]
    ids = list(await db.scalars(select(WorkoutSession.id).order_by(WorkoutSession.finished_at)))
    assert len(ids) == len(times)
    for session_id, finished in zip(ids, times, strict=True):
        await db.execute(
            update(WorkoutSession)
            .where(WorkoutSession.id == session_id)
            .values(started_at=finished - timedelta(minutes=40), finished_at=finished)
        )
    await db.flush()


async def test_before_onboarding_there_is_no_buddy(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    got = await client.get(BUDDY, headers=headers)
    assert got.status_code == 404
    assert got.json()["code"] == "profile_not_found"
    put = await client.put(BUDDY, json={"buddy": "her"}, headers=headers)
    assert put.status_code == 404


async def test_a_new_user_has_not_picked_yet(client: AsyncClient, guest: Headers) -> None:
    body = (await client.get(BUDDY, headers=guest)).json()
    assert body.pop("wardrobe")["bands"][0] == {
        "id": "gold",
        "how": "usual",
        "earned_at": None,
        "unlocked": True,
    }
    assert body == {
        "enabled": True,
        "buddy": None,
        "stage": 1,
        "path": "lean",
        "kept_weeks": 0,
        "next_stage_at": 4,
        "win_back_left": 0,
        "look": {"band": "gold", "tee": "orange"},
    }


async def test_the_fat_loss_goal_starts_chubby(client: AsyncClient) -> None:
    headers = await _guest(client, goal="lose_fat")
    assert (await client.get(BUDDY, headers=headers)).json()["path"] == "chubby"


async def test_picking_and_switching(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    picked = await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    assert picked.status_code == 200
    assert picked.json()["buddy"] == "her"
    assert (await client.put(BUDDY, json={"buddy": "her"}, headers=guest)).json()["buddy"] == "her"
    assert (await client.put(BUDDY, json={"buddy": "him"}, headers=guest)).json()["buddy"] == "him"
    assert (await client.get(BUDDY, headers=guest)).json()["buddy"] == "him"

    events = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.BUDDY_PICKED).order_by(Event.at, Event.id)
    )
    # once per real change: picking the same one again records nothing
    assert sorted(map(str, events)) == sorted(
        map(str, [{"buddy": "her", "changed": False}, {"buddy": "him", "changed": True}])
    )


async def test_only_him_or_her(client: AsyncClient, guest: Headers) -> None:
    for body in ({"buddy": "them"}, {"buddy": None}, {}):
        assert (await client.put(BUDDY, json=body, headers=guest)).status_code == 422


async def test_changing_the_answers_keeps_the_pick(client: AsyncClient, guest: Headers) -> None:
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    assert (await client.put(PROFILE, json=HOME | {"days_per_week": 4}, headers=guest)).is_success
    assert (await client.get(BUDDY, headers=guest)).json()["buddy"] == "her"


async def test_kept_weeks_grow_the_buddy(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    for _ in range(8):
        await _train(client, guest)
    await _spread(db_session, 4)
    buddy = (await client.get(BUDDY, headers=guest)).json()
    assert (buddy["stage"], buddy["kept_weeks"], buddy["next_stage_at"]) == (2, 4, 12)


async def test_a_long_break_drops_a_stage_until_three_workouts(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    for _ in range(8):
        await _train(client, guest)
    await _spread(db_session, 4, weeks_back=6)  # the last workout 33+ days ago
    away = (await client.get(BUDDY, headers=guest)).json()
    assert (away["stage"], away["kept_weeks"], away["win_back_left"]) == (1, 4, 3)

    for left in (2, 1, 0):
        await _train(client, guest)
        back = (await client.get(BUDDY, headers=guest)).json()
        assert back["win_back_left"] == left
        assert back["stage"] == (1 if left else 2)


async def test_the_kill_switch(
    client: AsyncClient, guest: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "buddy_enabled", False)
    assert (await client.get(BUDDY, headers=guest)).json()["enabled"] is False


async def test_the_pick_is_in_the_export(client: AsyncClient, guest: Headers) -> None:
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    export = (await client.get("/api/v1/me/export", headers=guest)).json()
    assert export["profile"]["buddy"] == "her"


# --- the finish screen's moment (ADR 0039) ------------------------------------------------


def _moment(before: int, after: int, *, won_back: bool = False, comeback: bool = False) -> Json:
    return {
        "buddy": "her",
        "path": "lean",
        "stage_before": before,
        "stage_after": after,
        "won_back": won_back,
        "comeback": comeback,
    }


async def test_a_plain_finish_has_a_calm_moment(client: AsyncClient, guest: Headers) -> None:
    first = await _train(client, guest)
    assert first["buddy"] == {**_moment(1, 1), "buddy": None}  # not picked yet
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    assert (await _train(client, guest))["buddy"] == _moment(1, 1)


async def test_keeping_the_4th_week_is_the_new_stage(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    for _ in range(6):
        await _train(client, guest)
    await _spread(db_session, 3)
    assert (await _train(client, guest))["buddy"] == _moment(1, 1)
    assert (await _train(client, guest))["buddy"] == _moment(1, 2)


async def test_the_first_workout_back_is_a_comeback(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    for _ in range(2):
        await _train(client, guest)
    await _spread(db_session, 1, weeks_back=3)  # 15+ days ago, short of a long break
    assert (await _train(client, guest))["buddy"] == _moment(1, 1, comeback=True)
    assert (await _train(client, guest))["buddy"] == _moment(1, 1)


async def test_the_third_workout_back_wins_the_stage_back(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    for _ in range(8):
        await _train(client, guest)
    await _spread(db_session, 4, weeks_back=6)
    assert (await _train(client, guest))["buddy"] == _moment(1, 1, comeback=True)
    assert (await _train(client, guest))["buddy"] == _moment(1, 1)
    assert (await _train(client, guest))["buddy"] == _moment(1, 2, won_back=True)


async def test_no_moment_while_switched_off(
    client: AsyncClient, guest: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "buddy_enabled", False)
    assert (await _train(client, guest))["buddy"] is None


# --- the starting body kept when the goal changes (ADR 0043) --------------------------------


async def test_a_new_goal_keeps_the_body_they_started_with(client: AsyncClient) -> None:
    headers = await _guest(client, goal="lose_fat")
    await client.put(BUDDY, json={"buddy": "him"}, headers=headers)
    await _train(client, headers)

    assert (await client.put(PROFILE, json=HOME, headers=headers)).status_code == 200

    assert (await client.get(BUDDY, headers=headers)).json()["path"] == "chubby"
    assert (await _train(client, headers))["buddy"]["path"] == "chubby"  # the finish too
    # Back to fat loss and away again: still the body they started with.
    for goal in ("lose_fat", "stamina"):
        await client.put(PROFILE, json=HOME | {"goal": goal}, headers=headers)
        assert (await client.get(BUDDY, headers=headers)).json()["path"] == "chubby"


async def test_the_lean_start_stays_lean_on_the_fat_loss_goal(
    client: AsyncClient, guest: Headers
) -> None:
    await _train(client, guest)
    await client.put(PROFILE, json=HOME | {"goal": "lose_fat"}, headers=guest)
    assert (await client.get(BUDDY, headers=guest)).json()["path"] == "lean"


async def test_before_workout_1_the_body_follows_the_goal(client: AsyncClient) -> None:
    headers = await _guest(client, goal="lose_fat")
    await client.put(PROFILE, json=HOME, headers=headers)
    assert (await client.get(BUDDY, headers=headers)).json()["path"] == "lean"
    await client.put(PROFILE, json=HOME | {"goal": "lose_fat"}, headers=headers)
    assert (await client.get(BUDDY, headers=headers)).json()["path"] == "chubby"


async def test_the_kept_body_is_in_the_export(client: AsyncClient, guest: Headers) -> None:
    await _train(client, guest)
    await client.put(PROFILE, json=HOME | {"goal": "lose_fat"}, headers=guest)
    export = (await client.get("/api/v1/me/export", headers=guest)).json()
    assert export["profile"]["buddy_path"] == "lean"


# --- the wardrobe (ADR 0045) ------------------------------------------------------------


async def _user_id(client: AsyncClient, headers: Headers) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/v1/me", headers=headers)).json()["id"])


async def _dressed(db: AsyncSession) -> list[dict[str, Any]]:
    rows = await db.scalars(
        select(Event.props).where(Event.name == EventName.BUDDY_DRESSED).order_by(Event.at)
    )
    return list(rows)


def _unlocked(body: Json, kind: str) -> set[str]:
    return {i["id"] for i in body["wardrobe"][kind] if i["unlocked"]}


async def test_a_free_user_cant_save_a_pro_colour(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    got = await client.put(LOOK, json={"band": "sky", "tee": "orange"}, headers=guest)
    assert (got.status_code, got.json()["code"]) == (403, "pro_required")
    body = (await client.get(BUDDY, headers=guest)).json()
    assert body["look"] == {"band": "gold", "tee": "orange"}
    assert await _dressed(db_session) == []


async def test_the_usual_look_is_always_allowed_and_saved_as_nothing(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    got = await client.put(LOOK, json={"band": "gold", "tee": "orange"}, headers=guest)
    assert got.status_code == 200
    assert got.json()["look"] == {"band": "gold", "tee": "orange"}
    assert await _dressed(db_session) == []  # nothing changed
    export = (await client.get("/api/v1/me/export", headers=guest)).json()
    assert (export["profile"]["buddy_band"], export["profile"]["buddy_tee"]) == (None, None)


async def test_athletic_earns_a_free_band_colour(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    for _ in range(8):
        await _train(client, guest)
    await _spread(db_session, 4)
    body = (await client.get(BUDDY, headers=guest)).json()
    assert (_unlocked(body, "bands"), _unlocked(body, "tees")) == ({"gold", "mint"}, {"orange"})
    got = await client.put(LOOK, json={"band": "mint", "tee": "orange"}, headers=guest)
    assert got.status_code == 200
    assert got.json()["look"] == {"band": "mint", "tee": "orange"}
    again = await client.put(LOOK, json={"band": "mint", "tee": "orange"}, headers=guest)
    assert again.status_code == 200
    assert await _dressed(db_session) == [{"band": "mint", "tee": "orange"}]  # once
    refused = await client.put(LOOK, json={"band": "mint", "tee": "charcoal"}, headers=guest)
    assert refused.status_code == 403  # Buff's tee isn't earned yet
    assert (await client.get(BUDDY, headers=guest)).json()["look"]["band"] == "mint"


async def test_a_long_break_never_takes_an_earned_colour(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    for _ in range(8):
        await _train(client, guest)
    await _spread(db_session, 4)
    await client.put(LOOK, json={"band": "mint", "tee": "orange"}, headers=guest)
    await _spread(db_session, 4, weeks_back=6)  # away 33+ days: one stage down for now
    body = (await client.get(BUDDY, headers=guest)).json()
    assert body["stage"] == 1
    assert body["look"]["band"] == "mint"
    assert "mint" in _unlocked(body, "bands")


async def test_pro_wears_anything_and_the_choice_waits_for_pro_to_come_back(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _user_id(client, guest)
    await pro.grant_promo(db_session, user_id, 30)
    got = await client.put(LOOK, json={"band": "violet", "tee": "teal"}, headers=guest)
    assert got.status_code == 200
    body = got.json()
    assert body["look"] == {"band": "violet", "tee": "teal"}
    assert _unlocked(body, "bands") == {"gold", "mint", "sky", "pink", "violet", "white"}

    await pro.end_promos(db_session, user_id)
    assert (await client.get(BUDDY, headers=guest)).json()["look"] == {
        "band": "gold",
        "tee": "orange",
    }
    export = (await client.get("/api/v1/me/export", headers=guest)).json()
    assert (export["profile"]["buddy_band"], export["profile"]["buddy_tee"]) == ("violet", "teal")

    await pro.grant_promo(db_session, user_id, 30)
    back = (await client.get(BUDDY, headers=guest)).json()["look"]
    assert back == {"band": "violet", "tee": "teal"}


async def test_switching_buddy_keeps_the_look(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 30)
    await client.put(LOOK, json={"band": "pink", "tee": "navy"}, headers=guest)
    await client.put(BUDDY, json={"buddy": "her"}, headers=guest)
    assert (await client.get(BUDDY, headers=guest)).json()["look"] == {
        "band": "pink",
        "tee": "navy",
    }


async def test_only_real_colours(client: AsyncClient, guest: Headers) -> None:
    bad = await client.put(LOOK, json={"band": "black", "tee": "orange"}, headers=guest)
    assert bad.status_code == 422
    half = await client.put(LOOK, json={"band": "gold"}, headers=guest)
    assert half.status_code == 422


async def test_no_look_before_onboarding(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    got = await client.put(LOOK, json={"band": "gold", "tee": "orange"}, headers=headers)
    assert (got.status_code, got.json()["code"]) == (404, "profile_not_found")
