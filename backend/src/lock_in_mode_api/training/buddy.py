"""The buddy's build stage (ADR 0038, character bible §3.9). Pure rules, no database.

The user trains with Mr. Locked-In or Ms. Locked-In (their pick). The buddy's build follows
the user's CONSISTENCY, never their body: it's counted in kept weeks (the streak's rule, a
week with 2+ trained workouts, ADR 0034), in total, so a gap pauses the count and never
resets it.

    stage 1  Slim, or Chubby for the fat-loss goal    from workout 1
    stage 2  Athletic (both starts meet here)           4 kept weeks
    stage 3  Buff                                       12 kept weeks

A long break (more than 28 days since the last trained workout: the comeback system's
3-week-ramp band, ADR 0021) drops the buddy ONE stage, never below stage 1, quietly. Three
trained workouts after the break win it back ("muscle memory": regaining is faster than the
first gain). Shawaiz chose the drop after the retention flag; it's measured (bible §10).

.NET: a pure static class over the user's workout times, like the week rules.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from lock_in_mode_api.models.enums import Goal
from lock_in_mode_api.training.comeback import BREAK_DAYS, LONG_BREAK_DAYS
from lock_in_mode_api.training.week import KEEP_AT

ATHLETIC_AT = 4  # kept weeks for stage 2
BUFF_AT = 12  # kept weeks for stage 3
WIN_BACK = 3  # trained workouts after a long break that win the dropped stage back

type Path = Literal["lean", "chubby"]


@dataclass(frozen=True)
class Build:
    stage: int  # 1 (Slim or Chubby), 2 (Athletic), 3 (Buff): what the app draws
    path: Path  # the starting body: "chubby" for the fat-loss goal (bible v6), else "lean"
    kept_weeks: int  # kept weeks in total, the week in progress included once it's kept
    next_stage_at: int | None  # kept weeks for the next earned stage; None at Buff
    resting_drop: bool  # a long break has the buddy one stage down right now
    win_back_left: int  # trained workouts still needed to win it back (0 if no drop)


def kept_weeks(trained_weeks: Iterable[date]) -> int:
    """`trained_weeks`: the Monday of each trained workout (one entry per workout)."""
    return sum(1 for done in Counter(trained_weeks).values() if done >= KEEP_AT)


def earned(kept: int) -> int:
    if kept >= BUFF_AT:
        return 3
    if kept >= ATHLETIC_AT:
        return 2
    return 1


def path_for(goal: Goal) -> Path:
    return "chubby" if goal is Goal.LOSE_FAT else "lean"


def start_path(goal: Goal, kept: Path | None) -> Path:
    """The starting body: the one kept when the goal changed after training began
    (ADR 0043), else the goal's."""
    return kept if kept is not None else path_for(goal)


def path_to_keep(
    old_goal: Goal, new_goal: Goal, kept: Path | None, has_trained: bool
) -> Path | None:
    """What to store as the kept body when the goal changes from `old_goal` to `new_goal`
    (ADR 0043). Once someone has trained, the buddy they started with never changes
    shape: if the new goal has the other body, the old one is kept. Before workout 1
    there's no buddy yet to keep, so the body still follows the goal. Once kept, kept."""
    if kept is not None or not has_trained or path_for(old_goal) == path_for(new_goal):
        return kept
    return path_for(old_goal)


def win_back_left(trained_at: Sequence[datetime], now: datetime) -> int:
    """Workouts still needed after the latest long break (0: no break, or it's won back).

    Only the latest break counts: a stage drops one step at most, and an older break is
    either won back already or folded into the latest one.
    """
    times = sorted(trained_at)
    if not times:
        return 0
    if (now - times[-1]).days > LONG_BREAK_DAYS:
        return WIN_BACK  # away right now: nothing trained since the break
    for i in range(len(times) - 1, 0, -1):
        if (times[i] - times[i - 1]).days > LONG_BREAK_DAYS:
            since = len(times) - i  # trained workouts from the first one back
            return max(WIN_BACK - since, 0)
    return 0


def build(
    trained_at: Sequence[datetime], trained_weeks: Iterable[date], path: Path, now: datetime
) -> Build:
    """`trained_at`: when each trained workout finished; `trained_weeks`: their Mondays on
    the user's calendar (the same list, same order, as GET /me/week uses). `path`: the
    starting body (`start_path`)."""
    kept = kept_weeks(trained_weeks)
    stage = earned(kept)
    left = win_back_left(trained_at, now)
    dropped = left > 0 and stage > 1
    return Build(
        stage=stage - 1 if dropped else stage,
        path=path,
        kept_weeks=kept,
        next_stage_at=ATHLETIC_AT if kept < ATHLETIC_AT else BUFF_AT if kept < BUFF_AT else None,
        resting_drop=dropped,
        win_back_left=left if dropped else 0,
    )


@dataclass(frozen=True)
class Moment:
    """One finished workout's change, for the finish screen (ADR 0039)."""

    stage_before: int
    stage_after: int
    won_back: bool
    comeback: bool


def moment(
    trained_at: Sequence[datetime],
    trained_weeks: Sequence[date],
    this: datetime,
    path: Path,
) -> Moment | None:
    """The buddy before and after the workout that finished at `this` (one of
    `trained_at`, with `trained_weeks` the matching Mondays). None if it isn't a trained
    workout (nothing ticked). Workouts after `this` (an older offline one synced late)
    are left out, so the moment is the one the user lived then.

    comeback: the first trained workout after BREAK_DAYS (14) or more days away, the same
    line the comeback system uses; it never names the gap.
    """
    if this not in trained_at:
        return None
    upto = [(t, w) for t, w in zip(trained_at, trained_weeks, strict=True) if t <= this]
    before = [(t, w) for t, w in upto if t != this]
    b = build([t for t, _ in before], [w for _, w in before], path, this)
    a = build([t for t, _ in upto], [w for _, w in upto], path, this)
    previous = max((t for t, _ in before), default=None)
    return Moment(
        stage_before=b.stage,
        stage_after=a.stage,
        won_back=b.resting_drop and not a.resting_drop and a.stage > b.stage,
        comeback=previous is not None and (this - previous).days >= BREAK_DAYS,
    )
