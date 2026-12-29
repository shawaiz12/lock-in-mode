"""Every past workout set by set, fixing a wrong number, and extra sets (ADR 0056),
through the API with the real library."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Comeback,
    ExerciseTarget,
    PlannedWorkout,
    PlannedWorkoutExercise,
    SetLog,
    WorkoutSession,
)
from lock_in_mode_api.models.enums import WorkoutPart
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services.past_workouts import minutes_between

ME = "/api/v1/me"
PAST = f"{ME}/workouts"
SESSIONS = "/api/v1/sessions"
NEXT = "/api/v1/plans/current/next"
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


async def _sign_up(client: AsyncClient) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put(f"{ME}/profile", json=GYM, headers=headers)).is_success
    assert (await client.post(f"{ME}/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201
    return headers


@pytest.fixture
async def user(client: AsyncClient) -> Headers:
    return await _sign_up(client)


async def _next(client: AsyncClient, headers: Headers) -> Json:
    return dict((await client.get(NEXT, headers=headers)).json())


async def _open(client: AsyncClient, headers: Headers, workout: Json) -> str:
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    assert started.status_code == 201, started.text
    return str(started.json()["id"])


async def _tick(
    client: AsyncClient, headers: Headers, session_id: str, row_id: str, number: int, values: Json
) -> None:
    url = f"{SESSIONS}/{session_id}/sets/{row_id}/{number}"
    assert (await client.put(url, json=values, headers=headers)).status_code == 200


async def _finish(
    client: AsyncClient, headers: Headers, session_id: str, feedback: str | None = None
) -> Json:
    body = {} if feedback is None else {"feedback": feedback}
    done = await client.post(f"{SESSIONS}/{session_id}/finish", json=body, headers=headers)
    assert done.status_code == 200, done.text
    return dict(done.json())


async def _lift_row(db: AsyncSession, workout: Json, exercise_id: str | None) -> Json:
    """The first main exercise, made the same strength lift every time: 3 sets of 8-12."""
    row = dict(workout["main"][0])
    values: Json = {"sets": 3, "reps_min": 8, "reps_max": 12, "reps_in_reserve": 2}
    values |= {"seconds": None, "is_test": False, "skill_track": None}
    if exercise_id is not None:
        values["exercise_id"] = exercise_id
    await db.execute(
        update(PlannedWorkoutExercise)
        .where(PlannedWorkoutExercise.id == row["id"])
        .values(**values)
    )
    await db.flush()
    return row


async def _lift(
    client: AsyncClient,
    db: AsyncSession,
    headers: Headers,
    sets: Sequence[tuple[float | None, int]],
    exercise_id: str | None = None,
    feedback: str | None = None,
) -> tuple[str, str, str, Json]:
    """The next workout with these (kg, reps) sets on its first lift.
    Returns (workout id, planned exercise id, exercise id, the finish result)."""
    workout = await _next(client, headers)
    row = await _lift_row(db, workout, exercise_id)
    session_id = await _open(client, headers, workout)
    for number, (kg, reps) in enumerate(sets, start=1):
        await _tick(client, headers, session_id, row["id"], number, {"weight_kg": kg, "reps": reps})
    result = await _finish(client, headers, session_id, feedback)
    return workout["id"], row["id"], exercise_id or str(row["exercise"]["id"]), result


async def _target(db: AsyncSession, exercise_id: str) -> float | None:
    db.expire_all()
    found = await db.scalar(
        select(ExerciseTarget.weight_kg).where(ExerciseTarget.exercise_id == uuid.UUID(exercise_id))
    )
    return None if found is None else float(found)


TOP = [(40.0, 12), (40.0, 12), (40.0, 12)]


# --- the list ----------------------------------------------------------------------------


async def test_nothing_trained_yet_is_an_empty_list(client: AsyncClient, user: Headers) -> None:
    assert (await client.get(PAST, headers=user)).json() == {"workouts": [], "next": None}


async def test_a_row_says_what_was_done(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    title = (await _next(client, user))["title"]
    workout_id, *_ = await _lift(client, db_session, user, [(40, 10), (42.5, 8)])

    (row,) = (await client.get(PAST, headers=user)).json()["workouts"]

    assert row["workout_id"] == workout_id
    assert (row["title"], row["block"], row["week"]) == (title, 1, 1)
    assert (row["sets"], row["volume_kg"]) == (2, 40 * 10 + 42.5 * 8)
    assert row["minutes"] == 1


async def test_newest_first_a_page_at_a_time(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    done = [(await _lift(client, db_session, user, [(40, 10)]))[0] for _ in range(5)]
    # Two finished in the same instant: neither may be skipped between two pages.
    same = datetime.now(UTC)
    await db_session.execute(
        update(WorkoutSession)
        .where(WorkoutSession.planned_workout_id.in_([uuid.UUID(done[2]), uuid.UUID(done[3])]))
        .values(started_at=same - timedelta(days=2), finished_at=same - timedelta(days=1))
    )
    for days, workout_id in ((2, done[1]), (3, done[0])):
        await db_session.execute(
            update(WorkoutSession)
            .where(WorkoutSession.planned_workout_id == uuid.UUID(workout_id))
            .values(
                started_at=same - timedelta(days=days + 1), finished_at=same - timedelta(days=days)
            )
        )
    await db_session.commit()

    seen: list[str] = []
    before: str | None = None
    for _ in range(3):
        params = {"limit": 2} | ({"before": before} if before else {})
        page = (await client.get(PAST, params=params, headers=user)).json()
        seen += [w["workout_id"] for w in page["workouts"]]
        before = page["next"]
        if before is None:
            break

    assert before is None
    assert len(seen) == 5
    assert set(seen) == set(done)
    assert seen[0] == done[4]
    assert set(seen[1:3]) == {done[2], done[3]}  # one on each page
    assert seen[3:] == [done[1], done[0]]


async def test_a_full_last_page_has_no_next(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    for _ in range(2):
        await _lift(client, db_session, user, [(40, 10)])
    page = (await client.get(PAST, params={"limit": 2}, headers=user)).json()
    assert len(page["workouts"]) == 2
    assert page["next"] is None


async def test_open_and_unticked_workouts_are_not_in_it(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    empty, *_ = await _lift(client, db_session, user, [])  # finished, nothing ticked
    workout = await _next(client, user)
    row = await _lift_row(db_session, workout, None)
    session_id = await _open(client, user, workout)
    await _tick(client, user, session_id, row["id"], 1, {"weight_kg": 40, "reps": 10})

    assert (await client.get(PAST, headers=user)).json()["workouts"] == []
    for workout_id in (empty, workout["id"]):
        answer = await client.get(f"{PAST}/{workout_id}", headers=user)
        assert (answer.status_code, answer.json()["code"]) == (404, "past_workout_not_found")
    fix = await client.put(
        f"{PAST}/{workout['id']}/sets/{row['id']}/1", json={"reps": 9}, headers=user
    )
    assert fix.status_code == 404


def test_minutes() -> None:
    start = datetime(2026, 12, 1, 18, tzinfo=UTC)
    assert minutes_between(start, start + timedelta(seconds=10)) == 1
    assert minutes_between(start, start + timedelta(minutes=48, seconds=20)) == 48
    assert minutes_between(start, start + timedelta(hours=4)) == 240
    # Left open and finished the next day: a 23-hour workout is nonsense, so no number.
    assert minutes_between(start, start + timedelta(hours=4, seconds=1)) is None


# --- one workout -------------------------------------------------------------------------


async def test_every_set_in_the_order_of_the_workout(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    workout = await _next(client, user)
    row = await _lift_row(db_session, workout, None)
    warm_up, cool_down = workout["warm_up"][0], workout["cool_down"][0]
    session_id = await _open(client, user, workout)
    # Ticked in a strange order: shown in the workout's.
    await _tick(client, user, session_id, cool_down["id"], 1, {"seconds": 30})
    await _tick(client, user, session_id, row["id"], 2, {"weight_kg": 40, "reps": 9})
    await _tick(client, user, session_id, row["id"], 1, {"weight_kg": 40, "reps": 10})
    await _tick(client, user, session_id, warm_up["id"], 1, {"seconds": 30})
    done = await client.post(
        f"{SESSIONS}/{session_id}/finish", json={"feedback": "just_right"}, headers=user
    )
    assert done.is_success

    one = (await client.get(f"{PAST}/{workout['id']}", headers=user)).json()

    assert [e["part"] for e in one["exercises"]] == ["warm_up", "main", "cool_down"]
    assert [e["planned_exercise_id"] for e in one["exercises"]] == [
        warm_up["id"],
        row["id"],
        cool_down["id"],
    ]
    main = one["exercises"][1]
    assert main["exercise"]["id"] == row["exercise"]["id"]
    assert main["weighted"] is True
    assert main["weight_step"] > 0
    assert main["sets"] == [
        {"set_number": 1, "reps": 10, "weight_kg": 40, "seconds": None},
        {"set_number": 2, "reps": 9, "weight_kg": 40, "seconds": None},
    ]
    assert one["exercises"][0]["weighted"] is False
    assert (one["feedback"], one["sets"]) == ("just_right", 4)


async def test_somebody_elses_workout_is_not_found(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    workout_id, row_id, *_ = await _lift(client, db_session, user, [(40, 10)])
    other = await _sign_up(client)
    assert (await client.get(f"{PAST}/{workout_id}", headers=other)).status_code == 404
    url = f"{PAST}/{workout_id}/sets/{row_id}/1"
    assert (await client.put(url, json={"reps": 1}, headers=other)).status_code == 404
    page = await client.get(PAST, params={"before": workout_id}, headers=other)
    assert page.status_code == 404
    assert (await client.get(PAST, headers=other)).json()["workouts"] == []


async def test_they_need_a_token(client: AsyncClient) -> None:
    assert (await client.get(PAST)).status_code == 401
    assert (await client.get(f"{PAST}/{uuid.uuid4()}")).status_code == 401


# --- fixing a number ---------------------------------------------------------------------


async def test_a_fixed_number_is_right_everywhere(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    _, _, exercise_id, _ = await _lift(client, db_session, user, [(40, 8)])
    workout_id, row_id, _, result = await _lift(
        client, db_session, user, [(400, 8), (40, 8)], exercise_id
    )
    assert result["new_bests"][0]["value"] == 400
    before = (await client.get(f"{ME}/xp", headers=user)).json()

    fixed = await client.put(
        f"{PAST}/{workout_id}/sets/{row_id}/1", json={"weight_kg": 42.5, "reps": 7}, headers=user
    )

    assert fixed.status_code == 200, fixed.text
    one = fixed.json()
    assert one["exercises"][0]["sets"][0] == {
        "set_number": 1,
        "reps": 7,
        "weight_kg": 42.5,
        "seconds": None,
    }
    assert one["exercises"][0]["sets"][1]["weight_kg"] == 40  # the other set is untouched
    assert [b["value"] for b in one["new_bests"]] == [42.5]
    assert one["volume_kg"] == 42.5 * 7 + 40 * 8
    history = (await client.get(f"{ME}/history", headers=user)).json()["exercises"]
    assert next(e for e in history if e["exercise"]["id"] == exercise_id)["best"] == 42.5
    # Earned is earned: the XP stays.
    assert (await client.get(f"{ME}/xp", headers=user)).json() == before


async def test_a_fix_keeps_when_it_was_done(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    """Or an old set would become "last time" and be offered in the next workout."""
    first, first_row, exercise_id, _ = await _lift(client, db_session, user, [(40, 8)])
    await _lift(client, db_session, user, [(50, 8)], exercise_id)
    long_ago = datetime(2026, 1, 5, 12, tzinfo=UTC)
    logs = update(SetLog).where(SetLog.planned_exercise_id == uuid.UUID(first_row))
    await db_session.execute(logs.values(logged_at=long_ago))
    await db_session.commit()

    fixed = await client.put(
        f"{PAST}/{first}/sets/{first_row}/1", json={"weight_kg": 30, "reps": 8}, headers=user
    )

    assert fixed.is_success
    kept = await db_session.scalar(
        select(SetLog.logged_at).where(SetLog.planned_exercise_id == uuid.UUID(first_row))
    )
    assert kept == long_ago
    workout = await _next(client, user)
    await _lift_row(db_session, workout, exercise_id)
    again = await _next(client, user)
    assert again["main"][0]["last"]["weight_kg"] == 50


async def test_the_next_weight_follows_a_fixed_typo(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    typo = [(100, 12), (100, 12), (100, 12)]
    workout_id, row_id, exercise_id, _ = await _lift(client, db_session, user, typo)
    raised = await _target(db_session, exercise_id)
    assert raised is not None
    assert raised > 100
    for number in (1, 2, 3):
        url = f"{PAST}/{workout_id}/sets/{row_id}/{number}"
        body = {"weight_kg": 10, "reps": 12}
        assert (await client.put(url, json=body, headers=user)).is_success
    assert await _target(db_session, exercise_id) == 10

    # The weight taken off altogether: nothing to suggest.
    for number in (1, 2, 3):
        url = f"{PAST}/{workout_id}/sets/{row_id}/{number}"
        assert (await client.put(url, json={"reps": 12}, headers=user)).is_success
    assert await _target(db_session, exercise_id) is None


async def test_a_fix_never_starts_suggesting_a_weight(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    """No suggestion yet: "last time" already shows the fixed number."""
    workout_id, row_id, exercise_id, _ = await _lift(client, db_session, user, TOP)
    await db_session.execute(update(ExerciseTarget).values(weight_kg=None))
    await db_session.commit()
    body = {"weight_kg": 30, "reps": 12}
    fix = await client.put(f"{PAST}/{workout_id}/sets/{row_id}/1", json=body, headers=user)
    assert fix.is_success
    assert await _target(db_session, exercise_id) is None


async def test_fixing_reps_leaves_the_next_weight(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    workout_id, row_id, exercise_id, _ = await _lift(client, db_session, user, TOP)
    raised = await _target(db_session, exercise_id)
    url = f"{PAST}/{workout_id}/sets/{row_id}/2"
    body = {"weight_kg": 40, "reps": 11}
    assert (await client.put(url, json=body, headers=user)).is_success
    assert raised is not None
    assert raised > 40
    assert await _target(db_session, exercise_id) == raised


async def test_an_older_workout_never_moves_the_next_weight(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    first, first_row, exercise_id, _ = await _lift(client, db_session, user, TOP)
    second, second_row, _, _ = await _lift(client, db_session, user, TOP, exercise_id)
    raised = await _target(db_session, exercise_id)
    body = {"weight_kg": 20, "reps": 12}
    fix = await client.put(f"{PAST}/{first}/sets/{first_row}/1", json=body, headers=user)
    assert fix.is_success
    assert await _target(db_session, exercise_id) == raised

    # And while a new workout with sets of it is in progress, that one leads.
    workout = await _next(client, user)
    row = await _lift_row(db_session, workout, exercise_id)
    session_id = await _open(client, user, workout)
    await _tick(client, user, session_id, row["id"], 1, {"weight_kg": 42.5, "reps": 8})
    fix = await client.put(f"{PAST}/{second}/sets/{second_row}/1", json=body, headers=user)
    assert fix.is_success
    assert await _target(db_session, exercise_id) == raised


@pytest.mark.parametrize("why", ["recovery", "comeback", "warm_up"])
async def test_what_never_moved_the_weight_doesnt_when_fixed(
    client: AsyncClient, db_session: AsyncSession, user: Headers, why: str
) -> None:
    workout_id, row_id, exercise_id, _ = await _lift(client, db_session, user, TOP)
    raised = await _target(db_session, exercise_id)
    planned = uuid.UUID(workout_id)
    if why == "recovery":
        await db_session.execute(
            update(PlannedWorkout).where(PlannedWorkout.id == planned).values(recovery=True)
        )
    elif why == "comeback":
        user_id = await db_session.scalar(
            select(WorkoutSession.user_id).where(WorkoutSession.planned_workout_id == planned)
        )
        assert user_id is not None
        now = datetime.now(UTC)
        comeback = Comeback(
            user_id=user_id,
            trained_until=now - timedelta(days=20),
            away_days=20,
            weeks=1,
            workouts_per_week=3,
        )
        db_session.add(comeback)
        await db_session.flush()
        await db_session.execute(
            update(WorkoutSession)
            .where(WorkoutSession.planned_workout_id == planned)
            .values(comeback_id=comeback.id, comeback_week=1)
        )
    else:
        await db_session.execute(
            update(PlannedWorkoutExercise)
            .where(PlannedWorkoutExercise.id == uuid.UUID(row_id))
            .values(part=WorkoutPart.WARM_UP, position=99)
        )
    await db_session.commit()
    url = f"{PAST}/{workout_id}/sets/{row_id}/1"
    body = {"weight_kg": 20, "reps": 12}
    assert (await client.put(url, json=body, headers=user)).is_success
    assert await _target(db_session, exercise_id) == raised


async def test_a_fix_never_adds_a_set_and_needs_numbers(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    workout_id, row_id, *_ = await _lift(client, db_session, user, [(40, 8)])
    url = f"{PAST}/{workout_id}/sets/{row_id}"
    missing = await client.put(f"{url}/2", json={"reps": 8}, headers=user)
    assert (missing.status_code, missing.json()["code"]) == (404, "past_workout_not_found")
    for body in ({}, {"weight_kg": 40}, {"reps": -1}, {"reps": 8, "logged_at": "2026-12-01"}):
        assert (await client.put(f"{url}/1", json=body, headers=user)).status_code == 422
    one = (await client.get(f"{PAST}/{workout_id}", headers=user)).json()
    assert [s["reps"] for s in one["exercises"][0]["sets"]] == [8]


# --- extra sets --------------------------------------------------------------------------


async def test_a_light_extra_set_never_pulls_the_next_weight_down(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    drop = [*TOP, (20.0, 15)]
    workout_id, row_id, exercise_id, result = await _lift(client, db_session, user, drop)
    assert result["progress"][0]["change"] == "heavier"
    raised = await _target(db_session, exercise_id)
    assert raised is not None
    assert raised > 40

    # It's real work, so it shows in the history and counts in the totals.
    one = (await client.get(f"{PAST}/{workout_id}", headers=user)).json()
    assert [s["weight_kg"] for s in one["exercises"][0]["sets"]] == [40, 40, 40, 20]
    assert one["volume_kg"] == 3 * 40 * 12 + 20 * 15

    # Fixing it doesn't touch the next weight either.
    body = {"weight_kg": 25, "reps": 15}
    fix = await client.put(f"{PAST}/{workout_id}/sets/{row_id}/4", json=body, headers=user)
    assert fix.is_success
    assert await _target(db_session, exercise_id) == raised


async def test_last_time_is_the_last_planned_set(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    sets = [(40.0, 9), (40.0, 9), (40.0, 9), (20.0, 15)]
    _, _, exercise_id, _ = await _lift(client, db_session, user, sets)
    workout = await _next(client, user)
    await _lift_row(db_session, workout, exercise_id)
    last = (await _next(client, user))["main"][0]["last"]
    assert (last["weight_kg"], last["reps"]) == (40, 9)


@pytest.mark.parametrize(("change", "asked"), [(-1, 2), (0, 3), (1, 4)])
async def test_extra_starts_after_what_was_asked_for(
    client: AsyncClient, db_session: AsyncSession, user: Headers, change: int, asked: int
) -> None:
    """Progress can ask for a set fewer or more than the plan (ADR 0019). Doing all of it is
    the whole workout, one more is extra: no XP for it, and never "last time"."""
    exercise_id, amounts = None, []
    for extra in (0, 1):
        headers = await _sign_up(client)
        _, _, exercise_id, _ = await _lift(client, db_session, headers, [(40, 9)], exercise_id)
        await db_session.execute(
            update(ExerciseTarget)
            .where(ExerciseTarget.exercise_id == uuid.UUID(exercise_id))
            .values(set_change=change)
        )
        me = uuid.UUID((await client.get(ME, headers=headers)).json()["id"])
        if not await db_session.get(ExerciseTarget, (me, uuid.UUID(exercise_id))):
            db_session.add(
                ExerciseTarget(
                    user_id=me, exercise_id=uuid.UUID(exercise_id), set_change=change, reps_bonus=0
                )
            )
        await db_session.commit()
        workout = await _next(client, headers)
        row = await _lift_row(db_session, workout, exercise_id)
        served = await _next(client, headers)
        assert served["main"][0]["sets"] == asked
        session_id = await _open(client, headers, workout)
        for part in ("warm_up", "main", "finisher", "cool_down"):
            for planned in served[part]:
                more = extra if planned["id"] == row["id"] else 0
                for number in range(1, planned["sets"] + more + 1):
                    light = number > planned["sets"]
                    values = {"seconds": 30, "reps": 9, "weight_kg": 20 if light else 40}
                    await _tick(client, headers, session_id, planned["id"], number, values)
        result = await _finish(client, headers, session_id)
        item = next(i for i in result["xp"]["items"] if i["source"] == "workout")
        amounts.append(item["amount"])
        after = await _next(client, headers)
        await _lift_row(db_session, after, exercise_id)
        assert (await _next(client, headers))["main"][0]["last"]["weight_kg"] == 40
    assert amounts == [100, 100]


async def test_a_heavier_extra_set_can_be_a_new_best(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    _, _, exercise_id, _ = await _lift(client, db_session, user, [(40, 9)])
    *_, result = await _lift(
        client, db_session, user, [(40, 9), (40, 9), (40, 9), (45, 5)], exercise_id
    )
    assert [b["value"] for b in result["new_bests"]] == [45]


async def test_extra_sets_dont_pay_for_sets_left_out(
    client: AsyncClient, db_session: AsyncSession, user: Headers
) -> None:
    """Same planned sets, one with 5 extra: the same XP for the workout."""
    earned = []
    for extra in (0, 5):
        headers = await _sign_up(client)
        *_, result = await _lift(client, db_session, headers, [(40, 9)] * (3 + extra))
        item = next(i for i in result["xp"]["items"] if i["source"] == "workout")
        earned.append(item["amount"])
    assert earned[0] == earned[1]
    assert 0 < earned[0] < 100
