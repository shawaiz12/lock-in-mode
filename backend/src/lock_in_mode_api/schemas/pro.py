"""GET /me/pro and POST /me/pro/interest (ADR 0041): Lock In Pro."""

from datetime import datetime

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import ProPlacement, ProPlan, ProSource


class ProPlanRead(BaseModel):
    plan: ProPlan
    price_usd: float = Field(description="The whole price per period, in US dollars.")
    trial_days: int = Field(description="Free days before the first charge (0: no trial).")


class ProRead(BaseModel):
    """What the Pro screen and Settings show. Buying opens at launch (store billing needs
    an app build of its own), so there is no "buy" here yet."""

    pro: bool = Field(description="A Pro pass is running now.")
    source: ProSource | None = Field(description="Where the running pass came from; null: free.")
    ends_at: datetime | None = Field(
        description="When the running pass ends; null: free, or a promo with no end."
    )
    plans: list[ProPlanRead] = Field(description="Yearly first (the default), then monthly.")
    founding_discount_percent: int = Field(
        description="Founding members (the waitlist) get this % off their first year; 0: none."
    )


class ProInterest(BaseModel):
    """ "Get Pro" was tapped while buying isn't open yet: which plan, from where."""

    plan: ProPlan
    placement: ProPlacement
