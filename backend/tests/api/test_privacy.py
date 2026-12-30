"""The privacy policy, terms and "delete my account" pages, and deleting with Google without the
app (ADR 0052)."""

import re
from collections.abc import Callable
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.identity import hash_nonce
from lock_in_mode_api.models import Base, User
from lock_in_mode_api.web import site

type MakeIdToken = Callable[..., str]

DELETE = "/api/v1/auth/google/delete-account"
NONCE = "made-by-the-page"


async def _sign_in(client: AsyncClient, token: str) -> dict[str, str]:
    response = await client.post("/api/v1/auth/google", json={"id_token": token})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _delete(client: AsyncClient, token: str, nonce: str = NONCE) -> Response:
    return await client.post(DELETE, json={"id_token": token, "nonce": nonce})


# --- deleting with Google, without the app ---------------------------------------------


async def test_google_says_whose_account_and_it_closes_like_in_the_app(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    mine = await _sign_in(client, google_id_token("me"))
    other = await _sign_in(client, google_id_token("someone-else"))

    response = await _delete(client, google_id_token("me", nonce=hash_nonce(NONCE)))

    assert response.status_code == 202
    now = await db_session.scalar(select(func.now()))
    assert now is not None
    assert datetime.fromisoformat(response.json()["delete_after"]) == now + timedelta(days=30)
    assert (await client.get("/api/v1/me", headers=mine)).status_code == 401
    assert (await client.get("/api/v1/me", headers=other)).status_code == 200


async def test_a_sign_in_token_cannot_delete_the_account(
    client: AsyncClient, google_id_token: MakeIdToken
) -> None:
    mine = await _sign_in(client, google_id_token("me"))

    no_nonce = await _delete(client, google_id_token("me"))
    other_nonce = await _delete(client, google_id_token("me", nonce=hash_nonce("another visit")))

    assert no_nonce.status_code == other_nonce.status_code == 401
    assert no_nonce.json()["code"] == "invalid_id_token"
    assert (await client.get("/api/v1/me", headers=mine)).status_code == 200


async def test_no_account_is_404_and_none_is_created(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    response = await _delete(client, google_id_token("stranger", nonce=hash_nonce(NONCE)))

    assert response.status_code == 404
    assert response.json()["code"] == "account_not_found"
    assert await db_session.scalar(select(func.count()).select_from(User)) == 0


async def test_asking_twice_keeps_the_first_date(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    await _sign_in(client, google_id_token("me"))
    token = google_id_token("me", nonce=hash_nonce(NONCE))
    await _delete(client, token)
    soon = await db_session.scalar(
        update(User)
        .values(delete_after=func.now() + timedelta(days=3))
        .returning(User.delete_after)
    )
    assert soon is not None

    again = await _delete(client, token)

    assert again.status_code == 202
    assert datetime.fromisoformat(again.json()["delete_after"]) == soon


async def test_signing_in_still_cancels(client: AsyncClient, google_id_token: MakeIdToken) -> None:
    await _sign_in(client, google_id_token("me"))
    await _delete(client, google_id_token("me", nonce=hash_nonce(NONCE)))

    back = await client.post("/api/v1/auth/google", json={"id_token": google_id_token("me")})

    assert back.json()["deletion_cancelled"] is True


# --- the pages ---------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/privacy", "/terms", "/delete-account"])
async def test_the_pages_are_public_locked_down_and_complete(
    client: AsyncClient, path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "contact_email", "hello@lock.test")

    response = await client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "unsafe-inline" not in response.headers["content-security-policy"]
    assert "Lock In Mode" in response.text  # the name on Google Play
    assert "mailto:hello@lock.test" in response.text
    assert "$" not in response.text
    assert "<script>" not in response.text and " style=" not in response.text
    for file in re.findall(r'"/static/([^"?]+)', response.text):
        assert (site.STATIC_DIR / file).is_file()


async def test_the_policy_says_what_google_play_asks_for(client: AsyncClient) -> None:
    page = (await client.get("/privacy")).text

    assert "<h1>Privacy policy</h1>" in page
    assert site.PRIVACY_UPDATED in page
    for company in ("Vercel", "Supabase", "Upstash", "GitHub", "Google", "RevenueCat"):
        assert f"<strong>{company}</strong>" in page
    assert 'href="/delete-account"' in page
    assert "erased after 30 days" in page
    assert "about 365 days after you last used the app" in page


async def test_the_policy_tells_the_truth_about_ads(client: AsyncClient) -> None:
    """ADR 0062: what Google gets, what it never gets, and the ways to say no."""
    page = (await client.get("/privacy")).text

    assert "No ads" not in page
    for said in (
        "<strong>Google AdMob</strong>",
        "advertising ID",
        "Never while you train.",
        "What we never give Google for ads:",
        "Google does see that you use this app.",
        "Settings &rarr; Personalized ads",
        "Settings &rarr; Ad privacy choices",
    ):
        assert said in page


async def test_the_terms_say_what_people_must_know_before_they_pay_or_train(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "pro_trial_days", 9)
    page = (await client.get("/terms")).text

    assert "<h1>Terms of service</h1>" in page
    assert f"Last updated {site.TERMS_UPDATED}" in page
    for said in (
        "This is not medical advice.",
        "Stop at once",
        "at least 13",
        "It renews by itself.",
        "9 days on the yearly plan",
        "Payments &amp; subscriptions",
        "ask for a refund there",
        "The law of Pakistan",
    ):
        assert said in page
    assert 'href="/privacy"' in page


async def test_the_delete_page_offers_a_way_without_the_app(client: AsyncClient) -> None:
    page = (await client.get("/delete-account")).text

    assert 'id="ask-google"' in page
    assert "subject=Delete%20my%20account" in page
    assert "erased after 30 days" in page
    assert "What is deleted" in page


@pytest.mark.parametrize("path", ["/privacy", "/terms", "/delete-account"])
async def test_they_all_say_that_deleting_doesnt_cancel_pro(client: AsyncClient, path: str) -> None:
    """Google keeps charging someone who only deletes the account (ADR 0054)."""
    assert "doesn&rsquo;t cancel" in (await client.get(path)).text


@pytest.mark.parametrize("path", ["/", "/privacy", "/terms", "/delete-account"])
async def test_every_page_links_all_three(client: AsyncClient, path: str) -> None:
    footer = (await client.get(path)).text.split('<footer class="foot">')[1]
    for page in ("/privacy", "/terms", "/delete-account"):
        assert f'href="{page}"' in footer


def test_a_new_table_means_reading_the_policy_again() -> None:
    """Fails when a table is added: does web/privacy.html still tell the whole truth?
    If yes (or once it does, with PRIVACY_UPDATED changed), add the table here."""
    covered = {
        "users", "profiles", "refresh_tokens", "account_deletion_reasons",  # account, answers
        "plans", "planned_workouts", "planned_exercises",  # training
        "exercises", "exercise_alternatives",  # our library: nobody's data
        "workout_sessions", "set_logs", "movement_rungs", "exercise_targets",
        "interval_steps", "swapped_out_exercises", "comebacks", "skill_tracks",
        "xp_events", "pro_passes", "events",  # progress, Pro, usage data
        "waitlist_signups", "waitlist_visits",  # the website
    }  # fmt: skip
    assert set(Base.metadata.tables) == covered
