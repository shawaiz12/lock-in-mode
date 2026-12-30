"""Ads for free accounts (ADR 0062): the switch, who gets which ad, one more changed workout
for a video watched by choice, and /app-ads.txt."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.models import Event, PlannedWorkout
from lock_in_mode_api.models.enums import EventName
from lock_in_mode_api.seed.loader import load_exercises
from lock_in_mode_api.seed.schema import load_library
from lock_in_mode_api.services.ads import TEST_UNITS
from lock_in_mode_api.services.customizing import month_of
from tests.api.test_account_deletion import _train
from tests.api.test_customizing import _edit, _log, _may, _start
from tests.api.test_tracks import _make_pro
from tests.api.test_workout_edit import _guest, _next, _url, _workout

ADS = "/api/v1/me/ads"
OURS = "ca-app-pub-" + "1" * 16

type Headers = dict[str, str]
type Json = dict[str, Any]


@pytest.fixture
async def guest(client: AsyncClient, db_session: AsyncSession) -> Headers:
    await load_exercises(db_session, load_library())
    headers = await _guest(client)
    await _train(client, headers)
    return headers


@pytest.fixture
def test_ads(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ads_mode", "test")


async def _four(client: AsyncClient, headers: Headers) -> list[Json]:
    """The first four workouts still to do, in full."""
    plan = (await client.get("/api/v1/plans/current", headers=headers)).json()
    ids = [w["id"] for w in plan["workouts"] if w["status"] == "pending"]
    return [await _workout(client, headers, workout_id) for workout_id in ids[:4]]


async def _watched(client: AsyncClient, headers: Headers, workout: Json) -> Response:
    url = f"/api/v1/workouts/{workout['id']}/watched-video"
    return await client.post(url, headers=headers)


# --- the switch ------------------------------------------------------------------------------


async def test_off_until_it_is_switched_on(client: AsyncClient, guest: Headers) -> None:
    assert (await client.get(ADS)).status_code == 401
    assert (await client.get(ADS, headers=guest)).json() == {"running": False, "units": None}


@pytest.mark.usefixtures("test_ads")
async def test_test_mode_hands_out_googles_test_ads(client: AsyncClient, guest: Headers) -> None:
    read = (await client.get(ADS, headers=guest)).json()
    assert read == {"running": True, "units": TEST_UNITS.model_dump()}
    assert all("-3940256099942544/" in unit for unit in read["units"].values())


async def test_real_mode_hands_out_the_units_that_are_set(
    client: AsyncClient, guest: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ads_mode", "real")
    assert (await client.get(ADS, headers=guest)).json() == {"running": False, "units": None}
    for name in ("full_screen", "card", "video"):
        with monkeypatch.context() as only:
            only.setattr(settings, f"admob_{name}_unit", f"{OURS}/{'2' * 10}")
            read = (await client.get(ADS, headers=guest)).json()
            assert read["running"] is True
            assert {k: v for k, v in read["units"].items() if v} == {name: f"{OURS}/{'2' * 10}"}


@pytest.mark.usefixtures("test_ads")
async def test_pro_gets_no_ads(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    await _make_pro(client, db_session, guest)
    assert (await client.get(ADS, headers=guest)).json() == {"running": True, "units": None}


# --- one more changed workout for a video -----------------------------------------------------


@pytest.mark.usefixtures("test_ads")
async def test_a_video_opens_one_more_workout_twice_a_month(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    first, second, third, fourth = await _four(client, guest)
    assert (await _edit(client, guest, first)).status_code == 200
    may = await _may(client, guest)
    assert (may["free_used"], may["videos_left"]) == (True, 2)
    assert (await _edit(client, guest, second)).status_code == 409

    opened = await _watched(client, guest, second)
    assert opened.status_code == 200, opened.text
    assert opened.json()["videos_left"] == 1
    assert set(opened.json()["workout_ids"]) == {first["id"], second["id"]}
    # Sent twice (a bad connection): still one video.
    assert (await _watched(client, guest, second)).json() == opened.json()
    # As often as they like, in that workout only.
    for _ in range(2):
        assert (
            await _edit(client, guest, await _workout(client, guest, second["id"]))
        ).status_code == 200
    assert (await _edit(client, guest, third)).status_code == 409

    assert (await _watched(client, guest, third)).json()["videos_left"] == 0
    refused = await _watched(client, guest, fourth)
    assert (refused.status_code, refused.json()["code"]) == (409, "no_video_left")
    assert (await _edit(client, guest, fourth)).status_code == 409
    seen = await db_session.scalars(select(Event).where(Event.name == EventName.VIDEO_WATCHED))
    assert len(list(seen)) == 2

    # Next month (the stamps move back instead: the database's clock stands still here).
    since, _ = month_of(datetime.now(UTC), ZoneInfo("UTC"))
    before = since - timedelta(seconds=1)
    ids = [uuid.UUID(w["id"]) for w in (first, second, third)]
    await db_session.execute(
        update(PlannedWorkout).where(PlannedWorkout.id == ids[0]).values(free_change_at=before)
    )
    await db_session.execute(
        update(PlannedWorkout).where(PlannedWorkout.id.in_(ids[1:])).values(ad_change_at=before)
    )
    await db_session.commit()
    may = await _may(client, guest)
    assert (may["free_used"], may["videos_left"]) == (False, 2)
    # Also when that workout had last month's free change as well.
    await db_session.execute(
        update(PlannedWorkout).where(PlannedWorkout.id == ids[1]).values(free_change_at=before)
    )
    await db_session.commit()
    assert (await _may(client, guest))["free_used"] is False
    # A workout a video opened stays open, and doesn't take the new month's free change.
    assert (
        await _edit(client, guest, await _workout(client, guest, second["id"]))
    ).status_code == 200
    assert (await _may(client, guest))["free_used"] is False


@pytest.mark.usefixtures("test_ads")
async def test_a_video_isnt_spent_when_the_free_change_is_still_there(
    client: AsyncClient, guest: Headers
) -> None:
    workout = await _next(client, guest)
    read = (await _watched(client, guest, workout)).json()
    assert (read["workout_ids"], read["free_used"], read["videos_left"]) == ([], False, 2)


@pytest.mark.usefixtures("test_ads")
async def test_undoing_keeps_the_workout_a_video_opened(
    client: AsyncClient, guest: Headers
) -> None:
    first, second, *_ = await _four(client, guest)
    assert (await _edit(client, guest, first)).status_code == 200
    await _watched(client, guest, second)
    assert (await _edit(client, guest, second)).status_code == 200
    assert (await client.delete(_url(second), headers=guest)).status_code == 200
    may = await _may(client, guest)
    assert (set(may["workout_ids"]), may["videos_left"]) == ({first["id"], second["id"]}, 1)


@pytest.mark.usefixtures("test_ads")
async def test_an_extra_set_in_an_opened_workout_takes_nothing(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    workout, second, *_ = await _four(client, guest)
    assert (await _edit(client, guest, second)).status_code == 200
    await _watched(client, guest, workout)
    session = await _start(client, guest, workout)
    row = workout["main"][0]
    for n in range(1, row["sets"] + 2):
        await _log(client, guest, session, row, n)
    db_session.expire_all()
    stamped = await db_session.scalar(
        select(PlannedWorkout.free_change_at).where(PlannedWorkout.id == uuid.UUID(workout["id"]))
    )
    assert stamped is None


async def test_no_videos_while_they_are_off(
    client: AsyncClient, guest: Headers, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second, *_ = await _four(client, guest)
    assert (await _edit(client, guest, first)).status_code == 200
    # Ads are off, or on without a video unit.
    for mode in ("off", "real"):
        monkeypatch.setattr(settings, "ads_mode", mode)
        monkeypatch.setattr(settings, "admob_card_unit", f"{OURS}/{'2' * 10}")
        assert (await _may(client, guest))["videos_left"] == 0
        assert (await _watched(client, guest, second)).json()["code"] == "no_video_left"


@pytest.mark.usefixtures("test_ads")
async def test_only_for_my_own_workout(client: AsyncClient, guest: Headers) -> None:
    other = await _guest(client)
    await _train(client, other)
    theirs = await _next(client, other)
    assert (await _watched(client, guest, theirs)).status_code == 404
    mine, *_ = await _four(client, guest)
    assert (await _edit(client, guest, mine)).status_code == 200
    assert (await _may(client, other))["free_used"] is False


# --- /app-ads.txt ------------------------------------------------------------------------------


async def test_app_ads_names_us_once_a_unit_is_set(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert (await client.get("/app-ads.txt")).status_code == 404
    monkeypatch.setattr(settings, "admob_video_unit", f"{OURS}/{'2' * 10}")
    found = await client.get("/app-ads.txt")
    assert found.headers["content-type"].startswith("text/plain")
    assert found.text == f"google.com, pub-{'1' * 16}, DIRECT, f08c47fec0942fa0\n"
