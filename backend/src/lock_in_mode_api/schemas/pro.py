"""GET /me/pro, POST /me/pro/refresh (ADR 0054) and POST /me/pro/interest (ADR 0041)."""

from datetime import datetime

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import ProPlacement, ProPlan, ProSource


class ProPlanRead(BaseModel):
    plan: ProPlan
    price_usd: float = Field(description="The whole price per period, in US dollars.")
    trial_days: int = Field(
        description="Free days before the first charge (0: no trial, or they've had it)."
    )


class ProSubscriptionRead(BaseModel):
    """What they bought in the store, running now."""

    plan: ProPlan
    source: ProSource = Field(description="trial, founding (discounted first year) or store.")
    ends_at: datetime = Field(description="When this period ends: the next charge, or the end.")
    renews: bool = Field(description="false: cancelled, Pro runs to `ends_at` and stops.")
    payment_failed: bool = Field(description="The store couldn't take the payment; it retries.")


class ProRead(BaseModel):
    """What the Pro screen and Settings show."""

    pro: bool = Field(description="A Pro pass is running now.")
    source: ProSource | None = Field(description="Where the running pass came from; null: free.")
    ends_at: datetime | None = Field(
        description="When the running pass ends; null: free, or a promo with no end."
    )
    subscription: ProSubscriptionRead | None = Field(
        description="Their running store subscription; null: none (free, or a promo only)."
    )
    plans: list[ProPlanRead] = Field(description="Yearly first (the default), then monthly.")
    buying_open: bool = Field(description="false: the Pro screen says “Coming at launch”.")
    store_key: str | None = Field(
        description="RevenueCat's public key for the app, while buying is open."
    )
    founding_discount_percent: int = Field(
        description="Founding members (the waitlist) get this % off their first year; 0: none."
    )
    founding_member: bool = Field(description="Their Google email was on the waitlist.")
    founding_offer: bool = Field(
        description="They can still use the discount: a founding member who hasn't paid yet."
    )


class ProInterest(BaseModel):
    """ "Get Pro" was tapped while buying isn't open yet: which plan, from where."""

    plan: ProPlan
    placement: ProPlacement
