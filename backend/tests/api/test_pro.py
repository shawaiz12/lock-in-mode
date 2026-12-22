"""Lock In Pro (ADR 0041): who is Pro, the Pro screen's offer, interest before launch, the
offer on workout 1's finish screen, and the rule that free stays free."""

import importlib
import pkgutil
import uuid
from datetime import timedelta
from typing import Any

import pytest
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute
from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api import pro_grant
from lock_in_mode_api.api import v1
from lock_in_mode_api.api.deps import get_pro_user
from lock_in_mode_api.models import Event, ProPass, User
from lock_in_mode_api.models.enums import EventName, ProSource
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services import pro

ME = "/api/v1/me"
PRO = "/api/v1/me/pro"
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


async def _guest(client: AsyncClient) -> tuple[Headers, uuid.UUID]:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = await client.get(ME, headers=headers)
    return headers, uuid.UUID(me.json()["id"])


async def _ready(client: AsyncClient, headers: Headers) -> None:
    assert (await client.put(f"{ME}/profile", json=HOME, headers=headers)).is_success
    assert (await client.post(f"{ME}/safety-screen", json=ALL_NO, headers=headers)).is_success
    assert (await client.post("/api/v1/plans", headers=headers)).status_code == 201


async def _do(client: AsyncClient, headers: Headers) -> Json:
    workout = dict((await client.get(NEXT, headers=headers)).json())
    started = await client.post(SESSIONS, json={"workout_id": workout["id"]}, headers=headers)
    session_id = started.json()["id"]
    row = next(r for r in workout["main"] if not r["swapped_out"])
    values = {"seconds": row["seconds"]} if row["seconds"] else {"reps": 10}
    url = f"{SESSIONS}/{session_id}/sets/{row['id']}/1"
    assert (await client.put(url, json=values, headers=headers)).status_code == 200
    finished = await client.post(f"{SESSIONS}/{session_id}/finish", json={}, headers=headers)
    assert finished.status_code == 200, finished.text
    return dict(finished.json())


async def _shift(db: AsyncSession, days: float) -> None:
    """Move every pass `days` into the past (negative: the future)."""
    by = timedelta(days=days)
    await db.execute(
        update(ProPass).values(starts_at=ProPass.starts_at - by, ends_at=ProPass.ends_at - by)
    )
    await db.flush()


# --- the Pro screen's offer -------------------------------------------------------------


async def test_everyone_starts_free_with_yearly_first_and_the_trial_on_it_only(
    client: AsyncClient,
) -> None:
    headers, _ = await _guest(client)
    assert (await client.get(PRO, headers=headers)).json() == {
        "pro": False,
        "source": None,
        "ends_at": None,
        "subscription": None,
        "plans": [
            {"plan": "yearly", "price_usd": 29.99, "trial_days": 14},
            {"plan": "monthly", "price_usd": 4.99, "trial_days": 0},
        ],
        "buying_open": False,
        "store_key": None,
        "founding_discount_percent": 50,
        "founding_member": False,
        "founding_offer": False,
    }


async def test_a_promo_makes_them_pro_until_it_ends(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    given = await pro.grant_promo(db_session, user_id, 30)

    body = (await client.get(PRO, headers=headers)).json()
    assert (body["pro"], body["source"]) == (True, "promo")
    assert given.ends_at is not None
    assert body["ends_at"] == given.ends_at.isoformat().replace("+00:00", "Z")

    await _shift(db_session, 31)  # the 30 days are over
    assert (await client.get(PRO, headers=headers)).json()["pro"] is False


async def test_a_pass_that_hasnt_started_isnt_pro_yet(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    await pro.grant_promo(db_session, user_id, 30)
    await _shift(db_session, -1)  # starts tomorrow
    assert (await client.get(PRO, headers=headers)).json()["pro"] is False


async def test_the_longest_running_pass_is_the_one_shown(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    await pro.grant_promo(db_session, user_id, 7)
    await pro.grant_promo(db_session, user_id, None)
    body = (await client.get(PRO, headers=headers)).json()
    assert (body["pro"], body["ends_at"]) == (True, None)


async def test_ending_promos_makes_them_free_again(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    await pro.grant_promo(db_session, user_id, None)
    await _shift(db_session, 1)  # given yesterday: ended, kept as history
    await pro.grant_promo(db_session, user_id, 10)  # given just now: removed

    assert await pro.end_promos(db_session, user_id) == 2

    assert (await client.get(PRO, headers=headers)).json()["pro"] is False
    assert await db_session.scalar(select(func.count()).select_from(ProPass)) == 1


async def test_only_a_promo_may_run_with_no_end(db_session: AsyncSession) -> None:
    user = User()
    db_session.add(user)
    await db_session.flush()
    db_session.add(ProPass(user_id=user.id, source=ProSource.STORE, ends_at=None))
    with pytest.raises(IntegrityError):
        await db_session.flush()


def test_the_grant_command_needs_one_way_and_a_real_length() -> None:
    with pytest.raises(SystemExit):
        pro_grant.main([str(uuid.uuid4())])  # no --days, --forever or --end
    with pytest.raises(SystemExit):
        pro_grant.main([str(uuid.uuid4()), "--days", "0"])
    with pytest.raises(SystemExit):
        pro_grant.main(["not-a-user-id", "--forever"])
    with pytest.raises(SystemExit):
        pro_grant.main([str(uuid.uuid4()), "--founding", "--forever"])  # one at a time


# --- interest before launch -------------------------------------------------------------


async def test_get_pro_taps_are_counted_and_nothing_else_changes(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, _ = await _guest(client)
    body = {"plan": "monthly", "placement": "settings"}

    response = await client.post(f"{PRO}/interest", json=body, headers=headers)

    assert response.status_code == 204
    found = await db_session.scalar(select(Event).where(Event.name == EventName.PRO_INTEREST))
    assert found is not None and found.props == body
    assert (await client.get(PRO, headers=headers)).json()["pro"] is False


async def test_nothing_is_counted_with_usage_data_off(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, _ = await _guest(client)
    await client.patch(ME, json={"share_usage_data": False}, headers=headers)
    body = {"plan": "yearly", "placement": "pro_feature"}
    assert (await client.post(f"{PRO}/interest", json=body, headers=headers)).status_code == 204
    assert await db_session.scalar(select(func.count()).select_from(Event)) == 0


@pytest.mark.parametrize(
    "body",
    [{"plan": "weekly", "placement": "settings"}, {"plan": "yearly", "placement": "popup"}, {}],
)
async def test_interest_refuses_plans_and_places_that_dont_exist(
    client: AsyncClient, body: Json
) -> None:
    headers, _ = await _guest(client)
    assert (await client.post(f"{PRO}/interest", json=body, headers=headers)).status_code == 422


# --- the first offer: after workout 1, never before ---------------------------------------


@pytest.fixture
async def _library(db_session: AsyncSession) -> None:
    await load_exercises(db_session, load_library())


@pytest.mark.usefixtures("_library")
async def test_workout_1_offers_pro_and_workout_2_doesnt(client: AsyncClient) -> None:
    headers, _ = await _guest(client)
    await _ready(client, headers)

    assert (await _do(client, headers))["offer_pro"] is True
    assert (await _do(client, headers))["offer_pro"] is False


@pytest.mark.usefixtures("_library")
async def test_someone_already_pro_isnt_offered_it(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    await pro.grant_promo(db_session, user_id, 30)
    await _ready(client, headers)

    assert (await _do(client, headers))["offer_pro"] is False
    names = await db_session.scalars(select(Event.name))
    assert EventName.PRO_OFFERED not in set(names)


# --- free stays free --------------------------------------------------------------------


def _needs(dependant: Dependant, target: object) -> bool:
    return any(d.call is target or _needs(d, target) for d in dependant.dependencies)


def _v1_routes() -> list[tuple[str, str, APIRoute]]:
    """(method, path, route) of every v1 endpoint, from each module's own router (FastAPI
    nests included routers, so app.routes doesn't list them flat)."""
    found = []
    for module in pkgutil.iter_modules(v1.__path__):
        router = importlib.import_module(f"{v1.__name__}.{module.name}").router
        for route in router.routes:
            if isinstance(route, APIRoute):
                found += [(method, f"/api/v1{route.path}", route) for method in route.methods or ()]
    return found


def test_only_what_pro_adds_needs_pro() -> None:
    """The rule of ADR 0041: nothing that was free before Pro may ever ask for it. A new
    Pro feature is added here on purpose, with its ADR."""
    routes = _v1_routes()
    assert len(routes) > 40  # the walk found the whole API
    gated = {
        (method, path) for method, path, route in routes if _needs(route.dependant, get_pro_user)
    }
    assert gated == {
        ("GET", "/api/v1/me/history/exercises/{exercise_id}"),
        ("GET", "/api/v1/me/history/blocks"),
        ("PUT", "/api/v1/me/focus"),  # ADR 0046: saving a focus (looking at it is free)
        ("PUT", "/api/v1/me/split/custom"),  # ADR 0047: their own split (switching is free)
        ("PUT", "/api/v1/me/finishers"),  # ADR 0050
        ("PUT", "/api/v1/me/tracks/{track}"),  # ADR 0048: starting a skill track (stop is free)
    }


@pytest.mark.parametrize("path", [PRO, f"{ME}/history"])
async def test_they_need_a_token(client: AsyncClient, path: str) -> None:
    assert (await client.get(path)).status_code == 401
