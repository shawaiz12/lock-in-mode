"""Picking a split (ADR 0047): a ready-made one (free) or their own (Lock In Pro).

Both are plan answers (profiles.split, profiles.custom_split): saving one starts a new block
right away, like changing any answer (ADR 0043), finishing an open workout first. Their own
split is used for blocks built while they're Pro; a block built with it keeps it.
"""

import uuid
from collections.abc import Sequence
from dataclasses import replace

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
from lock_in_mode_api.training.plan_types import TITLES, PlanAnswers


class SplitNotAvailableError(Exception):
    """Not one of their ready-made options. Callers answer 409."""


class SplitCheckFailedError(Exception):
    """Their own split fails the plan check (or is for other days). Callers answer 409."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.text = text


def _days(days: Sequence[Sequence[SplitArea]]) -> list[split_rules.Day]:
    return [split_rules.normalize(day) for day in days]


def _blocked(code: str, text: str) -> SplitCheckRead:
    return SplitCheckRead(ok=False, problems=[SplitProblem(code=code, text=text)], tips=[], week=[])


def check(profile: Profile, days: Sequence[Sequence[SplitArea]]) -> SplitCheckRead:
    """The plan check for these days, with the week the app would lay out."""
    answers = PlanAnswers.of(profile)
    normal = _days(days)
    if answers.goal not in routine_rules.SPLIT_GOALS:
        text = "Your goal sets your week. Your own split is for building muscle or strength."
        return SplitCheckRead(
            ok=False,
            problems=[SplitProblem(code="goal_sets_the_week", text=text)],
            tips=[],
            week=[],
        )
    if len(normal) != answers.days_per_week:
        text = f"You train {answers.days_per_week} days a week: plan {answers.days_per_week} days."
        return _blocked("wrong_days", text)
    result = routine_rules.check_custom(answers, normal)
    week: list[SplitWeekDay] = []
    if result.ok:
        trial = routine_rules.choose_routine(_with_custom(answers, normal), own_split=True)
        week = [
            SplitWeekDay(
                weekday=day,
                title=split_rules.title(s.areas) if s.areas else TITLES[s.kind],
                areas=list(s.areas),
            )
            for day, s in zip(trial.weekdays, trial.sessions, strict=True)
        ]
    return SplitCheckRead(
        ok=result.ok,
        problems=[SplitProblem(code=p.code, text=p.text) for p in result.problems],
        tips=list(result.tips),
        week=week,
    )


def _with_custom(answers: PlanAnswers, days: Sequence[split_rules.Day]) -> PlanAnswers:
    return replace(
        answers,
        split=RoutineKind.CUSTOM,
        custom_split=tuple(tuple(a.value for a in day) for day in days),
    )


def _options(answers: PlanAnswers) -> list[SplitOption]:
    found = []
    for kind in routine_rules.split_options(answers):
        routine = routine_rules.choose_routine(replace(answers, split=kind))
        sessions: list[SessionKind] = [s.kind for s in routine.sessions]
        found.append(SplitOption(split=kind, sessions=sessions))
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
        options=_options(answers),
        can_build=answers.goal in routine_rules.SPLIT_GOALS,
        custom=None
        if profile.custom_split is None
        else [[SplitArea(a) for a in day] for day in profile.custom_split],
        start_from=start,
        custom_fits=fits,
        days_per_week=profile.days_per_week,
        pro=await pro_service.is_pro(session, user_id),
    )


async def _save(session: AsyncSession, profile: Profile) -> None:
    """A changed split is a changed answer: a new block now (ADR 0017, 0043)."""
    if await plan_service.is_out_of_date(session, profile):
        await session_service.finish_open_session(session, profile.user_id)
        await plan_service.replace_if_answers_changed(session, profile)


async def pick(session: AsyncSession, user_id: uuid.UUID, split: RoutineKind | None) -> SplitRead:
    """A ready-made split, or null for ours (free). Raises SplitNotAvailableError."""
    profile = await get_profile(session, user_id)
    if split is not None and split not in routine_rules.split_options(PlanAnswers.of(profile)):
        raise SplitNotAvailableError
    if profile.split is not split:
        await events.split_changed(session, user_id, split, None)
        profile.split = split
        # The old bro-split answer follows the pick, so "ours" never brings it back.
        profile.prefers_bro_split = split == RoutineKind.BRO_SPLIT
        await _save(session, profile)
    await session.commit()
    return await read_split(session, user_id)


async def save_custom(
    session: AsyncSession, user_id: uuid.UUID, days: Sequence[Sequence[SplitArea]]
) -> SplitRead:
    """Their own split (Pro; the route checks). Raises SplitCheckFailedError."""
    profile = await get_profile(session, user_id)
    result = check(profile, days)
    if not result.ok:
        raise SplitCheckFailedError(result.problems[0].text)
    stored = [[a.value for a in day] for day in _days(days)]
    if profile.split is not RoutineKind.CUSTOM or profile.custom_split != stored:
        await events.split_changed(session, user_id, RoutineKind.CUSTOM, stored)
        profile.split = RoutineKind.CUSTOM
        profile.custom_split = stored
        profile.prefers_bro_split = False
        await _save(session, profile)
    await session.commit()
    return await read_split(session, user_id)
