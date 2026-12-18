"""GET/PUT /me/finishers: build-your-own finishers (ADR 0050, Lock In Pro)."""

from pydantic import BaseModel, Field


class FinisherMove(BaseModel):
    slug: str
    name: str
    hold: bool = Field(description="A hold (as long as they can) rather than reps.")


class FinisherDay(BaseModel):
    key: str = Field(description='What the day trains: "chest+triceps", "push", "full_body".')
    title: str = Field(description='"Chest and triceps", "Push".')
    weekdays: list[int] = Field(description="0 = Monday … 6 = Sunday: the days it comes.")
    move: str | None = Field(description="Their finisher's slug. null: none on this day.")
    app_pick: str | None = Field(description="The move the app would pick for this day.")
    choices: list[FinisherMove] = Field(
        description="What they can pick: the day's muscles, main one first. Empty: none fit."
    )


class FinishersRead(BaseModel):
    available: bool = Field(description="False: their plan can't have finishers (see why).")
    why_not: str | None
    days: list[FinisherDay] = Field(description="Each strength day of their week, once.")
    sets: int = Field(description="Sets of a finisher at their level.")
    minutes: int = Field(description="About how long one finisher takes, rests included.")
    pro: bool


class FinishersWrite(BaseModel):
    days: dict[str, str] = Field(
        description="Day key -> the move's slug, for every day that gets a finisher. A day "
        "left out gets none."
    )
