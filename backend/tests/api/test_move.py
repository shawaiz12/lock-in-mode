"""Move to another phone (ADR 0042): a one-time code made on one device signs another
device into the same account. Real Redis (db 15, emptied per test), real sign-ins."""

import re
import uuid
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.api import rate_limit
from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.redis import get_redis, redis_client
from lock_in_mode_api.main import app
from lock_in_mode_api.models import Event
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.services import move

ME = "/api/v1/me"
MAKE = "/api/v1/me/move-code"
REDEEM = "/api/v1/auth/move"
SHAPE = re.compile(rf"^[{move.ALPHABET}]{{4}}-[{move.ALPHABET}]{{4}}$")

type Headers = dict[str, str]


async def _guest(client: AsyncClient, platform: str | None = None) -> tuple[Headers, uuid.UUID]:
    extra = {"X-Lock-In-Platform": platform} if platform else {}
    response = await client.post("/api/v1/auth/guest", headers=extra)
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = await client.get(ME, headers=headers)
    return headers, uuid.UUID(me.json()["id"])


async def _code(client: AsyncClient, headers: Headers) -> str:
    response = await client.post(MAKE, headers=headers)
    assert response.status_code == 200, response.text
    return str(response.json()["code"])


@pytest.fixture
async def other_phone() -> AsyncIterator[AsyncClient]:
    """Another device on another network: no sign-in, its own IP."""
    transport = ASGITransport(app=app, client=("203.0.113.50", 5000))
    async with AsyncClient(transport=transport, base_url="http://test") as phone:
        yield phone


# --- making a code ------------------------------------------------------------------------


async def test_a_code_is_8_easy_letters_for_10_minutes(client: AsyncClient) -> None:
    headers, _ = await _guest(client)

    response = await client.post(MAKE, headers=headers)

    body = response.json()
    assert SHAPE.match(body["code"]), body["code"]
    assert not set(body["code"]) & set("01ILO")  # nothing that reads as something else
    ttl = await redis_client.ttl(
        f"move:user:{(await client.get(ME, headers=headers)).json()['id']}"
    )
    assert 590 <= ttl <= 600


def test_codes_are_random_and_typing_is_forgiving() -> None:
    assert len({move.new_code() for _ in range(200)}) == 200
    assert move.normalised(" k7qf-3mxa ") == "K7QF3MXA"
    assert move.normalised("k7qf 3mx") is None  # too short
    assert move.normalised("K7QF3MX0") is None  # a 0 is never in a code


async def test_only_the_code_s_hash_is_kept(client: AsyncClient) -> None:
    headers, user_id = await _guest(client)
    code = await _code(client, headers)

    keys = [k.decode() if isinstance(k, bytes) else k for k in await redis_client.keys("move:*")]

    assert sorted(keys) == sorted(
        [f"move:user:{user_id}", f"move:code:{move._hash(code.replace('-', ''))}"]
    )
    assert not any(code.replace("-", "") in key for key in keys)


async def test_a_code_needs_a_sign_in(client: AsyncClient) -> None:
    assert (await client.post(MAKE)).status_code == 401


# --- using it ---------------------------------------------------------------------------------


async def test_the_other_phone_opens_the_same_account(
    client: AsyncClient, other_phone: AsyncClient, db_session: AsyncSession
) -> None:
    headers, user_id = await _guest(client)
    code = await _code(client, headers)

    response = await other_phone.post(
        REDEEM,
        json={"code": code.lower().replace("-", " ")},
        headers={"X-Lock-In-Platform": "android"},
    )

    assert response.status_code == 200, response.text
    pair = response.json()
    assert pair["deletion_cancelled"] is False
    there = {"Authorization": f"Bearer {pair['access_token']}"}
    assert (await other_phone.get(ME, headers=there)).json()["id"] == str(user_id)
    # The first device keeps its own sign-in, like signing in on a second phone.
    assert (await client.get(ME, headers=headers)).json()["id"] == str(user_id)
    moved = await db_session.scalar(select(Event).where(Event.name == EventName.ACCOUNT_MOVED))
    assert moved is not None and moved.user_id == user_id and moved.props == {"platform": "android"}
    assert await redis_client.keys("move:*") == []  # nothing left behind


async def test_a_code_works_once(client: AsyncClient, other_phone: AsyncClient) -> None:
    headers, _ = await _guest(client)
    code = await _code(client, headers)
    assert (await other_phone.post(REDEEM, json={"code": code})).status_code == 200

    again = await other_phone.post(REDEEM, json={"code": code})

    assert again.status_code == 400
    assert again.json()["code"] == "invalid_move_code"


async def test_a_new_code_replaces_the_last(client: AsyncClient, other_phone: AsyncClient) -> None:
    headers, _ = await _guest(client)
    first = await _code(client, headers)
    second = await _code(client, headers)

    assert (await other_phone.post(REDEEM, json={"code": first})).status_code == 400
    assert (await other_phone.post(REDEEM, json={"code": second})).status_code == 200


async def test_an_expired_code_doesnt_work(client: AsyncClient, other_phone: AsyncClient) -> None:
    headers, _ = await _guest(client)
    code = await _code(client, headers)
    await redis_client.delete(f"move:code:{move._hash(code.replace('-', ''))}")  # Redis forgot it

    assert (await other_phone.post(REDEEM, json={"code": code})).status_code == 400


@pytest.mark.parametrize("typed", ["abc", "IIII-IIII", "K7QF-3MXA-EXTRA", "!!!!!!!!"])
async def test_things_that_cant_be_codes_are_refused(other_phone: AsyncClient, typed: str) -> None:
    response = await other_phone.post(REDEEM, json={"code": typed})
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_move_code"


async def test_an_empty_code_is_a_validation_error(other_phone: AsyncClient) -> None:
    assert (await other_phone.post(REDEEM, json={"code": ""})).status_code == 422


async def test_a_deleted_account_cant_be_moved_to(
    client: AsyncClient, other_phone: AsyncClient
) -> None:
    headers, _ = await _guest(client)
    code = await _code(client, headers)
    assert (await client.delete(ME, headers=headers)).is_success  # a guest: gone now

    response = await other_phone.post(REDEEM, json={"code": code})

    assert response.status_code == 400
    assert await redis_client.keys("move:code:*") == []  # used up all the same


# --- limits and outages -------------------------------------------------------------------


async def test_codes_per_account_are_limited(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "move_codes_per_hour", 2)
    monkeypatch.setattr(rate_limit, "clock", lambda: 29_000_000 * 3600.0 + 60)
    headers, _ = await _guest(client)
    assert (await client.post(MAKE, headers=headers)).status_code == 200
    assert (await client.post(MAKE, headers=headers)).status_code == 200

    response = await client.post(MAKE, headers=headers)

    assert response.status_code == 429
    assert "Retry-After" in response.headers


async def test_guessing_is_rate_limited_per_ip(
    other_phone: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "auth_rate_limit_per_minute", 3)
    monkeypatch.setattr(rate_limit, "clock", lambda: 29_000_000 * 60.0 + 30)
    codes = [move.shown(move.new_code()) for _ in range(4)]

    answers = [(await other_phone.post(REDEEM, json={"code": c})).status_code for c in codes]

    assert answers == [400, 400, 400, 429]


async def test_without_redis_moving_is_unavailable(
    client: AsyncClient, other_phone: AsyncClient
) -> None:
    headers, _ = await _guest(client)
    unreachable = Redis.from_url("redis://localhost:1/0", socket_connect_timeout=0.2)
    app.dependency_overrides[get_redis] = lambda: unreachable
    try:
        made = await client.post(MAKE, headers=headers)
        used = await other_phone.post(REDEEM, json={"code": "K7QF-3MXA"})
    finally:
        app.dependency_overrides.pop(get_redis, None)
        await unreachable.aclose()

    assert (made.status_code, made.json()["code"]) == (503, "move_unavailable")
    assert (used.status_code, used.json()["code"]) == (503, "move_unavailable")


# --- which app new people start in ------------------------------------------------------------


@pytest.mark.parametrize(
    ("sent", "kept"), [("web", "web"), ("iOS", "ios"), ("toaster", None), (None, None)]
)
async def test_a_new_guest_s_platform_is_recorded(
    client: AsyncClient, db_session: AsyncSession, sent: str | None, kept: str | None
) -> None:
    await _guest(client, sent)

    signed_up = await db_session.scalar(select(Event).where(Event.name == EventName.SIGNED_UP))

    assert signed_up is not None
    expected: dict[str, object] = {"method": "guest"}
    if kept:
        expected["platform"] = kept
    assert signed_up.props == expected
