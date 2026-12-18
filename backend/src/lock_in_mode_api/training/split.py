"""Their own split (ADR 0047, Lock In Pro): the days they design, and the plan check. Pure.

A day of their own split is a set of AREAS (legs, chest, back, shoulders, arms), or an easy
day. The app still picks the exercises, sets and progression: each area brings its own
slots (the bro split's per-muscle work, every head), so the generator works as for any
other routine.

The plan check BLOCKS only three things (his picks, 2026-12-17):
- an area missing from the week;
- the same muscle hard on back-to-back days, when no order of their days avoids it (the app
  may move days around, as it does for every routine; the week it lays out is shown);
- more hard days than their cap (3 for beginners and low-intensity users, ADR 0022).
Everything else is a friendly tip.

Areas that come back on more days get fewer slots each day, so the weekly amount stays
about what one full day of that area gives (KB section 3: weekly volume, not daily).
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    MovementSlot,
    MuscleHead,
    SessionKind,
    SplitArea,
)
from lock_in_mode_api.training.templates import (
    CHEST_PRESS,
    INCLINE_PRESS,
    VERTICAL_PULL,
    Slot,
    Template,
)

M = MovementSlot
H = MuscleHead
A = SplitArea

AREA_ORDER: tuple[SplitArea, ...] = tuple(SplitArea)
AREA_NAMES: dict[SplitArea, str] = {
    A.LEGS: "Legs",
    A.CHEST: "Chest",
    A.BACK: "Back",
    A.SHOULDERS: "Shoulders",
    A.ARMS: "Arms",
}
# What each area works hard, in the layout rules' words (routine.hard_muscles).
AREA_MUSCLES: dict[SplitArea, frozenset[str]] = {
    A.LEGS: frozenset({"legs"}),
    A.CHEST: frozenset({"chest"}),
    A.BACK: frozenset({"back"}),
    A.SHOULDERS: frozenset({"shoulders"}),
    A.ARMS: frozenset({"biceps", "triceps"}),
}
# Each area's work, most important first: every head of its muscles (KB section 5).
AREA_SLOTS: dict[SplitArea, Template] = {
    A.LEGS: (
        Slot(M.SQUAT),
        Slot(M.HINGE),
        Slot(M.SINGLE_LEG),
        Slot(M.LEG_CURL),
        Slot(M.BRIDGE),
        Slot(M.CALVES),
    ),
    A.CHEST: (CHEST_PRESS, INCLINE_PRESS, Slot(M.CHEST_FLY, H.CHEST_LOWER)),
    A.BACK: (
        VERTICAL_PULL,
        Slot(M.HORIZONTAL_PULL, H.MID_BACK),
        Slot(M.REAR_DELT, H.LOWER_TRAPS),
        Slot(M.TRAPS, H.UPPER_TRAPS),
        Slot(M.LOWER_BACK, fallback=M.HINGE),
    ),
    A.SHOULDERS: (Slot(M.VERTICAL_PUSH), Slot(M.LATERAL_RAISE), Slot(M.REAR_DELT)),
    A.ARMS: (
        Slot(M.BICEPS, H.BICEPS_LONG),
        Slot(M.TRICEPS, H.TRICEPS_LONG),
        Slot(M.BICEPS, H.BICEPS_SHORT),
        Slot(M.TRICEPS, H.TRICEPS_LATERAL),
    ),
}
CORE = Slot(M.BRACE, optional=True)  # every day of their own split ends with core, if time

BEGINNER_MAX_HARD_DAYS = 3
SHORT_DAY_MINUTES = 30  # at or under this, 3+ areas a day get trimmed
CROWDED_DAY = 3

type Day = tuple[SplitArea, ...]  # empty: an easy day


def normalize(day: Sequence[SplitArea]) -> Day:
    """Areas once each, in the order a session does them."""
    return tuple(area for area in AREA_ORDER if area in day)


def title(day: Day) -> str:
    """ "Chest, back and arms". Fits planned_workouts.title (40): 5 areas = 37 chars."""
    names = [AREA_NAMES[a] for a in day]
    names = [names[0], *(n.lower() for n in names[1:])] if names else names
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def hard_muscles(day: Day) -> frozenset[str]:
    return frozenset().union(*(AREA_MUSCLES[a] for a in day)) if day else frozenset()


def _area_slots(area: SplitArea, occurrence: int, count: int) -> list[Slot]:
    """The slots one day gets of an area trained on `count` days (this is the
    `occurrence`-th). One day: all of them. More days: a share each, rotating, so every
    head comes up in the week. Always in priority order."""
    slots = AREA_SLOTS[area]
    if count <= 1:
        return list(slots)
    step = math.ceil(len(slots) / count)
    per_day = min(len(slots), step + (1 if len(slots) > 3 else 0))
    picks = sorted({(occurrence * step + k) % len(slots) for k in range(per_day)})
    return [slots[i] for i in picks]


def day_template(day: Day, occurrences: dict[SplitArea, tuple[int, int]]) -> Template:
    """One day's slots. `occurrences[area]` = (this day's turn, days in the week with it).
    Done area by area (big first, arms last); dropped round-robin when time is short, so
    each area keeps its first move longest (`keep`)."""
    per_area = [_area_slots(area, *occurrences[area]) for area in day]
    keep: dict[tuple[int, int], int] = {}
    rank = 0
    for depth in range(max((len(s) for s in per_area), default=0)):
        for index, slots in enumerate(per_area):
            if depth < len(slots):
                keep[(index, depth)] = rank
                rank += 1
    ordered = [
        replace(slot, keep=keep[(index, depth)])
        for index, slots in enumerate(per_area)
        for depth, slot in enumerate(slots)
    ]
    return (*ordered, replace(CORE, keep=rank))


def templates(days: Sequence[Day]) -> list[Template | None]:
    """Every day's slots, in the order given (None: an easy day)."""
    counts = {area: sum(1 for d in days if area in d) for area in AREA_ORDER}
    turns = dict.fromkeys(AREA_ORDER, 0)
    found: list[Template | None] = []
    for day in days:
        if not day:
            found.append(None)
            continue
        occurrences = {area: (turns[area], counts[area]) for area in day}
        for area in day:
            turns[area] += 1
        found.append(day_template(day, occurrences))
    return found


# What each session of a ready-made routine trains, so the builder can start from their
# current week (ADR 0047). Cardio and mobility days are easy days.
SESSION_AREAS: dict[SessionKind, Day] = {
    SessionKind.FULL_BODY: AREA_ORDER,
    SessionKind.CIRCUIT: AREA_ORDER,
    SessionKind.UPPER: (A.CHEST, A.BACK, A.SHOULDERS, A.ARMS),
    SessionKind.LOWER: (A.LEGS,),
    SessionKind.PUSH: (A.CHEST, A.SHOULDERS, A.ARMS),
    SessionKind.PULL: (A.BACK, A.ARMS),
    SessionKind.LEGS: (A.LEGS,),
    SessionKind.BRO_CHEST: (A.CHEST,),
    SessionKind.BRO_BACK: (A.BACK,),
    SessionKind.BRO_LEGS: (A.LEGS,),
    SessionKind.BRO_SHOULDERS: (A.SHOULDERS,),
    SessionKind.BRO_ARMS: (A.ARMS,),
}


def areas_of(kind: SessionKind, areas: Day = ()) -> Day:
    """A session as areas: its own for a day of their split, else from SESSION_AREAS."""
    return areas if kind == SessionKind.CUSTOM else SESSION_AREAS.get(kind, ())


# --- the plan check ------------------------------------------------------------------


@dataclass(frozen=True)
class Problem:
    code: str  # missing_area · back_to_back · too_many_hard_days
    text: str


@dataclass(frozen=True)
class Check:
    problems: tuple[Problem, ...]  # these block saving
    tips: tuple[str, ...]  # these never do

    @property
    def ok(self) -> bool:
        return not self.problems


def hard_day_cap(level: FitnessLevel, needs_low_intensity: bool, days_per_week: int) -> int:
    if level == FitnessLevel.BEGINNER or needs_low_intensity:
        return BEGINNER_MAX_HARD_DAYS
    return days_per_week


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def check(
    days: Sequence[Day],
    *,
    level: FitnessLevel,
    needs_low_intensity: bool,
    minutes_per_session: int | None,
    lays_out: bool,
) -> Check:
    """`lays_out`: the routine layout found weekdays that keep the same muscle off
    back-to-back days (routine.lay_out_week, which also keeps beginners' rest days)."""
    problems: list[Problem] = []
    tips: list[str] = []
    hard = [d for d in days if d]
    missing = [AREA_NAMES[a].lower() for a in AREA_ORDER if not any(a in d for d in hard)]
    if missing:
        problems.append(
            Problem("missing_area", f"Add {_join(missing)} to a day, so every muscle is trained.")
        )
    cap = hard_day_cap(level, needs_low_intensity, len(days))
    if len(hard) > cap:
        reason = "at your level" if level == FitnessLevel.BEGINNER else "from your safety check"
        problems.append(
            Problem(
                "too_many_hard_days",
                f"{cap} training days a week at most {reason}. Make the others easy days.",
            )
        )
    elif hard and not lays_out:
        problems.append(
            Problem(
                "back_to_back",
                "The same muscle would work two days in a row. Move an area to another day, "
                "or make one day easy.",
            )
        )

    once = [AREA_NAMES[a] for a in AREA_ORDER if sum(1 for d in hard if a in d) == 1]
    if once and len(hard) >= 3:
        tips.append(f"{_join(once)} once a week: twice usually grows faster.")
    if level == FitnessLevel.BEGINNER:
        tips.append("At your level, full body usually works best: every muscle 3 times a week.")
    short = minutes_per_session is not None and minutes_per_session <= SHORT_DAY_MINUTES
    if short and any(len(d) >= CROWDED_DAY for d in hard):
        tips.append(
            f"With {minutes_per_session} minutes, 1 or 2 areas a day fit best. More get "
            "trimmed to their main moves."
        )
    return Check(problems=tuple(problems), tips=tuple(tips))
