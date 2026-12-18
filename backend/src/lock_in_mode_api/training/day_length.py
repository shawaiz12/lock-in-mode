"""How long their days take in full, and the time per workout that fits them (ADR 0049).

PPL, bro split and their own split give a big muscle 5 moves and triceps or biceps 3, so a
day can need more time than they picked. The app never runs past their minutes: the plan
drops the last moves instead. Before they save, the builder shows each day's full length,
whether their time cuts it, and the shortest time that keeps every day whole, so they can
raise it in one tap or keep it. Pure: built from the same generator as the plan.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from lock_in_mode_api.training.plan_types import SESSION_SPLIT, BuildInputs, ExerciseInfo
from lock_in_mode_api.training.routine import Routine
from lock_in_mode_api.training.sessions import build_block
from lock_in_mode_api.training.templates import STRENGTH_KINDS

TIME_CHOICES = tuple(sorted(SESSION_SPLIT))  # 10, 20, 30, 45, 60, 75, 90 (null = no limit)


@dataclass(frozen=True)
class DayLength:
    minutes: int | None  # the full day, warm-up to cool-down; None: not a strength day
    cut: bool  # their time per workout leaves moves or sets out of it


@dataclass(frozen=True)
class WeekLength:
    days: tuple[DayLength, ...]  # in the routine's order
    cut: bool  # any day is cut
    fits_in: int | None  # the shortest time choice that keeps every day whole; None: no limit


def _cut_days(
    answers: BuildInputs,
    routine: Routine,
    library: Sequence[ExerciseInfo],
    finishers: Mapping[str, str],
) -> list[bool]:
    week = build_block(answers, routine, library, 1, finishers=finishers)[0]
    return [w.left_out > 0 for w in week]


def week_length(
    at: Callable[[int | None], BuildInputs],
    minutes: int | None,
    routine: Routine,
    library: Sequence[ExerciseInfo],
    finishers: Mapping[str, str] | None = None,
) -> WeekLength:
    """The first build week of `routine` at their `minutes`, with their finishers (ADR
    0050; no strength test, focus or tracks: "about"). `at(m)`: their answers with m
    minutes per workout."""
    picks = finishers or {}
    full = build_block(at(None), routine, library, 1, finishers=picks)[0]
    lengths = [w.total_minutes if w.kind in STRENGTH_KINDS else None for w in full]
    cut = (
        [False] * len(full) if minutes is None else _cut_days(at(minutes), routine, library, picks)
    )
    fits_in = minutes
    if minutes is not None and any(cut):
        longer = (choice for choice in TIME_CHOICES if choice > minutes)
        fits_in = next(
            (c for c in longer if not any(_cut_days(at(c), routine, library, picks))),
            None,
        )
    days = tuple(DayLength(m, c) for m, c in zip(lengths, cut, strict=True))
    return WeekLength(days=days, cut=any(cut), fits_in=fits_in)
