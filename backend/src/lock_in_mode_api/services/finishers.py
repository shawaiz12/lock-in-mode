"""Build-your-own finishers (ADR 0050, Lock In Pro): reading and saving their picks.

The days are the strength days of the block they're training (as rebuild_pending builds
it), each once. Saving rebuilds the workouts still to do; a workout already started keeps
its rows. Built in only while Pro (plans.finishers_for_build); kept when Pro ends. The
rules are in training/finishers.py.
"""

import math
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import Profile
from lock_in_mode_api.models.enums import RoutineKind
from lock_in_mode_api.schemas.finishers import FinisherDay, FinisherMove, FinishersRead
from lock_in_mode_api.services import events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.training import finishers as rules
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import TITLES, PlanAnswers
from lock_in_mode_api.training.routine import Routine, choose_routine

LOW_INTENSITY = "From your safety check: no finishers, so every workout stays gentle."
NO_STRENGTH_DAYS = "Your plan has no strength days for a finisher right now."


class ProfileNotFoundError(Exception):
    """Before onboarding. Callers answer 404."""


class FinisherNotAvailableError(Exception):
    """A day that isn't in their week, or a move they can't pick there. Callers answer 409."""


async def _week(session: AsyncSession, profile: Profile) -> tuple[PlanAnswers, Routine, Picker]:
    """The week as its workouts are (re)built: the plan's answers, else the profile's."""
    plan = await plan_service.current_plan(session, profile.user_id)
    if plan is None:
        answers = PlanAnswers.of(profile)
        routine = choose_routine(
            answers, own_split=await pro_service.is_pro(session, profile.user_id)
        )
    else:
        answers = PlanAnswers.from_json(plan.generated_from)
        routine = choose_routine(answers, own_split=plan.routine_kind == RoutineKind.CUSTOM)
    library = await plan_service.exercise_library(session)
    excluded = await plan_service.excluded_of(session, profile.user_id)
    rungs = await plan_service.rungs_of(session, profile.user_id)
    return answers, routine, Picker(answers, library, rungs=rungs, excluded=excluded)


def _days(
    answers: PlanAnswers, routine: Routine, picker: Picker, saved: dict[str, str]
) -> list[FinisherDay]:
    """Each strength day of the week once (none on a low-intensity plan)."""
    if answers.needs_low_intensity:
        return []
    found: dict[str, FinisherDay] = {}
    for weekday, session in zip(routine.weekdays, routine.sessions, strict=True):
        key = rules.day_key(session)
        if key is None:
            continue
        if key in found:
            found[key].weekdays.append(weekday)
            continue
        areas = rules.day_areas(session, answers.shoulder_day)
        choices = rules.choices(picker, areas)
        pick = rules.default_move(picker, areas)
        move = saved.get(key)
        if move is not None and move not in {m.slug for m in choices}:
            move = None if pick is None else pick.slug  # as the plan builds it
        found[key] = FinisherDay(
            key=key,
            title=split_rules.title(session.areas) if session.areas else TITLES[session.kind],
            weekdays=[weekday],
            move=move,
            app_pick=None if pick is None else pick.slug,
            choices=[FinisherMove(slug=m.slug, name=m.name, hold=m.is_timed) for m in choices],
        )
    return list(found.values())


async def read_finishers(session: AsyncSession, user_id: uuid.UUID) -> FinishersRead:
    """Raises ProfileNotFoundError before onboarding."""
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ProfileNotFoundError
    answers, routine, picker = await _week(session, profile)
    days = _days(answers, routine, picker, profile.finishers or {})
    why_not = LOW_INTENSITY if answers.needs_low_intensity else None if days else NO_STRENGTH_DAYS
    return FinishersRead(
        available=why_not is None,
        why_not=why_not,
        days=days,
        sets=rules.SETS[answers.level],
        minutes=math.ceil(rules.seconds_for(answers.level) / 60),
        pro=await pro_service.is_pro(session, user_id),
    )


async def save(session: AsyncSession, user_id: uuid.UUID, picks: dict[str, str]) -> FinishersRead:
    """Their finishers (Pro; the route checks): the workouts still to do are rebuilt.
    Raises FinisherNotAvailableError (nothing saved)."""
    profile = await session.get(Profile, user_id)
    if profile is None:
        raise ProfileNotFoundError
    answers, routine, picker = await _week(session, profile)
    days = {d.key: d for d in _days(answers, routine, picker, {})}
    for key, slug in picks.items():
        day = days.get(key)
        if day is None or slug not in {m.slug for m in day.choices}:
            raise FinisherNotAvailableError
    saved = dict(sorted(picks.items())) or None
    if saved != profile.finishers:
        profile.finishers = saved
        await events.finishers_set(session, user_id, dict(picks))
        await session.flush()
        await plan_service.rebuild_pending(session, user_id)
    await session.commit()
    return await read_finishers(session, user_id)
