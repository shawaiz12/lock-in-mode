""" "This week is different" through the API (ADR 0055): one week changed, the block goes on."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event, Plan, PlannedWorkout, WorkoutSession
from lock_in_mode_api.models.enums import EventName, WorkoutStatus
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import this_week as service
from lock_in_mode_api.services import week as week_service
from lock_in_mode_api.training.week import monday

THIS_WEEK = "/api/v1/me/this-week"
WEEK = "/api/v1/me/week"
PLAN = "/api/v1/plans/current"
SESSIONS = "/api/v1/sessions"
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
NORMAL = ["Upper body A", "Lower body A", "Push", "Pull", "Legs"]

type Headers = dict[str, str]
type Json = dict[str, Any]
type SetDay = Callable[[int], None]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.fixture
def on(monkeypatch: pytest.MonkeyPatch) -> SetDay:
    """`on(3)`: it's Thursday (noon) of the real week, so these tests pass on any day."""

    def set_day(weekday: int) -> None:
        async def clock(_session: AsyncSession, _user: uuid.UUID) -> tuple[datetime, ZoneInfo]:
            start = monday(datetime.now(UTC).date())
            day = start + timedelta(days=weekday)
            return datetime.combine(day, time(12), tzinfo=UTC), ZoneInfo("UTC")

        monkeypatch.setattr(service, "_clock", clock)

    set_day(0)
    return set_day


@pytest.fixture
async def guest(client: AsyncClient, on: SetDay) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=GYM5, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201
    return headers


async def _plan(client: AsyncClient, headers: Headers) -> Json:
    return dict((await client.get(PLAN, headers=headers)).json())


async def _change(client: AsyncClient, headers: Headers, workouts: int, split: Any = None) -> Json:
    body = {"workouts": workouts, "split": split}
    response = await client.put(THIS_WEEK, json=body, headers=headers)
    assert response.status_code == 200, response.text
    return dict(response.json())


async def _start(client: AsyncClient, headers: Headers) -> tuple[Json, str]:
    workout = dict((await client.get(f"{PLAN}/next", headers=headers)).json())
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    assert started.status_code == 201, started.text
    return workout, str(started.json()["id"])


async def _train(client: AsyncClient, headers: Headers, feedback: str | None = None) -> Json:
    workout, session_id = await _start(client, headers)
    row = workout["main"][0]
    url = f"{SESSIONS}/{session_id}/sets/{row['id']}/1"
    body = {"seconds": 60} if row["seconds"] else {"reps": 10, "weight_kg": 20}
    assert (await client.put(url, json=body, headers=headers)).is_success
    done = await client.post(
        f"{SESSIONS}/{session_id}/finish", json={"feedback": feedback}, headers=headers
    )
    assert done.status_code == 200, done.text
    return dict(done.json())


def _titles(plan: Json, week: int) -> list[str]:
    return [w["title"] for w in plan["workouts"] if w["week"] == week]


def _in_order(plan: Json) -> None:
    """Numbered 1, 2, 3, ... with no gap, weeks never going back."""
    assert [w["position"] for w in plan["workouts"]] == list(range(1, len(plan["workouts"]) + 1))
    weeks = [w["week"] for w in plan["workouts"]]
    assert weeks == sorted(weeks)


async def _moves(client: AsyncClient, headers: Headers, workout_id: str) -> list[tuple[Any, ...]]:
    body = (await client.get(f"/api/v1/workouts/{workout_id}", headers=headers)).json()
    return [
        (r["exercise"]["slug"], r["sets"], r["reps_min"], r["is_test"])
        for r in (*body["warm_up"], *body["main"], *body["cool_down"])
    ]


# --- the picker ---------------------------------------------------------------------------


async def test_a_fresh_week(client: AsyncClient, guest: Headers) -> None:
    body = (await client.get(THIS_WEEK, headers=guest)).json()
    assert (body["done"], body["planned"], body["usual"]) == (0, 5, 5)
    assert (body["split"], body["can_undo"], body["next_week"]) == (None, False, False)
    assert [c["workouts"] for c in body["choices"]] == [1, 2, 3, 4, 5, 6]
    three = body["choices"][2]["options"]
    assert [o["split"] for o in three] == ["push_pull_legs", "full_body"]
    assert [s["title"] for s in three[0]["sessions"]] == ["Push", "Pull", "Legs"]
    assert all(20 <= s["minutes"] <= 75 for o in three for s in o["sessions"])


async def test_late_in_the_week_only_the_days_left(
    client: AsyncClient, guest: Headers, on: SetDay
) -> None:
    on(5)  # Saturday
    body = (await client.get(THIS_WEEK, headers=guest)).json()
    assert [c["workouts"] for c in body["choices"]] == [1, 2]


# --- changing it ----------------------------------------------------------------------------


async def test_three_workouts_then_the_normal_plan_is_back(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    before = await _plan(client, guest)
    assert _titles(before, 1) == NORMAL
    plan = await _change(client, guest, 3)

    assert _titles(plan, 1) == ["Push", "Pull", "Legs"]
    assert plan["fitted_week"] == {"week": 1, "workouts": 3, "split": "push_pull_legs"}
    assert plan["next_workout_id"] == plan["workouts"][0]["id"]
    _in_order(plan)
    # Same block, same answers, and every later week exactly as it was.
    assert (plan["id"], plan["block_number"]) == (before["id"], 1)
    later = [w["id"] for w in before["workouts"] if w["week"] > 1]
    assert [w["id"] for w in plan["workouts"] if w["week"] > 1] == later
    assert (await client.get("/api/v1/me/profile", headers=guest)).json()["days_per_week"] == 5

    # The ring asks for 3 this week.
    assert (await client.get(WEEK, headers=guest)).json()["planned"] == 3
    for _ in range(3):
        result = await _train(client, guest)
    assert (result["week"]["done"], result["week"]["planned"]) == (3, 3)
    after = await _plan(client, guest)
    assert after["fitted_week"] is None
    upcoming = next(w for w in after["workouts"] if w["id"] == after["next_workout_id"])
    assert (upcoming["week"], upcoming["title"]) == (2, "Upper body B")

    event = await db_session.scalar(select(Event.props).where(Event.name == EventName.WEEK_FITTED))
    assert event == {"workouts": 3, "split": "push_pull_legs", "done": 0}


async def test_their_choice_of_split_and_more_workouts(client: AsyncClient, guest: Headers) -> None:
    plan = await _change(client, guest, 3, "full_body")
    assert _titles(plan, 1) == ["Full body A", "Full body B", "Full body C"]
    plan = await _change(client, guest, 6)  # changed again: from the normal week, not on top
    assert _titles(plan, 1) == ["Push", "Pull", "Legs", "Push", "Pull", "Legs"]
    _in_order(plan)
    assert len(plan["workouts"]) == 26
    assert (await client.get(WEEK, headers=guest)).json()["planned"] == 6


async def test_whats_left_after_a_push_day(client: AsyncClient, guest: Headers, on: SetDay) -> None:
    await _change(client, guest, 3)
    await _train(client, guest)  # push
    on(3)  # Thursday: the trip starts, one workout left to give
    body = (await client.get(THIS_WEEK, headers=guest)).json()
    assert (body["done"], body["planned"], body["split"]) == (1, 3, "push_pull_legs")
    one = body["choices"][0]["options"][0]
    assert one["split"] == "whats_left"
    assert [s["title"] for s in one["sessions"]] == ["Legs, back and biceps"]

    plan = await _change(client, guest, 1)
    assert _titles(plan, 1) == ["Push", "Legs, back and biceps"]
    _in_order(plan)
    assert (await client.get(WEEK, headers=guest)).json()["planned"] == 2
    # That day is one of their own areas: the next look still knows what it trained.
    await _train(client, guest)
    on(4)
    body = (await client.get(THIS_WEEK, headers=guest)).json()
    assert body["done"] == 2
    assert all(o["split"] != "whats_left" for c in body["choices"] for o in c["options"])


async def test_trained_on_sunday_is_about_next_week(
    client: AsyncClient, guest: Headers, on: SetDay, db_session: AsyncSession
) -> None:
    await _train(client, guest)
    sunday = monday(datetime.now(UTC).date()) + timedelta(days=6)
    noon = datetime.combine(sunday, time(10), tzinfo=UTC)
    await db_session.execute(update(WorkoutSession).values(finished_at=noon))
    on(6)
    body = (await client.get(THIS_WEEK, headers=guest)).json()
    assert (body["next_week"], body["done"], len(body["choices"])) == (True, 0, 6)
    assert body["week_start"] == (sunday + timedelta(days=1)).isoformat()
    await _change(client, guest, 2)
    user_id = uuid.UUID((await client.get("/api/v1/me", headers=guest)).json()["id"])
    this_monday = sunday - timedelta(days=6)
    assert await week_service.planned_in(db_session, user_id, this_monday) == 5
    assert await week_service.planned_in(db_session, user_id, sunday + timedelta(days=1)) == 2


async def test_the_strength_test_moves_into_the_changed_week(
    client: AsyncClient, guest: Headers
) -> None:
    before = await _plan(client, guest)
    assert any(m[3] for m in await _moves(client, guest, before["workouts"][0]["id"]))
    plan = await _change(client, guest, 2)
    tests = [any(m[3] for m in await _moves(client, guest, w["id"])) for w in plan["workouts"][:4]]
    assert tests == [True, False, False, False]


async def test_a_swap_and_a_new_rung_rebuild_the_right_workouts(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """After a shorter week every later workout sits 2 places earlier: rebuilding must use
    where each was BUILT, or week 2 would get week 1's workouts."""
    before = await _plan(client, guest)
    ids = [w["id"] for w in before["workouts"] if w["week"] > 1]
    was = {i: await _moves(client, guest, i) for i in ids}
    plan = await _change(client, guest, 3)
    changed = {w["id"]: await _moves(client, guest, w["id"]) for w in plan["workouts"][:3]}
    user_id = uuid.UUID((await client.get("/api/v1/me", headers=guest)).json()["id"])
    await plan_service.rebuild_pending(db_session, user_id)
    await db_session.flush()
    assert {i: await _moves(client, guest, i) for i in ids} == was
    after = {i: await _moves(client, guest, i) for i in changed}
    # The changed week too (the test stays where it is).
    assert after == changed

    # "This hurts" on day 1: gone from day 1 and from every workout still to come.
    workout = (await client.get(f"{PLAN}/next", headers=guest)).json()
    row = workout["main"][0]
    slug = row["exercise"]["slug"]
    url = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/swap"
    body = {"exercise_id": row["exercise"]["id"], "reason": "hurts"}
    assert (await client.post(url, json=body, headers=guest)).status_code == 200
    plan = await _plan(client, guest)
    for w in plan["workouts"]:
        assert slug not in {m[0] for m in await _moves(client, guest, w["id"])}


async def test_the_recovery_week_stays_light(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    now = datetime.now(UTC)
    await db_session.execute(
        update(PlannedWorkout)
        .where(PlannedWorkout.week < 5)
        .values(status=WorkoutStatus.DONE, status_changed_at=now)
    )
    plan = await _change(client, guest, 2)
    week = [w for w in plan["workouts"] if w["week"] == 5]
    assert len(week) == 2
    assert all(w["recovery"] for w in week)
    body = (await client.get(f"/api/v1/workouts/{week[0]['id']}", headers=guest)).json()
    assert all(r["reps_in_reserve"] == 4 for r in body["main"])
    _in_order(plan)


async def test_two_short_weeks_in_one_block(client: AsyncClient, guest: Headers) -> None:
    first = await _plan(client, guest)
    await _change(client, guest, 1)
    await _train(client, guest)
    plan = await _change(client, guest, 3, "full_body")
    assert [len(_titles(plan, n)) for n in range(1, 6)] == [1, 3, 5, 5, 5]
    _in_order(plan)
    back = (await client.delete(THIS_WEEK, headers=guest)).json()
    assert [len(_titles(back, n)) for n in range(1, 6)] == [1, 5, 5, 5, 5]
    assert _titles(back, 2) == _titles(first, 2)
    _in_order(back)


# --- going back -----------------------------------------------------------------------------


async def test_undo_brings_the_same_workouts_back(client: AsyncClient, guest: Headers) -> None:
    before = await _plan(client, guest)
    first = await _moves(client, guest, before["workouts"][0]["id"])
    await _change(client, guest, 2)
    assert (await client.get(THIS_WEEK, headers=guest)).json()["can_undo"] is True
    await _change(client, guest, 4)

    back = await client.delete(THIS_WEEK, headers=guest)
    assert back.status_code == 200, back.text
    assert back.json() == before
    assert await _moves(client, guest, before["workouts"][0]["id"]) == first
    assert (await client.get(WEEK, headers=guest)).json()["planned"] == 5
    # Nothing to undo any more: nothing happens.
    assert (await client.delete(THIS_WEEK, headers=guest)).json() == before


async def test_no_way_back_once_started_but_it_can_change_again(
    client: AsyncClient, guest: Headers, on: SetDay
) -> None:
    await _change(client, guest, 3)
    _, session_id = await _start(client, guest)
    for response in (
        await client.put(THIS_WEEK, json={"workouts": 1}, headers=guest),
        await client.delete(THIS_WEEK, headers=guest),
    ):
        assert response.status_code == 409
    assert (await client.delete(THIS_WEEK, headers=guest)).json()["code"] == "week_started"
    busy = await client.put(THIS_WEEK, json={"workouts": 1}, headers=guest)
    assert busy.json()["code"] == "session_in_progress"
    done = await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=guest)
    assert done.status_code == 200
    assert (await client.get(THIS_WEEK, headers=guest)).json()["can_undo"] is False
    assert (await client.delete(THIS_WEEK, headers=guest)).json()["code"] == "week_started"
    assert len(_titles(await _change(client, guest, 1), 1)) == 2


# --- refusals ----------------------------------------------------------------------------------


async def test_what_doesnt_fit_changes_nothing(
    client: AsyncClient, guest: Headers, on: SetDay
) -> None:
    before = await _plan(client, guest)
    on(5)  # Saturday: 2 at most
    for body in ({"workouts": 3}, {"workouts": 2, "split": "bro_split"}):
        response = await client.put(THIS_WEEK, json=body, headers=guest)
        assert (response.status_code, response.json()["code"]) == (409, "week_doesnt_fit")
    for body in ({"workouts": 0}, {"workouts": 7}, {}):
        assert (await client.put(THIS_WEEK, json=body, headers=guest)).status_code == 422
    assert await _plan(client, guest) == before


async def test_between_blocks_and_before_a_plan(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await db_session.execute(update(PlannedWorkout).values(status=WorkoutStatus.SKIPPED))
    calls = (
        client.get(THIS_WEEK, headers=guest),
        client.put(THIS_WEEK, json={"workouts": 2}, headers=guest),
        client.delete(THIS_WEEK, headers=guest),
    )
    for call in calls:
        response = await call
        assert (response.status_code, response.json()["code"]) == (404, "block_complete")
    new = (await client.post("/api/v1/auth/guest")).json()["access_token"]
    other = {"Authorization": f"Bearer {new}"}
    assert (await client.get(THIS_WEEK, headers=other)).json()["code"] == "plan_not_found"
    assert (await client.get(THIS_WEEK)).status_code == 401


# --- the rest of the app still adds up -------------------------------------------------------


async def test_new_answers_after_a_changed_week_rebuild_block_one(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """Nothing trained yet: still an untouched plan (ADR 0017), whatever the week looks like."""
    await _change(client, guest, 3)
    saved = await client.put(
        "/api/v1/me/profile", json={**GYM5, "shoulder_day": "legs"}, headers=guest
    )
    assert saved.is_success
    plan = await _plan(client, guest)
    assert (plan["block_number"], plan["fitted_week"], len(plan["workouts"])) == (1, None, 25)
    assert await db_session.scalar(select(func.count()).select_from(Plan)) == 1


async def test_more_workouts_earn_xp_for_all_of_them(client: AsyncClient, guest: Headers) -> None:
    """The safety cap (days + 1) follows a week changed to more. 2 days: 3 would be the cap."""
    two = {**GYM5, "days_per_week": 2}
    assert (await client.put("/api/v1/me/profile", json=two, headers=guest)).is_success
    await _change(client, guest, 5)
    capped = [(await _train(client, guest))["xp"]["capped"] for _ in range(5)]
    assert capped == [False] * 5


async def test_too_hard_counts_against_the_changed_week(
    client: AsyncClient, guest: Headers
) -> None:
    """ "Too hard" on more than half of the week earns recovery (ADR 0019): 2 of 3 is, 2 of
    3 + the 5 set aside would not be."""
    await _change(client, guest, 3)
    first = await _train(client, guest, "too_hard")
    second = await _train(client, guest, "too_hard")
    assert (first["recovery_earned"], second["recovery_earned"]) == (False, True)


async def test_block_numbers_count_what_was_really_planned(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    from lock_in_mode_api.services import history

    await _change(client, guest, 3)
    user_id = uuid.UUID((await client.get("/api/v1/me", headers=guest)).json()["id"])
    blocks = await history.read_blocks(db_session, user_id)
    assert blocks.blocks[0].workouts_planned == 23
