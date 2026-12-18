"""Picking a split (ADR 0047): a ready-made one (free) or their own (Lock In Pro).

Both are plan answers (profiles.split, profiles.custom_split): saving one starts a new block
right away, like changing any answer (ADR 0043), finishing an open workout first. Their own
split is used for blocks built while they're Pro; a block built with it keeps it.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Profile
from lock_in_mode_api.models.enums import RoutineKind, SessionKind, SplitArea
from lock_in_mode_api.schemas.split import (
    SplitCheckRead,
    SplitOption,
    SplitProblem,
    SplitRead,
    SplitWeekDay,
)
from lock_in_mode_api.services import events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.services import sessions as session_service
from lock_in_mode_api.services.profile import get_profile
from lock_in_mode_api.training import routine as routine_rules
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.day_length import WeekLength, week_length
from lock_in_mode_api.training.plan_types import TITLES, ExerciseInfo, PlanAnswers


@dataclass(frozen=True)
class NewTime:
    """Their new time per workout, saved with the split (ADR 0049). None: no limit."""

    minutes: int | None


class SplitNotAvailableError(Exception):
    """Not one of their ready-made options. Callers answer 409."""


class SplitCheckFailedError(Exception):
    """Their own split fails the plan check (or is for other days). Callers answer 409."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


def _days(days: Sequence[Sequence[SplitArea]]) -> list[split_rules.Day]:
    return [split_rules.normalize(day) for day in days]


def _blocked(answers: PlanAnswers, code: str, text: str) -> SplitCheckRead:
    return SplitCheckRead(
        ok=False,
        problems=[SplitProblem(code=code, text=text)],
        tips=[],
        week=[],
        minutes_per_session=answers.minutes_per_session,
        cut=False,
        fits_in=answers.minutes_per_session,
    )


def _length(
    answers: PlanAnswers,
    routine: routine_rules.Routine,
    library: Sequence[ExerciseInfo],
    finishers: Mapping[str, str],
) -> WeekLength:
    def at(minutes: int | None) -> PlanAnswers:
        return replace(answers, minutes_per_session=minutes)

    return week_length(at, answers.minutes_per_session, routine, library, finishers)


async def check(
    session: AsyncSession,
    profile: Profile,
    days: Sequence[Sequence[SplitArea]],
    new_time: NewTime | None = None,
) -> SplitCheckRead:
    """The plan check for these days, with the week the app would lay out and how long
    each day takes (at `new_time` if given, else their time per workout)."""
    answers = PlanAnswers.of(profile)
    if new_time is not None:
        answers = replace(answers, minutes_per_session=new_time.minutes)
    normal = _days(days)
    if answers.goal not in routine_rules.SPLIT_GOALS:
        text = "Your goal sets your week. Your own split is for building muscle or strength."
        return _blocked(answers, "goal_sets_the_week", text)
    if len(normal) != answers.days_per_week:
        text = f"You train {answers.days_per_week} days a week: plan {answers.days_per_week} days."
        return _blocked(answers, "wrong_days", text)
    result = routine_rules.check_custom(answers, normal)
    week: list[SplitWeekDay] = []
    cut, fits_in = False, answers.minutes_per_session
    if result.ok:
        trial_answers = _with_custom(answers, normal)
        trial = routine_rules.choose_routine(trial_answers, own_split=True)
        library = await plan_service.exercise_library(session)
        finishers = await plan_service.finishers_for_build(session, profile.user_id)
        length = _length(trial_answers, trial, library, finishers)
        cut, fits_in = length.cut, length.fits_in
        week = [
            SplitWeekDay(
                weekday=day,
                title=split_rules.title(s.areas) if s.areas else TITLES[s.kind],
                areas=list(s.areas),
                minutes=d.minutes,
                cut=d.cut,
            )
            for day, s, d in zip(trial.weekdays, trial.sessions, length.days, strict=True)
        ]
    return SplitCheckRead(
        ok=result.ok,
        problems=[SplitProblem(code=p.code, text=p.text) for p in result.problems],
        tips=list(result.tips),
        week=week,
        minutes_per_session=answers.minutes_per_session,
        cut=cut,
        fits_in=fits_in,
    )


def _with_custom(answers: PlanAnswers, days: Sequence[split_rules.Day]) -> PlanAnswers:
    return replace(
        answers,
        split=RoutineKind.CUSTOM,
        custom_split=tuple(tuple(a.value for a in day) for day in days),
    )


def _options(
    answers: PlanAnswers, library: Sequence[ExerciseInfo], finishers: Mapping[str, str]
) -> list[SplitOption]:
    found = []
    for kind in routine_rules.split_options(answers):
        picked = replace(answers, split=kind)
        routine = routine_rules.choose_routine(picked)
        length = _length(picked, routine, library, finishers)
        sessions: list[SessionKind] = [s.kind for s in routine.sessions]
        found.append(
            SplitOption(
                split=kind,
                sessions=sessions,
                longest_minutes=max(
                    (d.minutes for d in length.days if d.minutes is not None), default=None
                ),
                cut=length.cut,
                fits_in=length.fits_in,
            )
        )
    return found


async def read_split(session: AsyncSession, user_id: uuid.UUID) -> SplitRead:
    """Raises ProfileNotFoundError before onboarding."""
    profile = await get_profile(session, user_id)
    answers = PlanAnswers.of(profile)
    current = await plan_service.current_plan(session, user_id)
    days = routine_rules.custom_days(answers)
    fits = days is not None and routine_rules.check_custom(answers, days).ok
    if fits and days is not None:
        start = [list(day) for day in days]
    else:
        week = routine_rules.choose_routine(answers).sessions
        start = [list(split_rules.areas_of(s.kind, s.areas)) for s in week]
    return SplitRead(
        current=None if current is None else current.routine_kind,
        split=profile.split,
        options=_options(
            answers,
            await plan_service.exercise_library(session),
            await plan_service.finishers_for_build(session, user_id),
        ),
        can_build=answers.goal in routine_rules.SPLIT_GOALS,
        custom=None
        if profile.custom_split is None
        else [list(split_rules.from_saved(day)) for day in profile.custom_split],
        start_from=start,
        custom_fits=fits,
        days_per_week=profile.days_per_week,
        minutes_per_session=profile.minutes_per_session,
        pro=await pro_service.is_pro(session, user_id),
    )


async def _save(session: AsyncSession, profile: Profile) -> None:
    """A changed split is a changed answer: a new block now (ADR 0017, 0043)."""
    if await plan_service.is_out_of_date(session, profile):
        await session_service.finish_open_session(session, profile.user_id)
        await plan_service.replace_if_answers_changed(session, profile)


def _set_time(profile: Profile, new_time: NewTime | None) -> None:
    """Their new time per workout, if any."""
    if new_time is not None:
        profile.minutes_per_session = new_time.minutes


async def pick(
    session: AsyncSession,
    user_id: uuid.UUID,
    split: RoutineKind | None,
    new_time: NewTime | None = None,
) -> SplitRead:
    """A ready-made split, or null for ours (free), and maybe a new time per workout (ADR
    0049). Raises SplitNotAvailableError (nothing saved)."""
    profile = await get_profile(session, user_id)
    answers = PlanAnswers.of(profile)
    if new_time is not None:
        answers = replace(answers, minutes_per_session=new_time.minutes)
    if split is not None and split not in routine_rules.split_options(answers):
        raise SplitNotAvailableError
    _set_time(profile, new_time)
    if profile.split is not split:
        await events.split_changed(session, user_id, split, None)
        profile.split = split
        # The old bro-split answer follows the pick, so "ours" never brings it back.
        profile.prefers_bro_split = split == RoutineKind.BRO_SPLIT
    await _save(session, profile)  # a new block only if the split or the time changed
    await session.commit()
    return await read_split(session, user_id)


async def save_custom(
    session: AsyncSession,
    user_id: uuid.UUID,
    days: Sequence[Sequence[SplitArea]],
    new_time: NewTime | None = None,
) -> SplitRead:
    """Their own split (Pro; the route checks), and maybe a new time per workout (ADR
    0049). Raises SplitCheckFailedError (nothing saved)."""
    profile = await get_profile(session, user_id)
    result = await check(session, profile, days, new_time)
    if not result.ok:
        raise SplitCheckFailedError(result.problems[0].text)
    stored = [[a.value for a in day] for day in _days(days)]
    _set_time(profile, new_time)
    if profile.split is not RoutineKind.CUSTOM or profile.custom_split != stored:
        await events.split_changed(session, user_id, RoutineKind.CUSTOM, stored)
        profile.split = RoutineKind.CUSTOM
        profile.custom_split = stored
        profile.prefers_bro_split = False
    await _save(session, profile)  # a new block only if the split or the time changed
    await session.commit()
    return await read_split(session, user_id)
