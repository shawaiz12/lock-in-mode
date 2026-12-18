"""GET/PUT /me/split, PUT /me/split/custom, POST /me/split/check (ADR 0047)."""

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import RoutineKind, SessionKind, SplitArea
from lock_in_mode_api.schemas.profile import SessionMinutes

MINUTES_WRITE = (
    "Also change their time per workout (ADR 0049), e.g. to `fits_in`. Leave it out to keep "
    "it; null = no limit."
)


class SplitOption(BaseModel):
    split: RoutineKind
    sessions: list[SessionKind] = Field(description="One week, in the order they come.")
    longest_minutes: int | None = Field(
        description="Its longest day in full, warm-up to cool-down. null: no strength day."
    )
    cut: bool = Field(description="Their time per workout leaves moves out of some days.")
    fits_in: int | None = Field(
        description="The shortest time per workout that keeps every day whole. null: no "
        "limit (or no time set)."
    )


class SplitProblem(BaseModel):
    code: str = Field(
        description="missing_area · back_to_back · too_many_hard_days · wrong_days · "
        "goal_sets_the_week"
    )
    text: str


class SplitWeekDay(BaseModel):
    weekday: int = Field(description="0 = Monday … 6 = Sunday: the day the app suggests.")
    title: str
    areas: list[SplitArea] = Field(description="Empty: an easy day (a walk).")
    minutes: int | None = Field(
        description="About how long the day takes in full. null: an easy day."
    )
    cut: bool = Field(description="Their time per workout leaves moves out of this day.")


class SplitCheckRead(BaseModel):
    """The plan check for their own split. Only `problems` block saving."""

    ok: bool
    problems: list[SplitProblem]
    tips: list[str]
    week: list[SplitWeekDay] = Field(
        description="How the app would lay it out (it may move days so no muscle works two "
        "days in a row). Empty when it can't."
    )
    minutes_per_session: int | None = Field(description="Their time per workout. null: no limit.")
    cut: bool = Field(description="Their time per workout leaves moves out of some days.")
    fits_in: int | None = Field(
        description="The shortest time per workout that keeps every day whole. null: no "
        "limit (or no time set)."
    )


class SplitRead(BaseModel):
    current: RoutineKind | None = Field(description="This block's routine. null: no plan yet.")
    split: RoutineKind | None = Field(
        description="What they picked: a ready-made split, `custom` (their own), or null (ours)."
    )
    options: list[SplitOption] = Field(
        description="Ready-made splits they may switch to, free. Empty: their goal, days, "
        "time or level has one right shape."
    )
    can_build: bool = Field(description="Their goal allows their own split (muscle, strength).")
    custom: list[list[SplitArea]] | None = Field(description="Their own split's days, if saved.")
    start_from: list[list[SplitArea]] = Field(
        description="Where the builder starts: their own split if it fits, else the week they "
        "have now as areas (empty: an easy day)."
    )
    custom_fits: bool = Field(
        description="The saved own split is for the days they train now and passes the check."
    )
    days_per_week: int
    minutes_per_session: int | None = Field(description="Their time per workout. null: no limit.")
    pro: bool


class SplitWrite(BaseModel):
    split: RoutineKind | None = Field(
        description="One of `options`, or null to let the app choose. Their own split: "
        "PUT /me/split/custom."
    )
    minutes_per_session: SessionMinutes | None = Field(default=None, description=MINUTES_WRITE)


class CustomSplitWrite(BaseModel):
    days: list[list[SplitArea]] = Field(
        description="One entry per training day (as many as days_per_week). Empty list: an "
        "easy day."
    )
    minutes_per_session: SessionMinutes | None = Field(default=None, description=MINUTES_WRITE)
