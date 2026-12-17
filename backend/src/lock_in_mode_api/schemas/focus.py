"""GET / PUT /me/focus (ADR 0046): focus blocks, picked for the next blocks."""

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import Focus, MuscleGroup


class FocusChoice(BaseModel):
    focus: Focus
    muscles: list[MuscleGroup] = Field(description="The muscle groups that get the extra sets.")
    extra_sets: int = Field(
        description="Extra hard sets a week it would add to their next block (every build-up "
        "week gets at least this many). Worked out from their own plan, minutes and level."
    )
    fits: bool = Field(
        description="False: their plan already trains this near its weekly maximum, or has "
        "no room for it (e.g. circuits). It can't be picked."
    )


class FocusRead(BaseModel):
    """What the focus picker shows. Everyone can see it; saving a focus is Lock In Pro."""

    focus: Focus | None = Field(
        description="The focus saved for the next blocks. null: balanced. Only used while Pro."
    )
    current: Focus | None = Field(description="This block's focus. null: balanced.")
    pro: bool
    choices: list[FocusChoice]


class FocusWrite(BaseModel):
    focus: Focus | None = Field(description="null: balanced, like every plan before focus blocks.")
