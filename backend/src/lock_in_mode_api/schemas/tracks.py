"""GET /me/tracks, PUT/DELETE /me/tracks/{track} and the finish moment (ADR 0048)."""

from datetime import datetime

from pydantic import BaseModel, Field

from lock_in_mode_api.models.enums import SkillTrack


class TrackStepRead(BaseModel):
    slug: str
    name: str
    reps: int | None = Field(description="The target on every set. null: a hold.")
    seconds: int | None = Field(description="Holds: the target time on every set.")
    sets: int


class TrackRead(BaseModel):
    track: SkillTrack
    steps: list[TrackStepRead] = Field(description="The steps they can do, in order.")
    why_not: str | None = Field(description="Why they can't start it. null: they can.")
    active: bool
    step: str | None = Field(description="The current step's slug. null: never started.")
    step_number: int | None
    hits: int = Field(description="Workouts at the target on this step (of `hits_needed`).")
    hits_needed: int
    done_at: datetime | None = Field(description="When they finished the track.")


class TracksRead(BaseModel):
    tracks: list[TrackRead]
    pro: bool
    max_active: int


class TrackWrite(BaseModel):
    step: str | None = Field(
        default=None,
        description="Start from this step (a slug of `steps`). null: where they were, or the "
        "first step.",
    )


class TrackMoment(BaseModel):
    """A step earned in this workout, or the track finished (ADR 0048)."""

    track: SkillTrack
    step_from: TrackStepRead
    step_to: TrackStepRead | None = Field(description="The new step. null: the track is done.")
    step_number: int
    steps: int
    done: bool
