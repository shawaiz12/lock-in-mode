"""Who may change a workout, and changing it while they train (ADR 0061): Pro always, free one
workout a month; another exercise or one more in the middle of a workout; the free ways out;
what an added exercise counts for."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Event, ExerciseTarget, PlannedWorkout, User
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services.customizing import month_of
from tests.api.test_account_deletion import _train, _values
from tests.api.test_tracks import _make_pro, _user_id
from tests.api.test_workout_edit import GYM4, _back, _guest, _next, _url, _workout

ME = "/api/v1/me/customizing"
SESSIONS = "/api/v1/sessions"
LIBRARY = {e.slug: e for e in load_library().exercises}

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    """Past the strength test: the next workout is an ordinary one."""
    headers = await _guest(client)
    await _train(client, headers)
    return headers


async def _may(client: AsyncClient, headers: Headers) -> Json:
    return dict((await client.get(ME, headers=headers)).json())


async def _start(client: AsyncClient, headers: Headers, workout: Json) -> str:
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    assert started.is_success, started.text
    return str(started.json()["id"])


async def _log(client: AsyncClient, headers: Headers, session: str, row: Json, n: int) -> None:
    url = f"{SESSIONS}/{session}/sets/{row['id']}/{n}"
    done = await client.put(url, json=_values(row), headers=headers)
    assert done.status_code == 200, done.text


async def _do(client: AsyncClient, headers: Headers, session: str, workout: Json) -> None:
    """Everything the workout asks for."""
    parts = ("warm_up", "main", "finisher", "cool_down")
    for row in [r for part in parts for r in workout[part]]:
        for n in range(1, row["sets"] + 1):
            await _log(client, headers, session, row, n)


async def _finish(client: AsyncClient, headers: Headers, session: str) -> Json:
    done = await client.post(f"{SESSIONS}/{session}/finish", json={}, headers=headers)
    assert done.status_code == 200, done.text
    return dict(done.json())


async def _live(client: AsyncClient, headers: Headers, workout: Json) -> dict[str, Json]:
    read = await client.get(f"/api/v1/workouts/{workout['id']}/choices", headers=headers)
    assert read.status_code == 200, read.text
    return {c["exercise"]["slug"]: c for c in read.json()["choices"]}


async def _pick(
    client: AsyncClient, headers: Headers, workout: Json, row: Json, pick: str
) -> Response:
    url = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/pick"
    body = {"exercise_id": row["exercise"]["id"], "pick": pick}
    return await client.post(url, json=body, headers=headers)


async def _add(client: AsyncClient, headers: Headers, workout: Json, pick: str) -> Response:
    url = f"/api/v1/workouts/{workout['id']}/exercises"
    return await client.post(url, json={"pick": pick}, headers=headers)


async def _edit(client: AsyncClient, headers: Headers, workout: Json) -> Response:
    body = {"exercises": [_back(r) for r in workout["main"][:-1]]}
    return await client.put(_url(workout), json=body, headers=headers)


def _slugs(workout: Json) -> list[str]:
    return [r["exercise"]["slug"] for r in workout["main"]]


def _new_for(workout: Json, choices: dict[str, Json], row: Json | None = None) -> Json:
    """An exercise not in it yet; the same muscle as `row`."""
    muscle = None if row is None else LIBRARY[row["exercise"]["slug"]].primary_muscle
    return next(
        c
        for slug, c in choices.items()
        if slug not in _slugs(workout) and (muscle is None or c["muscle"] == muscle)
    )


# --- the month ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "zone", "since", "following"),
    [
        ("2026-12-31T18:59:00", "Asia/Karachi", "2026-11-30T19:00:00", date(2027, 1, 1)),
        ("2026-12-31T19:00:00", "Asia/Karachi", "2026-12-31T19:00:00", date(2027, 2, 1)),
        ("2026-12-31T19:00:00", "UTC", "2026-12-01T00:00:00", date(2027, 1, 1)),
        ("2027-02-28T12:00:00", "UTC", "2027-02-01T00:00:00", date(2027, 3, 1)),
    ],
)
def test_a_month_is_theirs(now: str, zone: str, since: str, following: date) -> None:
    at = datetime.fromisoformat(now).replace(tzinfo=UTC)
    start, after = month_of(at, ZoneInfo(zone))
    assert (start.astimezone(UTC).replace(tzinfo=None).isoformat(), after) == (since, following)


async def test_free_changes_one_workout_a_month(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    fresh = await _may(client, guest)
    assert (fresh["pro"], fresh["workout_ids"]) == (False, [])
    today = datetime.now(UTC).date()
    assert date.fromisoformat(fresh["next_on"]) == (today.replace(day=1) + timedelta(32)).replace(
        day=1
    )

    first = await _next(client, guest)
    plan = (await client.get("/api/v1/plans/current", headers=guest)).json()
    pending = [w for w in plan["workouts"] if w["status"] == "pending" and w["id"] != first["id"]]
    second = await _workout(client, guest, pending[0]["id"])
    assert (await _edit(client, guest, first)).status_code == 200
    assert (await _may(client, guest))["workout_ids"] == [first["id"]]
    # The same workout: as often as they like. Another one: next month.
    first = await _workout(client, guest, first["id"])
    assert (await _edit(client, guest, first)).status_code == 200
    refused = await _edit(client, guest, second)
    assert (refused.status_code, refused.json()["code"]) == (409, "free_change_used")
    assert refused.json()["detail"].startswith("You changed a workout this month.")
    assert await _workout(client, guest, second["id"]) == second
    # Looking and checking stay free.
    assert (await client.get(_url(second), headers=guest)).json()["can_edit"] is True
    checked = await client.post(
        f"{_url(second)}/check",
        json={"exercises": [_back(r) for r in second["main"]]},
        headers=guest,
    )
    assert checked.status_code == 200

    # A new month (the change moves back instead: the database's clock stands still here).
    user_id = await _user_id(client, guest)
    since, _ = month_of(datetime.now(UTC), ZoneInfo("UTC"))
    await db_session.execute(
        update(PlannedWorkout)
        .where(PlannedWorkout.id == uuid.UUID(first["id"]))
        .values(free_change_at=since - timedelta(seconds=1))
    )
    await db_session.commit()
    assert (await _may(client, guest))["workout_ids"] == []
    # On their own calendar: an hour east, that second is already this month.
    await db_session.execute(
        update(User).where(User.id == user_id).values(time_zone="Europe/Paris")
    )
    await db_session.commit()
    assert (await _may(client, guest))["workout_ids"] == [first["id"]]
    await db_session.execute(update(User).where(User.id == user_id).values(time_zone=None))
    await db_session.commit()
    assert (await _edit(client, guest, second)).status_code == 200


async def test_undoing_it_before_the_workout_gives_it_back(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    assert (await _edit(client, guest, workout)).status_code == 200
    assert (await client.delete(_url(workout), headers=guest)).status_code == 200
    assert (await _may(client, guest))["workout_ids"] == []


async def test_pro_has_no_limit_and_uses_nothing_up(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    plan = (await client.get("/api/v1/plans/current", headers=guest)).json()
    pending = [w["id"] for w in plan["workouts"] if w["status"] == "pending"][:3]
    for workout_id in pending:
        workout = await _workout(client, guest, workout_id)
        assert (await _edit(client, guest, workout)).status_code == 200
    may = await _may(client, guest)
    assert (may["pro"], may["workout_ids"]) == (True, [])


async def test_pro_bought_after_the_free_change_opens_every_workout(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    first = await _next(client, guest)
    assert (await _edit(client, guest, first)).status_code == 200
    await _make_pro(client, db_session, guest)
    plan = (await client.get("/api/v1/plans/current", headers=guest)).json()
    later = [w["id"] for w in plan["workouts"] if w["status"] == "pending"][1]
    assert (await _edit(client, guest, await _workout(client, guest, later))).status_code == 200


async def test_someone_elses_change_is_not_mine(client: AsyncClient, guest: Headers) -> None:
    other = await _guest(client)
    await _train(client, other)
    assert (await _edit(client, other, await _next(client, other))).status_code == 200
    assert (await _may(client, guest))["workout_ids"] == []


# --- another exercise, in the middle of the workout -----------------------------------------


async def test_pick_another_before_its_first_set(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][1]
    choice = _new_for(workout, await _live(client, guest, workout), row)
    picked = await _pick(client, guest, workout, row, choice["exercise"]["id"])
    assert picked.status_code == 200, picked.text
    now = picked.json()

    assert _slugs(now) == [
        choice["exercise"]["slug"] if r["id"] == row["id"] else r["exercise"]["slug"]
        for r in workout["main"]
    ]
    new = now["main"][1]
    shown = ("sets", "reps_min", "reps_max", "seconds")
    assert [new[k] for k in shown] == [choice[k] for k in shown]
    assert (new["rest_seconds"], new["added"], new["swapped_out"]) == (
        row["rest_seconds"],
        False,
        False,
    )
    assert (await _may(client, guest))["workout_ids"] == [workout["id"]]
    events = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.WORKOUT_CHANGED_LIVE)
    )
    assert list(events) == [{"what": "replaced"}]

    # A double tap: the first one stands. And it's a whole part of the workout.
    again = await _pick(client, guest, workout, row, choice["exercise"]["id"])
    assert (again.status_code, again.json()["code"]) == (409, "exercise_changed")
    await _do(client, guest, session, now)
    assert (await _finish(client, guest, session))["xp"]["items"][0]["amount"] == 100
    # Today only: the same day next week has its own exercise.
    plan = (await client.get("/api/v1/plans/current", headers=guest)).json()
    later = next(
        w for w in plan["workouts"] if w["status"] == "pending" and w["title"] == workout["title"]
    )
    assert choice["exercise"]["slug"] not in _slugs(
        await _workout(client, guest, later["id"])
    ) or row["exercise"]["slug"] in _slugs(await _workout(client, guest, later["id"]))


async def test_pick_another_halfway_keeps_the_sets_done(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    assert row["sets"] >= 3
    await _log(client, guest, session, row, 1)
    choice = _new_for(workout, await _live(client, guest, workout), row)
    now = (await _pick(client, guest, workout, row, choice["exercise"]["id"])).json()

    old, new = now["main"][:2]
    assert (old["id"], old["swapped_out"], old["sets"]) == (row["id"], True, 1)
    assert (new["exercise"]["slug"], new["sets"]) == (
        choice["exercise"]["slug"],
        row["sets"] - 1,
    )
    assert (new["reps_min"], new["reps_max"]) == (choice["reps_min"], choice["reps_max"])
    assert new["practice_sets"] == 0
    assert len(now["main"]) == len(workout["main"]) + 1
    # The picker goes by what's in it now, not by what was swapped out.
    read = await client.get(f"/api/v1/workouts/{workout['id']}/choices", headers=guest)
    trained = [t["exercise_id"] for t in read.json()["trains"]]
    assert trained == [r["exercise"]["id"] for r in now["main"][1:]]
    # It can be changed again (the same workout), but not for one that's in it.
    twice = await _pick(client, guest, workout, new, workout["main"][2]["exercise"]["id"])
    assert (twice.status_code, twice.json()["code"]) == (409, "edit_not_possible")
    assert "already in this workout" in twice.json()["detail"]
    # The first one, back again: it's only swapped for today.
    back = await _pick(client, guest, workout, new, row["exercise"]["id"])
    assert back.status_code == 200, back.text


async def test_the_new_one_gets_its_own_sets_and_light_sets_only_with_weight(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    await _start(client, guest, workout)
    row = workout["main"][0]
    assert row["practice_sets"] > 0
    choices = await _live(client, guest, workout)
    other = next(
        c
        for slug, c in choices.items()
        if c["sets"] != row["sets"]
        and slug not in _slugs(workout)
        and "gym" in LIBRARY[slug].equipment
    )
    now = (await _pick(client, guest, workout, row, other["exercise"]["id"])).json()["main"][0]
    assert (now["sets"], now["practice_sets"]) == (other["sets"], row["practice_sets"])
    bodyweight = next(
        c for s, c in choices.items() if not LIBRARY[s].equipment and s not in _slugs(workout)
    )
    now = (await _pick(client, guest, workout, now, bodyweight["exercise"]["id"])).json()["main"][0]
    assert now["practice_sets"] == 0


async def test_a_finished_exercise_stays(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    for n in range(1, row["sets"] + 1):
        await _log(client, guest, session, row, n)
    choice = _new_for(workout, await _live(client, guest, workout), row)
    refused = await _pick(client, guest, workout, row, choice["exercise"]["id"])
    assert (refused.status_code, refused.json()["code"]) == (409, "edit_not_possible")
    assert (await _may(client, guest))["workout_ids"] == []  # nothing used up


async def test_the_strength_test_stays(client: AsyncClient) -> None:
    headers = await _guest(client)
    workout = await _next(client, headers)
    row = next(r for r in workout["main"] if r["is_test"])
    choice = _new_for(workout, await _live(client, headers, workout), row)
    refused = await _pick(client, headers, workout, row, choice["exercise"]["id"])
    assert (refused.status_code, refused.json()["code"]) == (409, "edit_not_possible")


async def test_only_the_workout_theyre_doing(client: AsyncClient, guest: Headers) -> None:
    plan = (await client.get("/api/v1/plans/current", headers=guest)).json()
    later = [w["id"] for w in plan["workouts"] if w["status"] == "pending"][1]
    workout = await _workout(client, guest, later)
    for url in (f"/api/v1/workouts/{later}/choices",):
        refused = await client.get(url, headers=guest)
        assert (refused.status_code, refused.json()["code"]) == (409, "not_next_workout")
    refused = await _add(client, guest, workout, workout["main"][0]["exercise"]["id"])
    assert (refused.status_code, refused.json()["code"]) == (409, "not_next_workout")
    # Nor someone else's.
    other = await _guest(client)
    hidden = await client.get(f"/api/v1/workouts/{later}/choices", headers=other)
    assert hidden.status_code == 404


async def test_when_the_month_is_used_the_free_ways_out_stay(
    client: AsyncClient, guest: Headers
) -> None:
    """Nobody is stuck in the gym: "show another" and "this hurts" never ask for Pro."""
    changed = await _next(client, guest)
    assert (await _edit(client, guest, changed)).status_code == 200
    await _train(client, guest)
    workout = await _next(client, guest)
    assert workout["id"] != changed["id"]
    await _start(client, guest, workout)
    choices = await _live(client, guest, workout)  # looking is free
    first, second = workout["main"][:2]
    choice = _new_for(workout, choices, first)
    for refused in (
        await _pick(client, guest, workout, first, choice["exercise"]["id"]),
        await _add(client, guest, workout, choice["exercise"]["id"]),
    ):
        assert (refused.status_code, refused.json()["code"]) == (409, "free_change_used")
    assert await _workout(client, guest, workout["id"]) == workout

    for row, reason in ((first, "another"), (second, "hurts")):
        url = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/swap"
        body = {"exercise_id": row["exercise"]["id"], "reason": reason}
        swapped = await client.post(url, json=body, headers=guest)
        assert swapped.status_code == 200, swapped.text
    assert (await _may(client, guest))["workout_ids"] == [changed["id"]]


# --- one more exercise ----------------------------------------------------------------------


async def test_add_one_at_the_end(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    """Shown as offered, in the history, no XP for it and no step in its progress."""
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    await _do(client, guest, session, workout)
    choice = _new_for(workout, await _live(client, guest, workout))

    async def progress() -> list[tuple[Any, ...]]:
        t = ExerciseTarget
        rows = await db_session.execute(
            select(t.set_change, t.reps_bonus, t.weight_kg, t.seconds, t.short_runs).where(
                t.exercise_id == uuid.UUID(choice["exercise"]["id"])
            )
        )
        return [tuple(row) for row in rows]

    before = await progress()
    added = await _add(client, guest, workout, choice["exercise"]["id"])
    assert added.status_code == 201, added.text
    now = added.json()
    new = now["main"][-1]
    shown = ("sets", "reps_min", "reps_max", "seconds", "rest_seconds")
    assert [new[k] for k in shown] == [choice[k] for k in shown]
    assert (new["exercise"]["slug"], new["added"]) == (choice["exercise"]["slug"], True)
    assert new["group"] == max(r["group"] for r in workout["main"]) + 1
    assert [r["id"] for r in now["main"][:-1]] == [r["id"] for r in workout["main"]]

    for n in range(1, new["sets"] + 1):
        await _log(client, guest, session, new, n)
    result = await _finish(client, guest, session)
    assert result["xp"]["items"][0]["amount"] == 100
    assert choice["exercise"]["slug"] not in [p["exercise"]["slug"] for p in result["progress"]]
    db_session.expire_all()
    assert await progress() == before
    past = await client.get(f"/api/v1/me/workouts/{workout['id']}", headers=guest)
    assert choice["exercise"]["slug"] in past.text


async def test_it_never_makes_up_for_what_was_left_out(client: AsyncClient, guest: Headers) -> None:
    """Half the workout and one of their own: half the XP, as without it."""
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    total = sum(r["sets"] for r in workout["main"] + workout["warm_up"] + workout["cool_down"])
    await _log(client, guest, session, workout["main"][0], 1)
    choice = _new_for(workout, await _live(client, guest, workout))
    new = (await _add(client, guest, workout, choice["exercise"]["id"])).json()["main"][-1]
    for n in range(1, new["sets"] + 1):
        await _log(client, guest, session, new, n)
    amount = (await _finish(client, guest, session))["xp"]["items"][0]["amount"]

    other = await _guest(client)
    await _train(client, other)
    plain = await _next(client, other)
    assert sum(r["sets"] for r in plain["main"] + plain["warm_up"] + plain["cool_down"]) == total
    session = await _start(client, other, plain)
    await _log(client, other, session, plain["main"][0], 1)
    assert (await _finish(client, other, session))["xp"]["items"][0]["amount"] == amount


async def test_added_and_never_started_is_forgotten(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    await _do(client, guest, session, workout)
    choice = _new_for(workout, await _live(client, guest, workout))
    assert (await _add(client, guest, workout, choice["exercise"]["id"])).status_code == 201
    result = await _finish(client, guest, session)
    assert result["xp"]["items"][0]["amount"] == 100
    assert _slugs(await _workout(client, guest, workout["id"])) == _slugs(workout)


async def test_twelve_is_the_most(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    await _start(client, guest, workout)
    free = [c for s, c in (await _live(client, guest, workout)).items() if s not in _slugs(workout)]
    room = 12 - len(workout["main"])
    for choice in free[:room]:
        assert (await _add(client, guest, workout, choice["exercise"]["id"])).status_code == 201
    refused = await _add(client, guest, workout, free[room]["exercise"]["id"])
    assert (refused.status_code, refused.json()["code"]) == (409, "edit_not_possible")


async def test_in_a_circuit_it_joins_the_rounds(client: AsyncClient) -> None:
    headers = await _guest(client, {**GYM4, "minutes_per_session": 10})
    await _train(client, headers)
    workout = await _next(client, headers)
    assert workout["format"] == "circuit"
    await _start(client, headers, workout)
    choices = await _live(client, headers, workout)
    choice = _new_for(workout, choices)
    new = (await _add(client, headers, workout, choice["exercise"]["id"])).json()["main"][-1]
    rounds = workout["main"][0]["sets"]
    assert (new["group"], new["sets"]) == (0, rounds)
    # Taking a place in it: the rounds are everyone's.
    swapped = _new_for(workout, {s: c for s, c in choices.items() if c is not choice})
    row = workout["main"][0]
    picked = await _pick(client, headers, workout, row, swapped["exercise"]["id"])
    assert {r["sets"] for r in picked.json()["main"]} == {rounds}


async def test_a_finisher_stays_the_last_thing_they_do(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    days = {"days": {"upper": "push-up", "lower": "bodyweight-squat"}}
    assert (await client.put("/api/v1/me/finishers", json=days, headers=guest)).is_success
    workout = await _next(client, guest)
    assert workout["main"][-1]["is_burnout"] is True
    await _start(client, guest, workout)
    choice = _new_for(workout, await _live(client, guest, workout))
    main = (await _add(client, guest, workout, choice["exercise"]["id"])).json()["main"]
    assert (main[-2]["added"], main[-1]["is_burnout"]) == (True, True)
    assert main[-2]["practice_sets"] == 0


async def test_cardio_days_have_nothing_to_pick(client: AsyncClient) -> None:
    headers = await _guest(client, {**GYM4, "goal": "lose_fat", "days_per_week": 5})
    for _ in range(12):
        workout = await _next(client, headers)
        if workout["format"] in ("intervals", "continuous"):
            break
        await _train(client, headers)
    read = await client.get(f"/api/v1/workouts/{workout['id']}/choices", headers=headers)
    assert (read.status_code, read.json()["code"]) == (409, "edit_not_possible")


# --- extra sets (ADR 0056) and the month -------------------------------------------------------


async def test_an_extra_set_takes_the_free_change_but_is_never_refused(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    me = await _user_id(client, guest)
    db_session.add(
        ExerciseTarget(user_id=me, exercise_id=uuid.UUID(row["exercise"]["id"]), set_change=1)
    )
    await db_session.commit()
    for n in range(1, row["sets"] + 2):  # progress asks for one more: not an extra one
        await _log(client, guest, session, row, n)
    assert (await _may(client, guest))["workout_ids"] == []
    await _log(client, guest, session, row, row["sets"] + 2)
    assert (await _may(client, guest))["workout_ids"] == [workout["id"]]
    await _finish(client, guest, session)

    # The next workout, done without signal: saved, whatever the month says.
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    for n in range(1, row["sets"] + 2):
        await _log(client, guest, session, row, n)


async def test_extra_sets_with_pro_use_nothing_up(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    user_id = await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    for n in range(1, row["sets"] + 2):
        await _log(client, guest, session, row, n)
    db_session.expire_all()
    stamped = await db_session.scalar(
        select(PlannedWorkout.free_change_at).where(PlannedWorkout.id == uuid.UUID(workout["id"]))
    )
    assert (user_id is not None, stamped) == (True, None)


# --- the same muscles --------------------------------------------------------------------------


async def test_the_screen_says_what_each_exercise_trains(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    read = (await client.get(_url(workout), headers=guest)).json()
    assert [t["exercise_id"] for t in read["trains"]] == [
        r["exercise"]["id"] for r in workout["main"]
    ]
    for trained, row in zip(read["trains"], workout["main"], strict=True):
        exercise = LIBRARY[row["exercise"]["slug"]]
        assert trained["muscle"] == exercise.primary_muscle
        assert trained["heads"] == list(exercise.targets)
        assert trained["movement"] == exercise.movement_slot
    curl = next(c for c in read["choices"] if c["exercise"]["slug"] == "dumbbell-curl")
    assert curl["heads"] == list(LIBRARY["dumbbell-curl"].targets)


async def test_show_another_keeps_the_muscle(client: AsyncClient, guest: Headers) -> None:
    """As often as they tap, it never drifts to another muscle while there's one left."""
    workout = await _next(client, guest)
    row = workout["main"][0]
    muscle = LIBRARY[row["exercise"]["slug"]].primary_muscle
    seen = {row["exercise"]["slug"]}
    for _ in range(6):
        url = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/swap"
        body = {"exercise_id": row["exercise"]["id"], "reason": "another"}
        swapped = await client.post(url, json=body, headers=guest)
        if swapped.status_code == 409:
            break
        row = swapped.json()["workout"]["main"][0]
        assert LIBRARY[row["exercise"]["slug"]].primary_muscle == muscle
        seen.add(row["exercise"]["slug"])
    assert len(seen) > 1
