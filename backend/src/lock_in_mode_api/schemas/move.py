"""Move to another phone (ADR 0042): POST /me/move-code and POST /auth/move."""

from datetime import datetime

from pydantic import BaseModel, Field


class MoveCodeRead(BaseModel):
    code: str = Field(description='Show it as is: "K7QF-3MXA". Works once.')
    expires_at: datetime = Field(description="It stops working after this (10 minutes).")


class MoveRedeem(BaseModel):
    code: str = Field(
        min_length=1,
        max_length=20,
        description="As typed: case, spaces and dashes don't matter.",
    )
