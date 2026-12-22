"""Lifetime totals through the API (ADR 0053)."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import WorkoutSession
from lock_in_mode_api.services.totals import moment
from tests.api.test_week import (
    Headers,
    _finish,
    _library,
    _main,
    _start,
    _tick,
    _train,
    guest,
)

__all__ = ["_library", "guest"]  # fixtures shared with the week's tests

TOTALS = "/api/v1/me/totals"


async def _totals(client: AsyncClient, headers: Headers) -> tuple[int, int, int]:
    response = await client.get(TOTALS, headers=headers)
    assert response.status_code == 200
    body = response.json()
    return body["workouts"], body["sets"], body["weeks_kept"]


async def test_zero_at_first_and_only_finished_training_counts(
    client: AsyncClient, guest: Headers
) -> None:
    assert await _totals(client, guest) == (0, 0, 0)

    workout, session_id = await _start(client, guest)
    await _tick(client, guest, session_id, _main(workout))
    assert await _totals(client, guest) == (0, 0, 0)  # still open: a set can be unticked

    done = await _finish(client, guest, session_id)
    assert await _totals(client, guest) == (1, 1, 0)
    assert done["lifetime"] == {"workout_number": 1, "milestone": False}


async def test_a_finish_with_nothing_ticked_is_not_a_workout(
    client: AsyncClient, guest: Headers
) -> None:
    _, session_id = await _start(client, guest)
    done = await _finish(client, guest, session_id)
    assert done["lifetime"] is None
    assert await _totals(client, guest) == (0, 0, 0)


async def test_weeks_kept_count_in_total_not_in_a_row(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    ids = [(await _train(client, guest))["id"] for _ in range(4)]
    # Two of them five weeks ago: a long gap broke the streak, but both weeks still count.
    await db_session.execute(
        update(WorkoutSession)
        .where(WorkoutSession.id.in_(ids[:2]))
        .values(
            started_at=WorkoutSession.started_at - timedelta(weeks=5),
            finished_at=WorkoutSession.finished_at - timedelta(weeks=5),
        )
    )
    assert await _totals(client, guest) == (4, 4, 2)


async def test_the_count_is_mine_alone(client: AsyncClient, guest: Headers) -> None:
    await _train(client, guest)
    other = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert await _totals(client, headers) == (0, 0, 0)


async def test_a_workout_synced_late_keeps_its_own_place(
    client: AsyncClient, db_session: AsyncSession, guest: Headers
) -> None:
    results = [await _train(client, guest) for _ in range(2)]
    # In a test the database clock stands still: spread them out by hand.
    for i, result in enumerate(results):
        await db_session.execute(
            update(WorkoutSession)
            .where(WorkoutSession.id == result["id"])
            .values(
                started_at=WorkoutSession.started_at + timedelta(days=i - 5),
                finished_at=WorkoutSession.finished_at + timedelta(days=i - 5),
            )
        )
    rows = (
        await db_session.execute(
            select(WorkoutSession.user_id, WorkoutSession.finished_at).order_by(
                WorkoutSession.finished_at
            )
        )
    ).all()
    first = await moment(db_session, rows[0].user_id, rows[0].finished_at)
    second = await moment(db_session, rows[1].user_id, rows[1].finished_at)
    assert first is not None and second is not None
    assert (first.workout_number, second.workout_number) == (1, 2)


async def test_sign_in_needed(client: AsyncClient) -> None:
    assert (await client.get(TOTALS)).status_code == 401
