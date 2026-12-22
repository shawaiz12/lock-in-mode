"""Buying Lock In Pro (ADR 0054): RevenueCat's answers become passes, whoever asks and
however often; the webhook; renewals nobody told us about; founding members."""

import json
import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from httpx import AsyncClient
from pydantic import SecretStr
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.api.deps import get_store
from lock_in_mode_api.core.config import settings
from lock_in_mode_api.core.revenuecat import RevenueCat, StoreUnavailableError
from lock_in_mode_api.main import app
from lock_in_mode_api.models import Event, ProPass, User, WaitlistSignup
from lock_in_mode_api.models.enums import EventName, ProPlan, ProSource
from lock_in_mode_api.services import founding, pro
from lock_in_mode_api.services import store as store_service

ME = "/api/v1/me"
PRO = "/api/v1/me/pro"
REFRESH = "/api/v1/me/pro/refresh"
HOOK = "/api/v1/webhooks/revenuecat"
HOOK_AUTH = "a-long-webhook-password-for-tests"

type Headers = dict[str, str]
type Json = dict[str, Any]
type MakeIdToken = Callable[..., str]

NOW = datetime.now(UTC).replace(microsecond=0)
DAY = timedelta(days=1)


def _iso(moment: datetime | None) -> str | None:
    return None if moment is None else moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def bought(
    start: datetime = NOW,
    end: datetime = NOW + 365 * DAY,
    *,
    plan: str | None = "yearly",
    kind: str = "normal",
    grace: datetime | None = None,
    cancelled: bool = False,
    failed: bool = False,
    refunded: datetime | None = None,
    sandbox: bool = False,
) -> Json:
    """One entry of RevenueCat's `subscriptions`, with its real field names."""
    return {
        "auto_resume_date": None,
        "billing_issues_detected_at": _iso(NOW) if failed else None,
        "expires_date": _iso(end),
        "grace_period_expires_date": _iso(grace),
        "is_sandbox": sandbox,
        "original_purchase_date": _iso(start),
        "ownership_type": "PURCHASED",
        "period_type": kind,
        "product_plan_identifier": plan,
        "purchase_date": _iso(start),
        "refunded_at": _iso(refunded),
        "store": "play_store",
        "unsubscribe_detected_at": _iso(NOW) if cancelled else None,
    }


class FakeStore:
    """Answers in RevenueCat's place, over the real client."""

    def __init__(self) -> None:
        self.has: dict[uuid.UUID, dict[str, Json]] = {}
        self.at = NOW
        self.broken: int | None = None
        self.asked: list[uuid.UUID] = []
        self.keys: set[str] = set()

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.keys.add(request.headers["Authorization"])
        user_id = uuid.UUID(request.url.path.removeprefix("/v1/subscribers/"))
        self.asked.append(user_id)
        if self.broken is not None:
            return httpx.Response(self.broken, json={"message": "no"})
        body = {
            "request_date": _iso(self.at),
            "request_date_ms": int(self.at.timestamp() * 1000),
            "subscriber": {
                "entitlements": {},
                "original_app_user_id": str(user_id),
                "subscriptions": self.has.get(user_id, {}),
            },
        }
        return httpx.Response(200, content=json.dumps(body))

    def client(self) -> RevenueCat:
        return RevenueCat("sk_test", transport=httpx.MockTransport(self.answer))


@pytest.fixture
def store(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeStore]:
    fake = FakeStore()
    app.dependency_overrides[get_store] = fake.client
    monkeypatch.setattr(settings, "revenuecat_webhook_auth", SecretStr(HOOK_AUTH))
    yield fake


async def _guest(client: AsyncClient) -> tuple[Headers, uuid.UUID]:
    response = await client.post("/api/v1/auth/guest")
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    me = await client.get(ME, headers=headers)
    return headers, uuid.UUID(me.json()["id"])


async def _refresh(client: AsyncClient, headers: Headers) -> Json:
    response = await client.post(REFRESH, headers=headers)
    assert response.status_code == 200, response.text
    return dict(response.json())


async def _hook(client: AsyncClient, *, auth: str | None = HOOK_AUTH, **event: Any) -> Any:
    headers = {} if auth is None else {"Authorization": auth}
    body = {"api_version": "1.0", "event": {"id": "e1", "type": "RENEWAL", **event}}
    return await client.post(HOOK, json=body, headers=headers)


async def _passes(db: AsyncSession) -> list[ProPass]:
    db.expire_all()
    return list(await db.scalars(select(ProPass).order_by(ProPass.starts_at)))


# --- the app bought something ---------------------------------------------------------


async def test_a_trial_makes_a_guest_pro_until_the_first_charge(
    client: AsyncClient, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    ends = NOW + 14 * DAY
    store.has[user_id] = {"lock_in_pro": bought(end=ends, kind="trial")}

    body = await _refresh(client, headers)

    assert (body["pro"], body["source"]) == (True, "trial")
    assert body["subscription"] == {
        "plan": "yearly",
        "source": "trial",
        "ends_at": _iso(ends),
        "renews": True,
        "payment_failed": False,
    }
    assert [p["trial_days"] for p in body["plans"]] == [0, 0]  # a trial is once
    assert (await client.get(PRO, headers=headers)).json() == body
    assert store.keys == {"Bearer sk_test"}


async def test_saying_you_bought_it_isnt_enough(client: AsyncClient, store: FakeStore) -> None:
    headers, _ = await _guest(client)
    assert (await _refresh(client, headers))["pro"] is False


async def test_asking_twice_changes_nothing(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought()}
    first = await _refresh(client, headers)
    assert await _refresh(client, headers) == first
    assert len(await _passes(db_session)) == 1


async def test_each_period_is_its_own_row(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    trial_ends = NOW + 14 * DAY
    store.has[user_id] = {"lock_in_pro": bought(end=trial_ends, kind="trial")}
    await _refresh(client, headers)
    store.at = trial_ends
    store.has[user_id] = {"lock_in_pro": bought(trial_ends, trial_ends + 365 * DAY)}
    await _refresh(client, headers)

    trial, paid = await _passes(db_session)
    assert (trial.source, trial.ends_at) == (ProSource.TRIAL, trial_ends)
    assert (paid.source, paid.starts_at) == (ProSource.STORE, trial_ends)


async def test_the_first_trial_and_payment_are_counted_once(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    for start, kind in [(-60, "trial"), (-30, "normal"), (0, "normal")]:  # trial, paid, renewed
        store.has[user_id] = {
            "lock_in_pro": bought(NOW + start * DAY, NOW + (start + 30) * DAY, kind=kind)
        }
        await _refresh(client, headers)
        await _refresh(client, headers)
    found = await db_session.scalars(
        select(Event.props).where(Event.name == EventName.PRO_STARTED).order_by(Event.id)
    )
    kinds = sorted(props["source"] for props in found)
    assert kinds == ["store", "trial"]


async def test_cancelled_still_runs_to_the_end_of_what_was_paid(
    client: AsyncClient, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(cancelled=True)}
    body = await _refresh(client, headers)
    assert body["pro"] is True
    assert body["subscription"]["renews"] is False


async def test_a_failed_card_keeps_pro_while_google_retries(
    client: AsyncClient, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    grace = NOW + 5 * DAY
    store.has[user_id] = {
        "lock_in_pro": bought(NOW - 30 * DAY, NOW - DAY, plan="monthly", grace=grace, failed=True)
    }
    body = await _refresh(client, headers)
    assert body["pro"] is True
    assert body["subscription"]["payment_failed"] is True
    assert body["subscription"]["ends_at"] == _iso(grace)


async def test_a_refund_ends_it(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    start = NOW - 2 * DAY
    store.has[user_id] = {"lock_in_pro": bought(start)}
    assert (await _refresh(client, headers))["pro"] is True
    store.has[user_id] = {"lock_in_pro": bought(start, refunded=NOW - DAY)}
    assert (await _refresh(client, headers))["pro"] is False
    # Refunded the very moment it was bought: still a real row, over at once.
    store.has[user_id] = {"lock_in_pro": bought(start, refunded=start)}
    assert (await _refresh(client, headers))["pro"] is False
    (only,) = await _passes(db_session)
    assert only.ends_at == start + timedelta(seconds=1)
    assert only.renews is False


async def test_monthly_to_yearly_ends_the_monthly_one(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(NOW - DAY, NOW + 29 * DAY, plan="monthly")}
    await _refresh(client, headers)
    store.has[user_id] = {"lock_in_pro": bought()}
    body = await _refresh(client, headers)
    assert body["subscription"]["plan"] == "yearly"
    monthly, _ = await _passes(db_session)
    assert (monthly.store_product, monthly.ends_at) == ("lock_in_pro:monthly", NOW)


async def test_older_news_never_overwrites_newer(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(cancelled=True)}
    await _refresh(client, headers)

    store.at = NOW - timedelta(minutes=1)  # an answer that was slow to arrive
    store.has[user_id] = {"lock_in_pro": bought()}
    assert (await _refresh(client, headers))["subscription"]["renews"] is False
    store.has[user_id] = {}
    assert (await _refresh(client, headers))["pro"] is True


async def test_a_promo_and_a_subscription_side_by_side(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    await pro.grant_promo(db_session, user_id, None)
    store.has[user_id] = {"lock_in_pro": bought()}
    body = await _refresh(client, headers)
    assert (body["source"], body["ends_at"]) == ("promo", None)
    assert body["subscription"]["plan"] == "yearly"  # they can still see and manage it

    store.has[user_id] = {}  # the store ends its own, never a promo
    body = await _refresh(client, headers)
    assert (body["pro"], body["subscription"]) == (True, None)


async def test_test_purchases_count_only_while_testing(
    client: AsyncClient, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(sandbox=True)}
    assert (await _refresh(client, headers))["pro"] is False
    monkeypatch.setattr(settings, "revenuecat_sandbox", True)
    assert (await _refresh(client, headers))["pro"] is True
    monkeypatch.setattr(settings, "revenuecat_sandbox", False)  # launch day
    assert (await _refresh(client, headers))["pro"] is False


@pytest.mark.parametrize(
    ("product", "plan", "expected"),
    [
        ("lock_in_pro", "yearly", ProPlan.YEARLY),
        ("lock_in_pro", "monthly", ProPlan.MONTHLY),
        ("lock_in_pro:monthly", None, ProPlan.MONTHLY),
        ("lock_in_pro_yearly", None, ProPlan.YEARLY),  # Test Store, later the App Store
        ("lock_in_pro", None, None),
        ("lock_in_pro", "weekly", None),
        ("something_else", "yearly", None),
        ("rc_promo_pro_monthly", None, None),
    ],
)
def test_which_products_are_ours(product: str, plan: str | None, expected: ProPlan | None) -> None:
    assert store_service.plan_of(product, plan) is expected


async def test_a_product_we_dont_know_gives_nothing(client: AsyncClient, store: FakeStore) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"tip_jar": bought(plan=None)}
    assert (await _refresh(client, headers))["pro"] is False


async def test_the_store_down_changes_nothing_and_says_so(
    client: AsyncClient, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought()}
    await _refresh(client, headers)
    store.broken = 500
    response = await client.post(REFRESH, headers=headers)
    assert (response.status_code, response.json()["code"]) == (503, "store_unavailable")
    assert (await client.get(PRO, headers=headers)).json()["pro"] is True


async def test_an_answer_we_dont_understand_is_unavailable() -> None:
    def odd(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"subscriber": "?"})

    with pytest.raises(StoreUnavailableError):
        await RevenueCat("sk", transport=httpx.MockTransport(odd)).customer(uuid.uuid4())


async def test_no_key_on_the_server_means_no_refresh(client: AsyncClient) -> None:
    headers, _ = await _guest(client)
    response = await client.post(REFRESH, headers=headers)
    assert (response.status_code, response.json()["code"]) == (503, "store_unavailable")
    assert (await client.post(REFRESH)).status_code == 401


async def test_someone_erased_meanwhile_is_nobody(
    db_session: AsyncSession, store: FakeStore
) -> None:
    gone = uuid.uuid4()
    store.has[gone] = {"lock_in_pro": bought()}
    await store_service.sync(db_session, store.client(), gone)
    assert await _passes(db_session) == []


# --- opening the shop -----------------------------------------------------------------


async def test_the_app_gets_the_key_only_while_buying_is_open(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, _ = await _guest(client)
    monkeypatch.setattr(settings, "revenuecat_public_key", "goog_public")
    monkeypatch.setattr(settings, "revenuecat_secret_key", SecretStr("sk_secret"))
    body = (await client.get(PRO, headers=headers)).json()
    assert (body["buying_open"], body["store_key"]) == (False, None)

    monkeypatch.setattr(settings, "pro_buying_open", True)
    response = await client.get(PRO, headers=headers)
    assert (response.json()["buying_open"], response.json()["store_key"]) == (True, "goog_public")
    assert "sk_secret" not in response.text


# --- the webhook ----------------------------------------------------------------------


async def test_the_webhook_only_makes_us_look(client: AsyncClient, store: FakeStore) -> None:
    headers, user_id = await _guest(client)
    # It claims a purchase that RevenueCat, when asked, knows nothing about.
    response = await _hook(client, type="INITIAL_PURCHASE", app_user_id=str(user_id))
    assert (response.status_code, response.json()) == (200, {"checked": 1})
    assert (await client.get(PRO, headers=headers)).json()["pro"] is False

    store.has[user_id] = {"lock_in_pro": bought()}
    await _hook(client, app_user_id=str(user_id))
    assert (await client.get(PRO, headers=headers)).json()["pro"] is True


@pytest.mark.parametrize("auth", [None, "", "wrong", HOOK_AUTH + "x", f"Bearer {HOOK_AUTH}"])
async def test_a_stranger_is_refused_and_nobody_is_looked_up(
    client: AsyncClient, store: FakeStore, auth: str | None
) -> None:
    _, user_id = await _guest(client)
    response = await _hook(client, auth=auth, app_user_id=str(user_id))
    assert (response.status_code, response.json()["code"]) == (401, "invalid_webhook")
    assert store.asked == []


async def test_without_a_password_set_nobody_gets_in(
    client: AsyncClient, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "revenuecat_webhook_auth", None)
    assert (await _hook(client, auth="")).status_code == 401


async def test_restoring_on_another_account_moves_it(client: AsyncClient, store: FakeStore) -> None:
    old, old_id = await _guest(client)
    new, new_id = await _guest(client)
    store.has[old_id] = {"lock_in_pro": bought()}
    await _refresh(client, old)

    store.has = {new_id: {"lock_in_pro": bought()}}
    await _hook(
        client, type="TRANSFER", transferred_from=[str(old_id)], transferred_to=[str(new_id)]
    )

    assert (await client.get(PRO, headers=old)).json()["pro"] is False
    assert (await client.get(PRO, headers=new)).json()["pro"] is True


async def test_people_we_dont_know_are_fine(client: AsyncClient, store: FakeStore) -> None:
    response = await _hook(
        client, app_user_id="$RCAnonymousID:1", aliases=[str(uuid.uuid4())], type="TEST"
    )
    assert (response.status_code, response.json()) == (200, {"checked": 0})
    assert store.asked == []


async def test_the_store_down_asks_for_it_again(client: AsyncClient, store: FakeStore) -> None:
    _, user_id = await _guest(client)
    store.broken = 503
    assert (await _hook(client, app_user_id=str(user_id))).status_code == 503


# --- a renewal nobody told us about ------------------------------------------------------


async def _expired(db: AsyncSession, ago: timedelta, *, checked: timedelta, renews: bool) -> None:
    now = await db.scalar(select(func.now()))
    assert now is not None
    await db.execute(
        update(ProPass).values(ends_at=now - ago, checked_at=now - checked, renews=renews)
    )


async def test_a_missed_renewal_is_found_when_the_app_asks(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(NOW - 31 * DAY, NOW + DAY, plan="monthly")}
    await _refresh(client, headers)
    await _expired(db_session, timedelta(hours=1), checked=30 * DAY, renews=True)
    store.at = datetime.now(UTC)
    store.has[user_id] = {
        "lock_in_pro": bought(NOW - timedelta(hours=1), NOW + 30 * DAY, plan="monthly")
    }
    assert (await client.get(PRO, headers=headers)).json()["pro"] is True

    asked = len(store.asked)
    await client.get(PRO, headers=headers)
    assert len(store.asked) == asked  # found: no need to look again


@pytest.mark.parametrize(
    ("ago", "checked", "renews"),
    [
        (timedelta(hours=1), DAY, False),  # they cancelled: nothing to wait for
        (timedelta(hours=1), timedelta(minutes=5), True),  # looked a moment ago
        (4 * DAY, 5 * DAY, True),  # really over
        (-DAY, 5 * DAY, True),  # still running
    ],
)
async def test_otherwise_opening_the_app_doesnt_bother_the_store(
    client: AsyncClient,
    db_session: AsyncSession,
    store: FakeStore,
    ago: timedelta,
    checked: timedelta,
    renews: bool,
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(NOW - 31 * DAY, NOW + DAY)}
    await _refresh(client, headers)
    await _expired(db_session, ago, checked=checked, renews=renews)
    store.asked.clear()
    await client.get(PRO, headers=headers)
    assert store.asked == []


async def test_the_store_down_doesnt_break_the_pro_screen(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore
) -> None:
    headers, user_id = await _guest(client)
    store.has[user_id] = {"lock_in_pro": bought(NOW - 31 * DAY, NOW + DAY)}
    await _refresh(client, headers)
    await _expired(db_session, timedelta(hours=1), checked=DAY, renews=True)
    store.broken = 500
    response = await client.get(PRO, headers=headers)
    assert (response.status_code, response.json()["pro"]) == (200, False)


# --- founding members --------------------------------------------------------------------


async def _waitlist(db: AsyncSession, email: str) -> None:
    code = "".join("23456789"[int(c, 16) % 8] for c in uuid.uuid4().hex[:8])
    db.add(WaitlistSignup(email=email, referral_code=code, key_hash=uuid.uuid4().hex))
    await db.flush()


async def _google(client: AsyncClient, token: str) -> Headers:
    response = await client.post("/api/v1/auth/google", json={"id_token": token})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _is_founding(client: AsyncClient, headers: Headers) -> tuple[bool, bool]:
    body = (await client.get(PRO, headers=headers)).json()
    return body["founding_member"], body["founding_offer"]


@pytest.mark.parametrize(
    ("joined", "google"),
    [
        ("ali@example.com", "ali@example.com"),
        ("ali@example.com", " Ali@Example.com"),
        ("ali.khan+gym@gmail.com", "alikhan@gmail.com"),
        ("alikhan@googlemail.com", "Ali.Khan@gmail.com"),
    ],
)
async def test_the_waitlist_email_makes_a_founding_member(
    client: AsyncClient,
    db_session: AsyncSession,
    google_id_token: MakeIdToken,
    joined: str,
    google: str,
) -> None:
    await _waitlist(db_session, joined)
    headers = await _google(client, google_id_token("me", email=google, email_verified=True))
    assert await _is_founding(client, headers) == (True, True)


@pytest.mark.parametrize(
    "claims",
    [
        {"email": "someone@else.com", "email_verified": True},
        {"email": "ali@example.com", "email_verified": False},
        {"email": "ali@example.com"},
        {"email": "a.li@example.com", "email_verified": True},  # dots matter outside Gmail
        {"email": "li@example.com", "email_verified": True},
        {},
    ],
)
async def test_any_other_email_doesnt(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken, claims: Json
) -> None:
    await _waitlist(db_session, "ali@example.com")
    await _waitlist(db_session, "someone@gmail.com")  # the same name, another mailbox
    headers = await _google(client, google_id_token("me", **claims))
    assert await _is_founding(client, headers) == (False, False)


async def test_a_guest_who_signs_in_and_one_already_signed_in(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    headers, _ = await _guest(client)
    token = google_id_token("me", email="ali@example.com", email_verified=True)
    link = f"{ME}/link/google"
    assert (await client.post(link, json={"id_token": token}, headers=headers)).is_success
    assert await _is_founding(client, headers) == (False, False)

    await _waitlist(db_session, "ali@example.com")  # joined after signing in
    assert (await client.post(link, json={"id_token": token}, headers=headers)).is_success
    assert await _is_founding(client, headers) == (True, True)

    other, _ = await _guest(client)
    await _waitlist(db_session, "sara@example.com")
    token = google_id_token("her", email="sara@example.com", email_verified=True)
    assert (await client.post(link, json={"id_token": token}, headers=other)).is_success
    assert await _is_founding(client, other) == (True, True)


async def test_the_email_isnt_kept_and_the_fact_is(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    await _waitlist(db_session, "ali@example.com")
    token = google_id_token("me", email="ali@example.com", email_verified=True)
    headers = await _google(client, token)
    export = (await client.get(f"{ME}/export", headers=headers)).json()
    assert export["account"]["founding_member_at"] is not None
    assert "ali@example.com" not in json.dumps(export)

    await db_session.execute(delete(WaitlistSignup))  # they left the waitlist
    assert await _is_founding(client, headers) == (True, True)


async def test_joining_after_launch_isnt_founding(
    client: AsyncClient,
    db_session: AsyncSession,
    google_id_token: MakeIdToken,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _waitlist(db_session, "ali@example.com")
    token = google_id_token("me", email="ali@example.com", email_verified=True)
    monkeypatch.setattr(settings, "waitlist_founding_until", datetime.now(UTC) - DAY)
    assert await _is_founding(client, await _google(client, token)) == (False, False)
    monkeypatch.setattr(settings, "waitlist_founding_until", datetime.now(UTC) + DAY)
    assert await _is_founding(client, await _google(client, token)) == (True, True)


async def test_the_offer_lasts_until_they_first_pay(
    client: AsyncClient, db_session: AsyncSession, store: FakeStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, user_id = await _guest(client)
    assert await founding.grant(db_session, user_id) is True
    assert await founding.grant(db_session, user_id) is False  # already
    assert await _is_founding(client, headers) == (True, True)

    # A trial that ended without paying doesn't use up "50% off your first year".
    store.has[user_id] = {
        "lock_in_pro": bought(NOW - 20 * DAY, NOW - 6 * DAY, kind="trial", cancelled=True)
    }
    await _refresh(client, headers)
    assert await _is_founding(client, headers) == (True, True)

    store.has[user_id] = {"lock_in_pro": bought(kind="intro")}
    assert (await _refresh(client, headers))["source"] == "founding"
    assert await _is_founding(client, headers) == (True, False)  # the badge stays


async def test_no_discount_no_offer(
    client: AsyncClient, db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers, user_id = await _guest(client)
    await founding.grant(db_session, user_id)
    monkeypatch.setattr(settings, "waitlist_founding_discount_percent", 0)
    assert await _is_founding(client, headers) == (True, False)


async def test_only_the_one_person_is_marked(
    client: AsyncClient, db_session: AsyncSession, google_id_token: MakeIdToken
) -> None:
    await _guest(client)
    await _waitlist(db_session, "ali@example.com")
    await _google(client, google_id_token("me", email="ali@example.com", email_verified=True))
    marked = await db_session.scalar(select(func.count(User.founding_member_at)))
    assert marked == 1
