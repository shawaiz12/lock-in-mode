"""Changing a workout yourself through the API (ADR 0057): this workout free, every week with
Pro; typed numbers shown as typed; their progress left alone; undo, rebuilds, pain."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Event,
    ExerciseTarget,
    MovementRung,
    PlannedWorkout,
    PlannedWorkoutExercise,
    Profile,
    ProPass,
    SetLog,
)
from lock_in_mode_api.models.enums import EventName, MovementSlot, WorkoutPart
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from tests.api.test_account_deletion import _train
from tests.api.test_tracks import ALL_NO, PLANS, _make_pro, _user_id

GYM4: dict[str, Any] = {
    "goal": "build_muscle",
    "level": "some_experience",
    "location": "gym",
    "days_per_week": 4,
    "minutes_per_session": 60,
}
HOME: dict[str, Any] = {**GYM4, "location": "home", "equipment": ["pull_up_bar"]}
STATED = ("sets", "reps_min", "reps_max", "seconds")

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture(autouse=True)
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


async def _guest(client: AsyncClient, profile: Json = GYM4, safety: Json = ALL_NO) -> Headers:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    assert (await client.put("/api/v1/me/profile", json=profile, headers=headers)).is_success
    assert (await client.post("/api/v1/me/safety-screen", json=safety, headers=headers)).is_success
    assert (await client.post(PLANS, headers=headers)).status_code == 201
    return headers


@pytest.fixture
async def guest(client: AsyncClient) -> Headers:
    """Past the strength test: the next workout is an ordinary one."""
    headers = await _guest(client)
    await _train(client, headers)
    return headers


def _url(workout: Json) -> str:
    return f"/api/v1/workouts/{workout['id']}/edit"


async def _next(client: AsyncClient, headers: Headers) -> Json:
    return dict((await client.get(f"{PLANS}/current/next", headers=headers)).json())


async def _workout(client: AsyncClient, headers: Headers, workout_id: str) -> Json:
    return dict((await client.get(f"/api/v1/workouts/{workout_id}", headers=headers)).json())


async def _queue(client: AsyncClient, headers: Headers) -> list[Json]:
    plan = (await client.get(f"{PLANS}/current", headers=headers)).json()
    return [w for w in plan["workouts"] if w["status"] == "pending"]


async def _choices(client: AsyncClient, headers: Headers, workout: Json) -> dict[str, Json]:
    read = await client.get(_url(workout), headers=headers)
    assert read.status_code == 200, read.text
    return {c["exercise"]["slug"]: c for c in read.json()["choices"]}


def _back(row: Json, **changes: Any) -> Json:
    """A row sent back as the app shows it."""
    item = {k: row[k] for k in (*STATED, "rest_seconds")}
    return item | {
        "planned_exercise_id": row["id"],
        "exercise_id": row["exercise"]["id"],
        **changes,
    }


def _new(choice: Json, **changes: Any) -> Json:
    item = {k: choice[k] for k in (*STATED, "rest_seconds")}
    return item | {"exercise_id": choice["exercise"]["id"], **changes}


async def _save(
    client: AsyncClient, headers: Headers, workout: Json, items: list[Json], keep: bool = False
) -> Json:
    body = {"exercises": items, "every_week": keep}
    saved = await client.put(_url(workout), json=body, headers=headers)
    assert saved.status_code == 200, saved.text
    return dict(saved.json())


def _slugs(workout: Json) -> list[str]:
    return [r["exercise"]["slug"] for r in workout["main"]]


def _shown(row: Json) -> tuple[Any, ...]:
    return tuple(row[k] for k in STATED)


async def _target(db: AsyncSession, user_id: uuid.UUID, exercise_id: str, **values: Any) -> None:
    db.add(ExerciseTarget(user_id=user_id, exercise_id=uuid.UUID(exercise_id), **values))
    await db.commit()


# --- the screen ---------------------------------------------------------------------------


async def test_the_screen_has_every_exercise_with_the_plans_numbers(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    read = (await client.get(_url(workout), headers=guest)).json()
    assert (read["can_edit"], read["why_not"]) == (True, None)
    assert (read["can_keep"], read["why_not_keep"], read["pro"]) == (True, None, False)
    assert (read["edited"], read["kept"], read["circuit"]) == (False, False, False)
    assert read["day"] == workout["title"]
    choices = {c["exercise"]["slug"]: c for c in read["choices"]}
    assert {"barbell-bench-press", "push-up", "dumbbell-curl", "plank"} <= set(choices)
    curl = choices["dumbbell-curl"]
    assert (curl["sets"], curl["reps_min"], curl["reps_max"], curl["seconds"]) == (2, 10, 15, None)
    assert (curl["muscle"], curl["is_timed"], curl["rest_seconds"]) == ("biceps", False, 60)
    assert choices["plank"]["seconds"] == 40
    hard = [c["hard"] for c in read["choices"] if not c["cautions"]]
    assert hard == sorted(hard)  # what suits them first


async def test_days_that_run_on_a_timer_say_why_not(client: AsyncClient) -> None:
    headers = await _guest(client, {**GYM4, "goal": "stamina", "level": "beginner"})
    cardio = next(
        w for w in await _queue(client, headers) if w["kind"] in ("steady_cardio", "long_cardio")
    )
    read = (await client.get(_url(cardio), headers=headers)).json()
    assert read["can_edit"] is False
    assert read["why_not"].startswith("Cardio, HIIT and mobility")
    assert read["choices"] == []
    detail = await _workout(client, headers, cardio["id"])
    item = {"exercise_id": detail["main"][0]["exercise"]["id"], "sets": 1, "rest_seconds": 0}
    for method, path in (("PUT", ""), ("POST", "/check")):
        answer = await client.request(
            method,
            _url(cardio) + path,
            json={"exercises": [item]},
            headers=headers,
        )
        assert (answer.status_code, answer.json()["code"]) == (409, "edit_not_possible")


async def test_not_theirs_not_started_not_done(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    workout = await _next(client, guest)
    items = [_back(r) for r in workout["main"]]
    other = await _guest(client)
    assert (await client.get(_url(workout), headers=other)).status_code == 404
    body = {"exercises": items}
    assert (await client.put(_url(workout), json=body, headers=other)).status_code == 404
    assert (await client.get(_url(workout))).status_code == 401

    done = next(
        w
        for w in (await client.get(f"{PLANS}/current", headers=guest)).json()["workouts"]
        if w["status"] == "done"
    )
    read = (await client.get(_url(done), headers=guest)).json()
    assert (read["can_edit"], read["why_not"]) == (False, "This workout is done or skipped.")
    assert (await client.delete(_url(done), headers=guest)).status_code == 409

    # A workout left in an older block.
    old = (await _queue(client, guest))[-1]
    longer = GYM4 | {"minutes_per_session": 45}
    assert (await client.put("/api/v1/me/profile", json=longer, headers=guest)).is_success
    assert (await client.get(_url(old), headers=guest)).status_code == 404

    workout = await _next(client, guest)
    body = {"exercises": [_back(r) for r in workout["main"]]}
    started = await client.post(
        "/api/v1/sessions", json={"workout_id": workout["id"]}, headers=guest
    )
    assert started.status_code == 201
    for answer in (
        await client.get(_url(workout), headers=guest),
        await client.put(_url(workout), json=body, headers=guest),
        await client.delete(_url(workout), headers=guest),
    ):
        assert (answer.status_code, answer.json()["code"]) == (409, "session_in_progress")


# --- changing one workout (free) ----------------------------------------------------------


async def test_pick_add_remove_reorder_and_change_numbers(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    workout = await _next(client, guest)
    others = {w["id"]: await _workout(client, guest, w["id"]) for w in await _queue(client, guest)}
    first, second, third, *_ = workout["main"]
    choices = await _choices(client, guest, workout)
    items = [
        _back(second, sets=second["sets"] + 2, rest_seconds=150),
        _new(choices["dumbbell-curl"], reps_min=6, reps_max=8),
        _back(third, exercise_id=choices["leg-press"]["exercise"]["id"])
        | {k: choices["leg-press"][k] for k in (*STATED, "rest_seconds")},
    ]

    saved = await _save(client, guest, workout, items)

    assert _slugs(saved) == [second["exercise"]["slug"], "dumbbell-curl", "leg-press"]
    assert [_shown(r) for r in saved["main"]] == [_shown(i) for i in items]
    assert [r["rest_seconds"] for r in saved["main"]] == [i["rest_seconds"] for i in items]
    assert all(r["reps_in_reserve"] == 2 for r in saved["main"])
    assert [r["group"] for r in saved["main"]] == [0, 1, 2]
    assert first["exercise"]["slug"] not in _slugs(saved)
    assert saved["total_minutes"] < workout["total_minutes"]
    assert saved["warm_up"]
    assert saved["id"] == workout["id"]
    # Only this one: every other workout is exactly as it was.
    for workout_id, before in others.items():
        if workout_id != workout["id"]:
            assert await _workout(client, guest, workout_id) == before
    assert (await client.get(_url(workout), headers=guest)).json()["edited"] is True
    events = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.WORKOUT_EDITED)
    )
    assert [(e["every_week"], e["exercises"]) for e in events] == [(False, 3)]

    # And it can be trained like any other.
    assert (await _train(client, guest))["id"] == workout["id"]
    assert (await _next(client, guest))["id"] != workout["id"]


async def test_saved_as_it_was_changes_nothing(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    saved = await _save(client, guest, workout, [_back(r) for r in workout["main"]])

    def plain(w: Json) -> Json:
        parts = ("warm_up", "main", "finisher", "cool_down")
        return w | {p: [{**r, "id": None} for r in w[p]] for p in parts}

    assert plain(saved) == plain(workout)


async def test_what_they_type_is_what_they_see_with_progress_on_top(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    """A saved extra set, rep nudge and weight sit on top of the plan's numbers."""
    workout = await _next(client, guest)
    row = workout["main"][0]
    me = await _user_id(client, guest)
    await db_session.execute(delete(ExerciseTarget).where(ExerciseTarget.user_id == me))
    values = {"set_change": 1, "reps_bonus": 2, "weight_kg": 50}
    await _target(db_session, me, row["exercise"]["id"], **values)
    shown = (await _next(client, guest))["main"][0]
    assert (shown["sets"], shown["reps_min"]) == (row["sets"] + 1, row["reps_min"] + 2)

    async def stored() -> PlannedWorkoutExercise:
        db_session.expire_all()
        found = await db_session.scalar(
            select(PlannedWorkoutExercise).where(
                PlannedWorkoutExercise.planned_workout_id == uuid.UUID(workout["id"]),
                PlannedWorkoutExercise.part == WorkoutPart.MAIN,
                PlannedWorkoutExercise.position == 1,
            )
        )
        assert found is not None
        return found

    # Only the sets: the plan's own number moves, progress stays on top.
    saved = await _save(client, guest, workout, [_back(shown, sets=6)])
    assert (saved["main"][0]["sets"], saved["main"][0]["reps_min"]) == (6, shown["reps_min"])
    assert saved["main"][0]["weight_kg"] == 50
    assert ((await stored()).sets, (await stored()).typed) == (5, False)

    # One set, while progress adds one: only possible as typed.
    saved = await _save(client, guest, workout, [_back(saved["main"][0], sets=1)])
    assert saved["main"][0]["sets"] == 1
    assert (await stored()).typed is True

    # Other reps: exactly those, with the suggested weight still there.
    reps = {"sets": 4, "reps_min": 3, "reps_max": 5}
    saved = await _save(client, guest, workout, [_back(saved["main"][0], **reps)])
    assert _shown(saved["main"][0]) == (4, 3, 5, None)
    assert saved["main"][0]["weight_kg"] == 50
    assert (await stored()).typed is True


async def test_one_off_numbers_never_move_their_progress(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    """3-5 heavy today, all hit: next week's 8-12 keeps its own weight."""
    workout = await _next(client, guest)
    row, plain = workout["main"][:2]
    me = await _user_id(client, guest)
    await db_session.execute(delete(ExerciseTarget).where(ExerciseTarget.user_id == me))
    await _target(db_session, me, row["exercise"]["id"], weight_kg=50)
    await _target(db_session, me, plain["exercise"]["id"], weight_kg=50)
    items = [_back(row, sets=2, reps_min=3, reps_max=5), _back(plain)]
    saved = await _save(client, guest, workout, items)
    session = (
        await client.post("/api/v1/sessions", json={"workout_id": workout["id"]}, headers=guest)
    ).json()["id"]
    for r in saved["main"]:
        for number in range(1, r["sets"] + 1):
            body = {"weight_kg": 80, "reps": r["reps_max"]}
            url = f"/api/v1/sessions/{session}/sets/{r['id']}/{number}"
            assert (await client.put(url, json=body, headers=guest)).is_success
    done = await client.post(f"/api/v1/sessions/{session}/finish", json={}, headers=guest)

    stepped = [p["exercise"]["slug"] for p in done.json()["progress"]]
    assert stepped == [plain["exercise"]["slug"]]
    db_session.expire_all()
    weight = await db_session.scalar(
        select(ExerciseTarget.weight_kg).where(
            ExerciseTarget.exercise_id == uuid.UUID(row["exercise"]["id"])
        )
    )
    assert weight == 50


async def test_an_exercise_they_picked_never_turns_into_a_harder_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    """At home a bodyweight move at the top steps up its ladder. Not one they chose."""
    headers = await _guest(client, HOME)
    await _train(client, headers)
    workout = await _next(client, headers)
    choices = await _choices(client, headers, workout)
    easy = choices["knee-push-up"]
    await _save(client, headers, workout, [_new(easy)])
    me = await _user_id(client, headers)

    async def rung() -> int | None:
        db_session.expire_all()
        found: int | None = await db_session.scalar(
            select(MovementRung.difficulty).where(
                MovementRung.user_id == me, MovementRung.movement == MovementSlot.HORIZONTAL_PUSH
            )
        )
        return found

    before = await rung()
    await _target(db_session, me, easy["exercise"]["id"], set_change=1)  # its last step
    fresh = await _next(client, headers)
    (row,) = fresh["main"]
    session = (
        await client.post("/api/v1/sessions", json={"workout_id": fresh["id"]}, headers=headers)
    ).json()["id"]
    for number in range(1, row["sets"] + 1):
        url = f"/api/v1/sessions/{session}/sets/{row['id']}/{number}"
        body = {"reps": row["reps_max"]}
        assert (await client.put(url, json=body, headers=headers)).is_success
    done = await client.post(f"/api/v1/sessions/{session}/finish", json={}, headers=headers)
    assert done.json()["progress"] == []
    assert await rung() == before


async def test_a_rebuild_leaves_their_workout_alone_except_what_hurts(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)  # two changed workouts in a month (ADR 0061)
    later = (await _queue(client, guest))[1]
    choices = await _choices(client, guest, later)
    mine = [_new(choices[s], sets=5) for s in ("leg-press", "calf-raise", "plank") if s in choices]
    saved = await _save(client, guest, later, mine)

    # Something hurts in today's workout: the block is rebuilt around it.
    today = await _next(client, guest)
    row = today["main"][0]
    swap = f"/api/v1/workouts/{today['id']}/exercises/{row['id']}/swap"
    body = {"exercise_id": row["exercise"]["id"], "reason": "hurts"}
    assert (await client.post(swap, json=body, headers=guest)).is_success
    assert await _workout(client, guest, later["id"]) == saved

    # Now what hurts is in the workout they made: a stand-in takes its numbers.
    await _save(client, guest, today, [_new(choices["leg-press"])])
    today = await _next(client, guest)
    row = today["main"][0]
    swap = f"/api/v1/workouts/{today['id']}/exercises/{row['id']}/swap"
    body = {"exercise_id": row["exercise"]["id"], "reason": "hurts"}
    assert (await client.post(swap, json=body, headers=guest)).is_success
    after = await _workout(client, guest, later["id"])
    assert "leg-press" not in _slugs(after)
    assert _slugs(after)[1:] == _slugs(saved)[1:]
    assert after["main"][0]["sets"] == 5
    assert (await client.get(_url(later), headers=guest)).json()["edited"] is True


async def test_undo_brings_the_apps_workout_back(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    choices = await _choices(client, guest, workout)
    await _save(client, guest, workout, [_new(choices["plank"])])

    undone = await client.delete(_url(workout), headers=guest)

    assert undone.status_code == 200
    assert _slugs(undone.json()) == _slugs(workout)
    assert [_shown(r) for r in undone.json()["main"]] == [_shown(r) for r in workout["main"]]
    assert undone.json()["total_minutes"] == workout["total_minutes"]
    assert (await client.get(_url(workout), headers=guest)).json()["edited"] is False
    again = await client.delete(_url(workout), headers=guest)  # nothing to undo: no harm
    assert _slugs(again.json()) == _slugs(workout)


# --- what stays, and what doesn't work ----------------------------------------------------


async def test_the_strength_test_stays_in_the_first_workout(client: AsyncClient) -> None:
    headers = await _guest(client)
    workout = await _next(client, headers)
    tests = [r for r in workout["main"] if r["is_test"]]
    free = [r for r in workout["main"] if not r["is_test"]]
    assert tests and free
    choices = await _choices(client, headers, workout)

    missing = {"exercises": [_back(r) for r in [*free, *tests[1:]]]}
    answer = await client.put(_url(workout), json=missing, headers=headers)
    assert (answer.status_code, answer.json()["code"]) == (409, "edit_not_possible")
    assert tests[0]["exercise"]["name"] in answer.json()["detail"]
    other = {"exercise_id": choices["plank"]["exercise"]["id"], "seconds": 30}
    other |= {"reps_min": None, "reps_max": None}
    swapped = {"exercises": [_back(tests[0], **other), *[_back(r) for r in tests[1:]]]}
    assert (await client.put(_url(workout), json=swapped, headers=headers)).status_code == 409

    # Its numbers can't be typed over, and the rest is theirs.
    items = [_new(choices["plank"]), *[_back(r, sets=9) for r in tests]]
    saved = await _save(client, headers, workout, items)
    assert _slugs(saved) == ["plank", *[r["exercise"]["slug"] for r in tests]]
    assert [_shown(r) for r in saved["main"][1:]] == [_shown(r) for r in tests]
    assert all(r["is_test"] for r in saved["main"][1:])

    read = (await client.get(_url(workout), headers=headers)).json()
    assert read["can_keep"] is False
    assert read["why_not_keep"].startswith("This is your strength test")


async def test_what_doesnt_work_says_why(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    row = next(r for r in workout["main"] if r["seconds"] is None)
    choices = await _choices(client, guest, workout)
    plank = choices["plank"]
    warm_up = workout["warm_up"][0]["exercise"]["id"]
    reps = {"sets": 3, "reps_min": 8, "reps_max": 12, "rest_seconds": 60}
    cases = [
        ({"exercise_id": plank["exercise"]["id"], **reps}, "Plank needs seconds"),
        (_back(row, reps_min=None, reps_max=None, seconds=30), "needs reps"),
        (_back(row, reps_min=None, reps_max=None), "needs reps"),
        (_new(plank) | {"seconds": None}, "Plank needs seconds"),
        ({"exercise_id": warm_up, **reps}, "can't use that exercise"),
        ({"exercise_id": str(uuid.uuid4()), **reps}, "can't use that exercise"),
        (_back(row, planned_exercise_id=str(uuid.uuid4())), "changed since you opened it"),
    ]
    for item, words in cases:
        for method, path in (("PUT", ""), ("POST", "/check")):
            answer = await client.request(
                method, _url(workout) + path, json={"exercises": [item]}, headers=guest
            )
            assert (answer.status_code, answer.json()["code"]) == (409, "edit_not_possible")
            assert words in answer.json()["detail"]
    invalid: list[list[Json]] = [
        [],
        [_back(row), _new(choices["plank"]), _new(choices["plank"])],
        [_back(row), _back(row, exercise_id=plank["exercise"]["id"])],
        [_back(row, sets=0)],
        [_back(row, sets=11)],
        [_back(row, reps_min=12, reps_max=8)],
        [_back(row, reps_min=None)],
        [_back(row, seconds=30)],
        [_back(row, rest_seconds=601)],
        [_new(c) for c in list(choices.values())[:13]],
    ]
    for items in invalid:
        answer = await client.put(_url(workout), json={"exercises": items}, headers=guest)
        assert answer.status_code == 422, items
    assert await _next(client, guest) == workout


async def test_a_safety_yes_and_pain_keep_exercises_off_the_list(
    client: AsyncClient, guest: Headers
) -> None:
    gentle = await _guest(client, safety=ALL_NO | {"heart_condition": True})
    mine = await _choices(client, gentle, await _next(client, gentle))
    assert not any("low_intensity" in c["cautions"] for c in mine.values())

    workout = await _next(client, guest)
    row = workout["main"][0]
    swap = f"/api/v1/workouts/{workout['id']}/exercises/{row['id']}/swap"
    body = {"exercise_id": row["exercise"]["id"], "reason": "hurts"}
    assert (await client.post(swap, json=body, headers=guest)).is_success
    choices = await _choices(client, guest, workout)
    assert row["exercise"]["slug"] not in choices
    answer = await client.put(
        _url(workout),
        json={"exercises": [_new(choices["plank"]) | {"exercise_id": row["exercise"]["id"]}]},
        headers=guest,
    )
    assert answer.status_code == 409


async def test_a_circuit_does_its_rounds_together(client: AsyncClient) -> None:
    headers = await _guest(client, {**GYM4, "minutes_per_session": 10})
    await _train(client, headers)
    workout = await _next(client, headers)
    read = (await client.get(_url(workout), headers=headers)).json()
    assert read["circuit"] is True
    choices = {c["exercise"]["slug"]: c for c in read["choices"]}
    rounds = workout["main"][0]["sets"]
    assert {c["sets"] for c in read["choices"]} == {rounds}
    items = [_back(r, sets=4) for r in workout["main"]]
    uneven = [*items, _new(choices["plank"], sets=3)]
    answer = await client.put(_url(workout), json={"exercises": uneven}, headers=headers)
    assert answer.status_code == 409
    saved = await _save(client, headers, workout, [*items, _new(choices["plank"], sets=4)])
    assert {(r["sets"], r["group"]) for r in saved["main"]} == {(4, 0)}


async def test_the_check_counts_minutes_and_says_so(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    check = _url(workout) + "/check"
    same = {"exercises": [_back(r) for r in workout["main"]]}
    answer = (await client.post(check, json=same, headers=guest)).json()
    assert answer == {"minutes": workout["total_minutes"], "tips": []}
    more = {"exercises": [_back(r, sets=8) for r in workout["main"]]}
    answer = (await client.post(check, json=more, headers=guest)).json()
    assert answer["minutes"] > 60
    assert answer["tips"][0] == f"About {answer['minutes']} minutes. You asked for 60."
    assert len(answer["tips"]) == 2
    assert await _next(client, guest) == workout  # nothing saved
    saved = await _save(client, guest, workout, more["exercises"])
    assert saved["total_minutes"] == answer["minutes"]


async def test_sets_their_progress_added_are_no_reason_to_warn(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    short = GYM4 | {"minutes_per_session": 30}
    assert (await client.put("/api/v1/me/profile", json=short, headers=guest)).is_success
    workout = await _next(client, guest)
    me = await _user_id(client, guest)
    await db_session.execute(delete(ExerciseTarget).where(ExerciseTarget.user_id == me))
    for row in workout["main"]:
        await _target(db_session, me, row["exercise"]["id"], set_change=1)
    more = await _next(client, guest)
    items = [_back(r) for r in more["main"]]
    check = await client.post(_url(workout) + "/check", json={"exercises": items}, headers=guest)
    assert check.json()["minutes"] > 30
    assert check.json()["tips"] == []


# --- every week (Pro) ---------------------------------------------------------------------


async def test_every_week_is_pro(client: AsyncClient, guest: Headers) -> None:
    workout = await _next(client, guest)
    body = {"exercises": [_back(workout["main"][0])], "every_week": True}
    answer = await client.put(_url(workout), json=body, headers=guest)
    assert (answer.status_code, answer.json()["code"]) == (403, "pro_required")
    assert await _next(client, guest) == workout


async def test_a_kept_day_is_theirs_in_every_week_and_block(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    before = {w["id"]: await _workout(client, guest, w["id"]) for w in await _queue(client, guest)}
    choices = await _choices(client, guest, workout)
    first = workout["main"][0]
    items = [
        _new(choices["dumbbell-curl"], sets=4, reps_min=6, reps_max=8),
        _back(first, sets=5),
    ]

    saved = await _save(client, guest, workout, items, keep=True)

    want = ["dumbbell-curl", first["exercise"]["slug"]]
    assert _slugs(saved) == want
    assert [_shown(r) for r in saved["main"]] == [_shown(i) for i in items]
    same_day = [w for w in before.values() if w["title"] == workout["title"]]
    assert len(same_day) > 2
    for w in before.values():
        now = await _workout(client, guest, w["id"])
        if w["title"] != workout["title"]:
            assert _slugs(now) == _slugs(w)
            continue
        assert _slugs(now) == want
        if w["recovery"]:
            assert [r["sets"] for r in now["main"]] == [2, 3]
        else:
            assert [r["sets"] for r in now["main"]] == [4, 5]
    read = (await client.get(_url(workout), headers=guest)).json()
    assert (read["kept"], read["edited"]) == (True, False)

    # A new block, from changed answers: still theirs.
    longer = GYM4 | {"minutes_per_session": 75}
    assert (await client.put("/api/v1/me/profile", json=longer, headers=guest)).is_success
    fresh = [w for w in await _queue(client, guest) if w["title"] == workout["title"]]
    assert fresh
    assert _slugs(await _workout(client, guest, fresh[0]["id"])) == want


async def test_kept_numbers_are_a_new_start_and_progress_goes_on(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    changed, untouched = workout["main"][:2]
    me = await _user_id(client, guest)
    await db_session.execute(delete(ExerciseTarget).where(ExerciseTarget.user_id == me))
    for row in (changed, untouched):
        values = {"set_change": 1, "reps_bonus": 2, "weight_kg": 50}
        await _target(db_session, me, row["exercise"]["id"], **values)
    shown = (await _next(client, guest))["main"]
    items = [_back(shown[0], reps_min=5, reps_max=7), _back(shown[1])]

    saved = await _save(client, guest, workout, items, keep=True)

    assert [_shown(r) for r in saved["main"]] == [_shown(i) for i in items]
    assert [r["weight_kg"] for r in saved["main"]] == [50, 50]
    db_session.expire_all()
    targets = {
        str(t.exercise_id): (t.set_change, t.reps_bonus, t.weight_kg)
        for t in await db_session.scalars(
            select(ExerciseTarget).where(ExerciseTarget.user_id == me)
        )
    }
    assert targets[changed["exercise"]["id"]] == (0, 0, 50)
    assert targets[untouched["exercise"]["id"]] == (1, 2, 50)
    # Not typed for once: hitting the top steps it up like any other.
    rows = await db_session.scalars(
        select(PlannedWorkoutExercise).where(
            PlannedWorkoutExercise.planned_workout_id == uuid.UUID(workout["id"]),
            PlannedWorkoutExercise.part == WorkoutPart.MAIN,
        )
    )
    assert [(r.typed, r.own_pick) for r in rows] == [(False, True), (False, True)]


async def test_without_pro_it_waits_and_comes_back_with_pro(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    choices = await _choices(client, guest, workout)
    await _save(client, guest, workout, [_new(choices["plank"])], keep=True)
    now = datetime.now(UTC)
    ended = {"starts_at": now - timedelta(days=9), "ends_at": now - timedelta(days=1)}
    await db_session.execute(update(ProPass).values(**ended))
    await db_session.commit()

    async def rebuild() -> Json:
        today = await _next(client, guest)
        await _save(client, guest, today, [_new(choices["plank"])])
        assert (await client.delete(_url(today), headers=guest)).is_success
        return await _next(client, guest)

    assert _slugs(await rebuild()) == _slugs(workout)
    read = (await client.get(_url(workout), headers=guest)).json()
    assert (read["pro"], read["kept"]) == (False, False)
    me = await _user_id(client, guest)
    db_session.expire_all()
    profile = await db_session.get(Profile, me)
    assert profile is not None
    assert profile.kept_workouts  # undoing today's change never touched it

    await _make_pro(client, db_session, guest)
    assert _slugs(await rebuild()) == ["plank"]


async def test_undo_goes_one_step_back(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    choices = await _choices(client, guest, workout)
    kept = await _save(client, guest, workout, [_new(choices["plank"])], keep=True)
    await _save(client, guest, kept, [_new(choices["leg-press"])])
    assert _slugs(await _next(client, guest)) == ["leg-press"]
    assert _slugs((await client.delete(_url(workout), headers=guest)).json()) == ["plank"]
    back = (await client.delete(_url(workout), headers=guest)).json()
    assert _slugs(back) == _slugs(workout)
    later = [w for w in await _queue(client, guest) if w["title"] == workout["title"]]
    for w in later:
        assert "plank" not in _slugs(await _workout(client, guest, w["id"]))[:1]


@pytest.mark.parametrize("why", ["recovery", "this_week", "comeback"])
async def test_some_workouts_are_only_for_once(
    client: AsyncClient, db_session: AsyncSession, guest: Headers, why: str
) -> None:
    await _make_pro(client, db_session, guest)
    workout = await _next(client, guest)
    if why == "recovery":
        await db_session.execute(
            update(PlannedWorkout)
            .where(PlannedWorkout.id == uuid.UUID(workout["id"]))
            .values(recovery=True)
        )
    elif why == "this_week":
        week = {"week_start": "2026-12-28", "target": 1, "workouts": 1, "split": "full_body"}
        await db_session.execute(
            update(PlannedWorkout)
            .where(PlannedWorkout.id == uuid.UUID(workout["id"]))
            .values(fitted=week | {"trained": [], "index": 0})
        )
    else:
        long_ago = datetime.now(UTC) - timedelta(days=40)
        await db_session.execute(update(SetLog).values(logged_at=long_ago))
    await db_session.commit()
    workout = await _next(client, guest)
    read = (await client.get(_url(workout), headers=guest)).json()
    assert (read["can_edit"], read["can_keep"]) == (True, False)
    assert read["why_not_keep"].endswith("for this workout only.")
    items = [_back(r, sets=r["sets"] + 1) for r in workout["main"]]
    body = {"exercises": items, "every_week": True}
    answer = await client.put(_url(workout), json=body, headers=guest)
    assert (answer.status_code, answer.json()["code"]) == (409, "edit_not_possible")
    # Eased or lighter, what they type is still what they see.
    saved = await _save(client, guest, workout, items)
    assert [_shown(r) for r in saved["main"]] == [_shown(i) for i in items]
