"""Focus blocks and the Pro freeze bank through the API (ADR 0046): the picker everyone can
see, saving a focus (Pro), the next block built with it, Pro ending, and the freeze cap."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Event,
    Exercise,
    Plan,
    PlannedWorkout,
    PlannedWorkoutExercise,
    ProPass,
)
from lock_in_mode_api.models.enums import EventName, MuscleGroup, ProSource, WorkoutPart
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro
from lock_in_mode_api.services.week import pro_in_week

FOCUS = "/api/v1/me/focus"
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
    "days_per_week": 4,
    "minutes_per_session": 60,
}
ARMS = (MuscleGroup.BICEPS, MuscleGroup.TRICEPS)

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=GYM, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post(PLANS, headers=headers)).status_code == 201
    return headers


async def _user_id(client: AsyncClient, headers: Headers) -> uuid.UUID:
    return uuid.UUID((await client.get("/api/v1/me", headers=headers)).json()["id"])


async def _next_block(client: AsyncClient, headers: Headers) -> Json:
    plan = (await client.get(f"{PLANS}/current", headers=headers)).json()
    while plan["next_workout_id"] is not None:
        skipped = await client.post(
            f"/api/v1/workouts/{plan['next_workout_id']}/skip", headers=headers
        )
        plan = skipped.json()
    started = await client.post(PLANS, headers=headers)
    assert started.status_code == 201, started.text
    body: Json = started.json()
    return body


async def _arm_sets(db: AsyncSession, plan_id: str) -> list[int]:
    """Sets of every main-block arm exercise in the block's build-up weeks."""
    rows = await db.scalars(
        select(PlannedWorkoutExercise.sets)
        .join(PlannedWorkout, PlannedWorkout.id == PlannedWorkoutExercise.planned_workout_id)
        .join(Exercise, Exercise.id == PlannedWorkoutExercise.exercise_id)
        .where(
            PlannedWorkout.plan_id == uuid.UUID(plan_id),
            PlannedWorkout.recovery.is_(False),
            PlannedWorkoutExercise.part == WorkoutPart.MAIN,
            Exercise.primary_muscle.in_(ARMS),
        )
    )
    return sorted(rows)  # rebuilt rows come back in any order


async def _picked(db: AsyncSession) -> list[Any]:
    rows = await db.scalars(
        select(Event.props).where(Event.name == EventName.FOCUS_PICKED).order_by(Event.at)
    )
    return list(rows)


def _choice(body: Json, focus: str) -> Json:
    found: Json = next(c for c in body["choices"] if c["focus"] == focus)
    return found


async def test_everyone_sees_the_picker_with_their_own_numbers(
    client: AsyncClient, guest: Headers
) -> None:
    body = (await client.get(FOCUS, headers=guest)).json()
    assert (body["focus"], body["current"], body["pro"]) == (None, None, False)
    assert [c["focus"] for c in body["choices"]] == [
        "arms",
        "shoulders",
        "chest",
        "back",
        "glutes",
        "legs",
    ]
    assert _choice(body, "arms") == {
        "focus": "arms",
        "muscles": ["biceps", "triceps"],
        "extra_sets": 6,
        "fits": True,
    }
    # Upper/lower already trains shoulders past this level's weekly range.
    assert _choice(body, "shoulders")["fits"] is False
    assert all(c["fits"] == (c["extra_sets"] >= 2) for c in body["choices"])


async def test_before_onboarding_there_is_no_picker(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    got = await client.get(FOCUS, headers=headers)
    assert (got.status_code, got.json()["code"]) == (404, "profile_not_found")


async def test_saving_a_focus_needs_pro(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    got = await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    assert (got.status_code, got.json()["code"]) == (403, "pro_required")
    assert (await client.get(FOCUS, headers=guest)).json()["focus"] is None
    assert await _picked(db_session) == []


async def test_a_focus_is_for_the_next_block_never_the_one_in_progress(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    before = (await client.get(f"{PLANS}/current", headers=guest)).json()
    sets_before = await _arm_sets(db_session, before["id"])
    assert sets_before and max(sets_before) == 2

    got = await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    assert got.status_code == 200, got.text
    assert (got.json()["focus"], got.json()["current"], got.json()["pro"]) == ("arms", None, True)
    assert await _arm_sets(db_session, before["id"]) == sets_before  # nothing rebuilt
    again = await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    assert again.status_code == 200
    assert await _picked(db_session) == [{"focus": "arms"}]  # once

    plan = await _next_block(client, guest)
    assert (plan["block_number"], plan["focus"]) == (2, "arms")
    assert max(await _arm_sets(db_session, plan["id"])) >= 3
    assert (await client.get(FOCUS, headers=guest)).json()["current"] == "arms"


async def test_rebuilding_the_block_keeps_its_focus(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _user_id(client, guest)
    await pro.grant_promo(db_session, user_id, 60)
    await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    plan = await _next_block(client, guest)
    sets = await _arm_sets(db_session, plan["id"])
    await pro.end_promos(db_session, user_id)  # the block keeps what it was built with
    await plan_service.rebuild_pending(db_session, user_id)
    await db_session.commit()
    assert await _arm_sets(db_session, plan["id"]) == sets


async def test_when_pro_ends_blocks_are_balanced_and_the_pick_waits(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    user_id = await _user_id(client, guest)
    await pro.grant_promo(db_session, user_id, 60)
    await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    await pro.end_promos(db_session, user_id)

    plan = await _next_block(client, guest)
    assert plan["focus"] is None
    assert max(await _arm_sets(db_session, plan["id"])) == 2
    body = (await client.get(FOCUS, headers=guest)).json()
    assert (body["focus"], body["current"], body["pro"]) == ("arms", None, False)
    export = (await client.get("/api/v1/me/export", headers=guest)).json()
    assert export["profile"]["focus"] == "arms"

    await pro.grant_promo(db_session, user_id, 60)
    assert (await _next_block(client, guest))["focus"] == "arms"


async def test_a_focus_with_no_room_is_refused(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    got = await client.put(FOCUS, json={"focus": "shoulders"}, headers=guest)
    assert (got.status_code, got.json()["code"]) == (409, "focus_doesnt_fit")
    assert (await client.get(FOCUS, headers=guest)).json()["focus"] is None


async def test_back_to_balanced(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    await client.put(FOCUS, json={"focus": "legs"}, headers=guest)
    got = await client.put(FOCUS, json={"focus": None}, headers=guest)
    assert got.json()["focus"] is None
    assert await _picked(db_session) == [{"focus": "legs"}, {"focus": None}]
    assert (await _next_block(client, guest))["focus"] is None


async def test_only_real_focuses(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    got = await client.put(FOCUS, json={"focus": "calves"}, headers=guest)
    assert got.status_code == 422


async def test_changing_the_focus_never_makes_the_plan_out_of_date(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """A focus isn't a plan answer: saving the profile again doesn't rebuild the block."""
    await pro.grant_promo(db_session, await _user_id(client, guest), 60)
    plan_id = (await client.get(f"{PLANS}/current", headers=guest)).json()["id"]
    await client.put(FOCUS, json={"focus": "arms"}, headers=guest)
    assert (await client.put("/api/v1/me/profile", json=GYM, headers=guest)).is_success
    assert (await client.get(f"{PLANS}/current", headers=guest)).json()["id"] == plan_id
    count = await db_session.scalar(select(func.count()).select_from(Plan))
    assert count == 1


# --- the freeze bank ---------------------------------------------------------------------


async def test_the_freeze_cap_is_four_with_pro(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    assert (await client.get("/api/v1/me/week", headers=guest)).json()["freeze_cap"] == 2
    await pro.grant_promo(db_session, await _user_id(client, guest), 30)
    assert (await client.get("/api/v1/me/week", headers=guest)).json()["freeze_cap"] == 4


async def test_pro_counts_at_the_end_of_each_week(
    client: AsyncClient, guest: Headers, db_session: AsyncSession
) -> None:
    """Weeks end at Sunday midnight on the user's calendar; ended passes still count for
    the weeks they covered (freezes earned then stay earned)."""
    user_id = await _user_id(client, guest)
    zone = ZoneInfo("Asia/Karachi")
    now = datetime(2026, 12, 16, 12, 0, tzinfo=zone)  # a Wednesday
    this_monday = date(2026, 12, 14)
    db_session.add(
        ProPass(
            user_id=user_id,
            source=ProSource.PROMO,
            # From Wednesday three weeks ago to last Sunday 23:00 (before its midnight).
            starts_at=datetime(2026, 11, 25, 9, 0, tzinfo=zone),
            ends_at=datetime(2026, 12, 13, 23, 0, tzinfo=zone),
        )
    )
    await db_session.flush()
    pro_at = await pro_in_week(db_session, user_id, zone, now)
    weeks = {back: pro_at(this_monday - timedelta(weeks=back)) for back in range(5)}
    assert weeks == {0: False, 1: False, 2: True, 3: True, 4: False}
