"""Ask RevenueCat what someone has bought (ADR 0054).

Google Play takes the payment and RevenueCat keeps track of it: trials, renewals, refunds,
cards being retried. It knows people only by our random user id. This module only answers
"what does this person have right now?"; what that means for Pro is services/store.py.

    GET https://api.revenuecat.com/v1/subscribers/<user id>      Authorization: Bearer sk_...

.NET: a typed HttpClient that returns a small DTO.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

import httpx
from pydantic import AwareDatetime, BaseModel, ValidationError

BASE_URL = "https://api.revenuecat.com/v1"
TIMEOUT_SECONDS = 5


class StoreUnavailableError(Exception):
    """RevenueCat didn't answer, or not in a way we understand. Nothing is changed."""


@dataclass(frozen=True)
class Period:
    """The newest period of one subscription: a trial, or a paid month or year."""

    product: str
    plan: str | None  # Google Play's base plan id
    kind: str  # trial, intro, normal, ...
    starts_at: datetime
    expires_at: datetime
    cancelled: bool
    payment_failed: bool
    refunded_at: datetime | None
    sandbox: bool


@dataclass(frozen=True)
class Customer:
    asked_at: datetime  # RevenueCat's clock, so two answers can be put in order
    periods: list[Period]


class _Subscription(BaseModel):
    product_plan_identifier: str | None = None
    period_type: str = "normal"
    purchase_date: AwareDatetime
    expires_date: AwareDatetime | None = None
    grace_period_expires_date: AwareDatetime | None = None
    unsubscribe_detected_at: AwareDatetime | None = None
    billing_issues_detected_at: AwareDatetime | None = None
    refunded_at: AwareDatetime | None = None
    is_sandbox: bool = False


class _Subscriber(BaseModel):
    subscriptions: dict[str, _Subscription]


class _Answer(BaseModel):
    request_date: AwareDatetime
    subscriber: _Subscriber


class RevenueCat:
    def __init__(self, secret_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._headers = {"Authorization": f"Bearer {secret_key}", "Accept": "application/json"}
        self._transport = transport  # tests answer in RevenueCat's place

    async def customer(self, user_id: uuid.UUID) -> Customer:
        try:
            async with httpx.AsyncClient(
                base_url=BASE_URL,
                headers=self._headers,
                timeout=TIMEOUT_SECONDS,
                transport=self._transport,
            ) as http:
                response = await http.get(f"/subscribers/{user_id}")
                response.raise_for_status()
            answer = _Answer.model_validate_json(response.content)
        except (httpx.HTTPError, ValidationError) as exc:
            # Only the kind of problem: the answer itself is about someone's purchases.
            raise StoreUnavailableError(type(exc).__name__) from exc
        return Customer(
            asked_at=answer.request_date,
            periods=[
                _period(product, sub)
                for product, sub in answer.subscriber.subscriptions.items()
                if sub.expires_date is not None
            ],
        )


def _period(product: str, sub: _Subscription) -> Period:
    assert sub.expires_date is not None
    return Period(
        product=product,
        plan=sub.product_plan_identifier,
        kind=sub.period_type,
        starts_at=sub.purchase_date,
        # The extra days Google gives while it retries a card count as Pro.
        expires_at=max(sub.expires_date, sub.grace_period_expires_date or sub.expires_date),
        cancelled=sub.unsubscribe_detected_at is not None,
        payment_failed=sub.billing_issues_detected_at is not None,
        refunded_at=sub.refunded_at,
        sandbox=sub.is_sandbox,
    )
