"""Skill tracks through the API (ADR 0048): looking (free), starting (Pro), the practice sets
in the workouts still to do, earning steps, finishing, stopping (free) and Pro ending."""

import uuid
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro
from tests.api.test_account_deletion import _train, _values

TRACKS = "/api/v1/me/tracks"
SESSIONS = "/api/v1/sessions"
PLANS = "/api/v1/plans"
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
    "minutes_per_session": 45,
}

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


async def _guest(client: AsyncClient, answers: Json = GYM) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=answers, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post(PLANS, headers=headers)).status_code == 201
    return headers


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    return await _guest(client)


async def _user_id(client: AsyncClient, headers: Headers) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/v1/me", headers=headers)).json()["id"])


async def _make_pro(client: AsyncClient, db: AsyncSession, headers: Headers) -> uuid.UUID:
    user_id = await _user_id(client, headers)
    await pro.grant_promo(db, user_id, 60)
    return user_id


async def _pending_track_rows(client: AsyncClient, headers: Headers) -> list[Json]:
    plan = (await client.get(f"{PLANS}/current", headers=headers)).json()
    rows = []
    for w in plan["workouts"]:
        if w["status"] != "pending":
            continue
        workout = (await client.get(f"/api/v1/workouts/{w['id']}", headers=headers)).json()
        rows += [r for r in workout["main"] if r["skill_track"] is not None]
    return rows


def _track(body: Json, track: str) -> Json:
    found: Json = next(t for t in body["tracks"] if t["track"] == track)
    return found


async def test_everyone_sees_the_tracks(client: AsyncClient, guest: Headers) -> None:
    body = (await client.get(TRACKS, headers=guest)).json()
    assert (body["pro"], body["max_active"]) == (False, 2)
    assert [t["track"] for t in body["tracks"]] == ["pull_up", "push_up", "handstand_push_up"]
    push = _track(body, "push_up")
    assert [s["slug"] for s in push["steps"]] == [
        "wall-push-up",
        "incline-push-up",
        "knee-push-up",
        "push-up",
    ]
    assert push["steps"][0] == {
        "slug": "wall-push-up",
        "name": "Wall push-up",
        "reps": 15,
        "seconds": None,
        "sets": 2,
    }
    assert (push["why_not"], push["active"], push["step"], push["hits"]) == (None, False, None, 0)


async def test_starting_needs_pro_stopping_doesnt(client: AsyncClient, guest: Headers) -> None:
    got = await client.put(f"{TRACKS}/push_up", json={}, headers=guest)
    assert (got.status_code, got.json()["code"]) == (403, "pro_required")
    assert (await client.delete(f"{TRACKS}/push_up", headers=guest)).status_code == 200


async def test_starting_a_track_puts_its_sets_in_the_workouts_to_do(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    got = await client.put(f"{TRACKS}/push_up", json={}, headers=guest)
    assert got.status_code == 200, got.text
    push = _track(got.json(), "push_up")
    assert (push["active"], push["step"], push["step_number"]) == (True, "wall-push-up", 1)
    rows = await _pending_track_rows(client, guest)
    # 2 sets; 1 in the recovery week.
    assert rows and {(r["exercise"]["slug"], r["sets"], r["reps_max"]) for r in rows} == {
        ("wall-push-up", 2, 15),
        ("wall-push-up", 1, 15),
    }
    # The strength test (the next workout) stays the test.
    upcoming = (await client.get(f"{PLANS}/current/next", headers=guest)).json()
    assert all(r["skill_track"] is None for r in upcoming["main"])
    started = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.TRACK_STARTED)
    )
    assert list(started) == [{"track": "push_up", "step": "wall-push-up"}]


async def test_two_at_most(client: AsyncClient, guest: Headers, db_session: AsyncSession) -> None:
    await _make_pro(client, db_session, guest)
    assert (await client.put(f"{TRACKS}/push_up", json={}, headers=guest)).status_code == 200
    assert (await client.put(f"{TRACKS}/pull_up", json={}, headers=guest)).status_code == 200
    third = await client.put(f"{TRACKS}/handstand_push_up", json={}, headers=guest)
    assert (third.status_code, third.json()["code"]) == (409, "too_many_tracks")
    again = await client.put(f"{TRACKS}/push_up", json={}, headers=guest)  # already running
    assert again.status_code == 200


async def test_only_tracks_and_steps_open_to_them(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    beginner = await _guest(client, {**GYM, "level": "beginner"})
    await _make_pro(client, db_session, beginner)
    body = (await client.get(TRACKS, headers=beginner)).json()
    assert _track(body, "handstand_push_up")["why_not"] == "Opens up once you move past beginner."
    got = await client.put(f"{TRACKS}/handstand_push_up", json={}, headers=beginner)
    assert (got.status_code, got.json()["code"]) == (409, "track_not_available")
    wrong = await client.put(f"{TRACKS}/push_up", json={"step": "pull-up"}, headers=beginner)
    assert (wrong.status_code, wrong.json()["code"]) == (409, "track_not_available")
    picked = await client.put(f"{TRACKS}/push_up", json={"step": "knee-push-up"}, headers=beginner)
    assert _track(picked.json(), "push_up")["step"] == "knee-push-up"


async def _train_until(client: AsyncClient, headers: Headers, done: Any) -> Json:
    """Train workout after workout (every set at the top) until `done(push_up_track)`."""
    for _ in range(10):
        await _train(client, headers)
        track = _track((await client.get(TRACKS, headers=headers)).json(), "push_up")
        if done(track):
            return track
    raise AssertionError("never got there")


async def test_earning_the_next_step_and_finishing_the_track(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/push_up", json={"step": "knee-push-up"}, headers=guest)
    track = await _train_until(client, guest, lambda t: t["hits"] == 1)
    assert track["step"] == "knee-push-up"  # one workout at the target: not yet
    track = await _train_until(client, guest, lambda t: t["step"] == "push-up")
    assert (track["step_number"], track["hits"]) == (4, 0)  # counting again for this step
    rows = await _pending_track_rows(client, guest)
    assert rows and {r["exercise"]["slug"] for r in rows} == {"push-up"}

    track = await _train_until(client, guest, lambda t: t["done_at"] is not None)
    assert (track["active"], track["step"]) == (False, "push-up")
    assert await _pending_track_rows(client, guest) == []
    stepped = list(
        await db_session.scalars(
            select(Event.props).where(Event.name == EventName.TRACK_STEPPED).order_by(Event.at)
        )
    )
    assert stepped == [
        {"track": "push_up", "step": "push-up", "done": False},
        {"track": "push_up", "step": "push-up", "done": True},
    ]


async def test_falling_short_earns_nothing(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/push_up", json={"step": "push-up"}, headers=guest)
    for _ in range(6):
        workout = (await client.get(f"{PLANS}/current/next", headers=guest)).json()
        started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=guest)
        session_id = started.json()["id"]
        for row in workout["main"]:
            for n in range(1, row["sets"] + 1):
                values = _values(row)
                if row["skill_track"]:
                    values = {"reps": row["reps_max"] - 1}  # one short of the target
                url = f"{SESSIONS}/{session_id}/sets/{row['id']}/{n}"
                assert (await client.put(url, json=values, headers=guest)).status_code == 200
        finished = await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=guest)
        assert finished.json()["tracks"] == []
    assert _track((await client.get(TRACKS, headers=guest)).json(), "push_up")["hits"] == 0


async def test_the_finish_screen_hears_about_the_step(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/push_up", json={"step": "knee-push-up"}, headers=guest)
    for _ in range(10):
        workout = (await client.get(f"{PLANS}/current/next", headers=guest)).json()
        started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=guest)
        session_id = started.json()["id"]
        for row in workout["main"]:
            for n in range(1, row["sets"] + 1):
                url = f"{SESSIONS}/{session_id}/sets/{row['id']}/{n}"
                await client.put(url, json=_values(row), headers=guest)
        result = (
            await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=guest)
        ).json()
        if result["tracks"]:
            break
    moment = result["tracks"][0]
    assert (moment["track"], moment["done"], moment["step_number"], moment["steps"]) == (
        "push_up",
        False,
        4,
        4,
    )
    assert (moment["step_from"]["slug"], moment["step_to"]["slug"]) == ("knee-push-up", "push-up")


async def test_stopping_keeps_the_step(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/pull_up", json={"step": "chin-up"}, headers=guest)
    assert await _pending_track_rows(client, guest)
    stopped = (await client.delete(f"{TRACKS}/pull_up", headers=guest)).json()
    assert (_track(stopped, "pull_up")["active"], _track(stopped, "pull_up")["step"]) == (
        False,
        "chin-up",
    )
    assert await _pending_track_rows(client, guest) == []
    back = (await client.put(f"{TRACKS}/pull_up", json={}, headers=guest)).json()
    assert _track(back, "pull_up")["step"] == "chin-up"


async def test_when_pro_ends_the_sets_go_and_the_step_waits(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/push_up", json={"step": "incline-push-up"}, headers=guest)
    await pro.end_promos(db_session, user_id)
    await plan_service.rebuild_pending(db_session, user_id)
    await db_session.commit()
    assert await _pending_track_rows(client, guest) == []
    body = (await client.get(TRACKS, headers=guest)).json()
    push = _track(body, "push_up")
    assert (body["pro"], push["active"], push["step"]) == (False, True, "incline-push-up")


async def test_a_moved_strength_test_never_takes_a_track_set(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """Skipping the test moves it to the next strength workout (ADR 0017); the pull-up
    track's sets there stay practice, and the plan's own pull is tested."""
    await _make_pro(client, db_session, guest)
    await client.put(f"{TRACKS}/pull_up", json={"step": "chin-up"}, headers=guest)
    test_day = (await client.get(f"{PLANS}/current/next", headers=guest)).json()
    await client.post(f"/api/v1/workouts/{test_day['id']}/skip", headers=guest)
    plan = (await client.get(f"{PLANS}/current", headers=guest)).json()
    workouts = [
        (await client.get(f"/api/v1/workouts/{w['id']}", headers=guest)).json()
        for w in plan["workouts"]
        if w["status"] == "pending"
    ]
    moved = next(w for w in workouts if any(r["is_test"] for r in w["main"]))
    tracked = [r for r in moved["main"] if r["skill_track"]]
    assert tracked and not any(r["is_test"] for r in tracked)
    assert any(r["is_test"] and r["exercise"]["slug"] != "chin-up" for r in moved["main"])
