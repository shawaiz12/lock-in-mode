"""Their own split (ADR 0047, Lock In Pro): the days they design, and the plan check. Pure.

A day of their own split is a set of AREAS (legs, chest, back, shoulders, triceps, biceps),
or an easy day. The app still picks the exercises and progression: each area brings its own
slots (every head), so the generator works as for any other routine. PPL and bro split days
are built the same way (ADR 0049).

The plan check BLOCKS only three things (his picks, 2026-12-17):
- an area missing from the week;
- the same muscle hard on back-to-back days, when no order of their days avoids it (the app
  may move days around, as it does for every routine; the week it lays out is shown);
- more hard days than their cap (3 for beginners and low-intensity users, ADR 0022).
Everything else is a friendly tip.

Depth (ADR 0049, 0050): a deep day (one big area) gets 4-5 moves for it and 2-3 for
triceps or biceps, by goal and level (strength 4 + 2; muscle: beginner 4 + 2, some
experience 5 + 2, experienced 5 + 3); two big areas, 3 each (+2); three or more, 2 each
(+2). 4 sets on a big area's first move, 3 on every other, every level.
Beginners lift lighter (3 reps in the tank), not less. An area on 2+ days gets about
1.5 days' worth a week, shared out, its first move every day.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    Goal,
    MovementSlot,
    MuscleHead,
    RoutineKind,
    SessionKind,
    ShoulderDay,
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
    A.TRICEPS: "Triceps",
    A.BICEPS: "Biceps",
}
LEGACY_ARMS = "arms"  # saved before ADR 0049: biceps and triceps
BIG_AREAS = frozenset({A.LEGS, A.CHEST, A.BACK, A.SHOULDERS})
# Moves an area gets on its one day a week (ADR 0050, his call: flexible, by intensity).
# The goal and level set a deep day (one big muscle, + arms): strength lifts heavier with
# longer rests, so fewer moves; muscle grows with the level. Big areas sharing a day get
# fewer each (ADR 0049): two, 3 each and arms 2; three or more, 2 each and arms 2.
type Depth = tuple[int, int]  # (moves a big area, moves triceps or biceps)
STRENGTH_DEPTH: Depth = (4, 2)
MUSCLE_DEPTH: dict[FitnessLevel, Depth] = {
    FitnessLevel.BEGINNER: (4, 2),
    FitnessLevel.SOME_EXPERIENCE: (5, 2),
    FitnessLevel.EXPERIENCED: (5, 3),
}
SHARED_DEPTH: dict[int, Depth] = {2: (3, 2)}  # big areas on the day -> the most each
CROWDED_DEPTH: Depth = (2, 2)  # three or more big areas
ARMS_DAY_DEPTH = 3  # a day of only triceps and biceps: 3 each, at every goal and level
LEAD_SETS = 4  # a big area's first move
MOVE_SETS = 3  # every other move: never fewer, even when time is short
REPEAT_SHARE = 1.5  # an area on 2+ days: about 1.5 days' worth a week, split between them
MIN_PER_DAY = 2
# What each area works hard, in the layout rules' words (routine.hard_muscles).
AREA_MUSCLES: dict[SplitArea, frozenset[str]] = {
    A.LEGS: frozenset({"legs"}),
    A.CHEST: frozenset({"chest"}),
    A.BACK: frozenset({"back"}),
    A.SHOULDERS: frozenset({"shoulders"}),
    A.TRICEPS: frozenset({"triceps"}),
    A.BICEPS: frozenset({"biceps"}),
}
# Each area's work, most important first: every head of its muscles (KB section 5).
AREA_SLOTS: dict[SplitArea, Template] = {
    A.LEGS: (
        Slot(M.SQUAT),
        Slot(M.HINGE),
        Slot(M.SINGLE_LEG),
        Slot(M.LEG_CURL),
        Slot(M.LEG_EXTENSION),
        Slot(M.BRIDGE),
        Slot(M.CALVES),
    ),
    A.CHEST: (
        CHEST_PRESS,
        INCLINE_PRESS,
        Slot(M.CHEST_FLY, H.CHEST_LOWER),
        Slot(
            M.HORIZONTAL_PUSH, H.CHEST_LOWER, fallback=M.CHEST_FLY
        ),  # a third press: machine, decline or dip
        Slot(M.CHEST_FLY, H.CHEST_UPPER),
    ),
    A.BACK: (
        VERTICAL_PULL,
        Slot(M.HORIZONTAL_PULL, H.MID_BACK),
        Slot(M.HORIZONTAL_PULL),  # a second row, other grip or angle
        Slot(M.REAR_DELT, H.LOWER_TRAPS),
        Slot(M.VERTICAL_PULL, fallback=M.HORIZONTAL_PULL),  # pullover or another pulldown
        Slot(M.TRAPS, H.UPPER_TRAPS),
        Slot(M.LOWER_BACK, fallback=M.HINGE),
    ),
    A.SHOULDERS: (
        Slot(M.VERTICAL_PUSH),
        Slot(M.LATERAL_RAISE),
        Slot(M.REAR_DELT),
        Slot(M.TRAPS, H.UPPER_TRAPS),
        Slot(M.LATERAL_RAISE),  # a second side-delt move
    ),
    A.TRICEPS: (
        Slot(M.TRICEPS, H.TRICEPS_LONG),
        Slot(M.TRICEPS, H.TRICEPS_LATERAL),
        Slot(M.TRICEPS, H.TRICEPS_MEDIAL),
    ),
    A.BICEPS: (
        Slot(M.BICEPS, H.BICEPS_LONG),
        Slot(M.BICEPS, H.BICEPS_SHORT),
        Slot(M.BICEPS, H.BRACHIALIS),
    ),
}
# Every area-by-area day ends with core, and a legs day has calves, if time; 3 sets too.
CORE = Slot(M.BRACE, optional=True, sets=MOVE_SETS)
CALVES = Slot(M.CALVES, optional=True, sets=MOVE_SETS)

BEGINNER_MAX_HARD_DAYS = 3
SHORT_DAY_MINUTES = 30  # at or under this, 3+ areas a day get trimmed
CROWDED_DAY = 3

type Day = tuple[SplitArea, ...]  # empty: an easy day


def from_saved(day: Sequence[str]) -> Day:
    """A saved day's areas. "arms" (saved before ADR 0049) is biceps and triceps."""
    names = set(day)
    if LEGACY_ARMS in names:
        names |= {A.BICEPS.value, A.TRICEPS.value}
    return tuple(area for area in AREA_ORDER if area.value in names)


def normalize(day: Sequence[SplitArea]) -> Day:
    """Areas once each, in the order a session does them."""
    return tuple(area for area in AREA_ORDER if area in day)


def title(day: Day) -> str:
    """ "Chest and triceps". Fits planned_workouts.title (40): all six areas read "Whole
    body", the five upper ones "Upper body", any other five "Whole body, no back"."""
    missing = [a for a in AREA_ORDER if a not in day]
    if not missing:
        return "Whole body"
    if len(missing) == 1:
        gone = missing[0]
        return "Upper body" if gone == A.LEGS else f"Whole body, no {AREA_NAMES[gone].lower()}"
    names = [AREA_NAMES[a] for a in day]
    names = [names[0], *(n.lower() for n in names[1:])] if names else names
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def hard_muscles(day: Day) -> frozenset[str]:
    return frozenset().union(*(AREA_MUSCLES[a] for a in day)) if day else frozenset()


def base_depth(goal: Goal, level: FitnessLevel) -> Depth:
    """A deep day's moves (one big muscle): strength 4 + 2, muscle by level."""
    return STRENGTH_DEPTH if goal == Goal.STRENGTH else MUSCLE_DEPTH[level]


def depth(area: SplitArea, day: Day, base: Depth) -> int:
    """Moves `area` gets on `day` (trained once a week): fewer when big areas share it."""
    bigs = sum(1 for a in day if a in BIG_AREAS)
    if bigs == 0:
        return ARMS_DAY_DEPTH
    # Shared days are never deeper than any goal's deep day, so no min() is needed.
    big, small = base if bigs == 1 else SHARED_DEPTH.get(bigs, CROWDED_DEPTH)
    return big if area in BIG_AREAS else small


def _area_slots(area: SplitArea, day: Day, occurrence: int, count: int, base: Depth) -> list[Slot]:
    """The slots one day gets of an area trained on `count` days (this is the
    `occurrence`-th). One day: its depth on `day`. More days: about 1.5 days' worth a week, shared
    out (at least 2 a day), rotating so every head comes up in the week. The first move
    has LEAD_SETS on a big area, every other MOVE_SETS. Always in priority order."""
    slots = AREA_SLOTS[area]
    full = min(len(slots), depth(area, day, base))
    if count <= 1:
        chosen = list(slots[:full])
    else:
        weekly = math.ceil(full * REPEAT_SHARE)
        per_day = min(full, max(MIN_PER_DAY, math.ceil(weekly / count)))
        # The area's first move (squat, flat press, pulldown...) every day; the rest rotate.
        rest = slots[1 : max(full, min(len(slots), weekly))]
        turns = sorted({(occurrence * (per_day - 1) + k) % len(rest) for k in range(per_day - 1)})
        chosen = [slots[0], *(rest[i] for i in turns)]
    lead = LEAD_SETS if area in BIG_AREAS else MOVE_SETS
    return [replace(slot, sets=lead if i == 0 else MOVE_SETS) for i, slot in enumerate(chosen)]


def day_template(day: Day, occurrences: dict[SplitArea, tuple[int, int]], base: Depth) -> Template:
    """One day's slots. `occurrences[area]` = (this day's turn, days in the week with it).
    Done area by area (big first, arms last); dropped round-robin when time is short, so
    each area keeps its first move longest (`keep`)."""
    per_area = [_area_slots(area, day, *occurrences[area], base) for area in day]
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
    extras = (
        [CALVES] if A.LEGS in day and CALVES.movement not in {x.movement for x in ordered} else []
    )
    return (*ordered, *(replace(x, keep=rank + i) for i, x in enumerate([*extras, CORE])))


def templates(days: Sequence[Day], base: Depth) -> list[Template | None]:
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
        found.append(day_template(day, occurrences, base))
    return found


# What each session of a ready-made routine trains, so the builder can start from their
# current week (ADR 0047). Cardio and mobility days are easy days.
SESSION_AREAS: dict[SessionKind, Day] = {
    SessionKind.FULL_BODY: AREA_ORDER,
    SessionKind.CIRCUIT: AREA_ORDER,
    SessionKind.UPPER: (A.CHEST, A.BACK, A.SHOULDERS, A.TRICEPS, A.BICEPS),
    SessionKind.LOWER: (A.LEGS,),
    SessionKind.PUSH: (A.CHEST, A.SHOULDERS, A.TRICEPS),
    SessionKind.PULL: (A.BACK, A.BICEPS),
    SessionKind.LEGS: (A.LEGS,),
    SessionKind.BRO_CHEST: (A.CHEST,),
    SessionKind.BRO_BACK: (A.BACK,),
    SessionKind.BRO_LEGS: (A.LEGS,),
    SessionKind.BRO_SHOULDERS: (A.SHOULDERS,),
    SessionKind.BRO_ARMS: (A.TRICEPS, A.BICEPS),
}


# Ready-made routines whose days are built area by area too (ADR 0049, his pick): the
# push, pull and legs days of PPL and UL+PPL, and every bro split day.
DEEP_ROUTINES = frozenset(
    {RoutineKind.PUSH_PULL_LEGS, RoutineKind.UPPER_LOWER_PPL, RoutineKind.BRO_SPLIT}
)
DEEP_KINDS = frozenset(
    {
        SessionKind.PUSH,
        SessionKind.PULL,
        SessionKind.LEGS,
        SessionKind.BRO_CHEST,
        SessionKind.BRO_BACK,
        SessionKind.BRO_LEGS,
        SessionKind.BRO_SHOULDERS,
        SessionKind.BRO_ARMS,
    }
)


def deep_areas(kind: SessionKind, shoulder_day: ShoulderDay) -> Day:
    """A deep day's areas. PPL shoulders go where they asked (push day or legs day)."""
    if kind == SessionKind.PUSH and shoulder_day == ShoulderDay.LEGS:
        return (A.CHEST, A.TRICEPS)
    if kind == SessionKind.LEGS and shoulder_day == ShoulderDay.LEGS:
        return (A.LEGS, A.SHOULDERS)
    return SESSION_AREAS[kind]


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
    once = [*once[:1], *(name.lower() for name in once[1:])]  # "Legs, chest and back"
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
