""" "This week is different" (ADR 0055): one week of the block, changed to fit the workouts
they can do now. Free. Their answers stay as they are, and the block goes on after it.

How it sits in the block: the workouts still waiting in the week the next one is in are set
aside (`replaced_by_fit`, parked at the end of the numbering) and the fitted ones take their
place, so every list, count and rule that walks the queue keeps working. `built_as` remembers
where each moved workout was generated, so a swap or a new rung can still rebuild it. The set
aside ones come back when they undo it, which they can until the first fitted workout starts.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Plan,
    PlannedWorkout,
    PlannedWorkoutExercise,
    Profile,
    SetLog,
    User,
    WorkoutSession,
)
from lock_in_mode_api.models.enums import (
    FitSplit,
    RoutineKind,
    SessionKind,
    SplitArea,
    WorkoutStatus,
)
from lock_in_mode_api.schemas.plan import PlanRead
from lock_in_mode_api.schemas.this_week import (
    ThisWeekRead,
    ThisWeekWrite,
    WeekChoice,
    WeekOption,
    WeekSession,
)
from lock_in_mode_api.services import events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import week as week_service
from lock_in_mode_api.training import fit as rules
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training import week as week_rules
from lock_in_mode_api.training.plan_types import PlanAnswers
from lock_in_mode_api.training.routine import choose_routine

PARKED = 1000  # set-aside workouts are numbered from here: a block has 30 at most
SHIFT = 5000  # moves rows out of the way so (plan, position) stays unique


class WeekDoesntFitError(Exception):
    """More workouts than the week can hold, or not one of its options. Callers answer 409."""


class WeekStartedError(Exception):
    """A workout of the changed week is started or done: no way back. Callers answer 409."""


# --- what this week looks like so far ----------------------------------------------------


@dataclass(frozen=True)
class _SoFar:
    """The calendar week it's about, and what was already trained in it."""

    week_start: date
    room: rules.Room
    done: int
    trained: tuple[SplitArea, ...]


def _areas(kind: SessionKind, plan: Plan, workout: PlannedWorkout) -> split_rules.Day:
    """What a workout trained, as areas. A day of their own split or of "what's left" is
    looked up where it was built from."""
    answers = PlanAnswers.from_json(plan.generated_from)
    if kind != SessionKind.CUSTOM:
        if kind in split_rules.DEEP_KINDS:
            return split_rules.deep_areas(kind, answers.shoulder_day)
        return split_rules.areas_of(kind)
    if workout.fitted is not None:
        week = rules.FittedWeek.from_json(workout.fitted)
        sessions = rules.week(answers, week.workouts, week.split, week.trained).sessions
        index: int = workout.fitted["index"]
        return sessions[index].areas
    own = choose_routine(answers, own_split=plan.routine_kind == RoutineKind.CUSTOM).sessions
    return own[((workout.built_as or workout.position) - 1) % len(own)].areas


async def _clock(session: AsyncSession, user_id: uuid.UUID) -> tuple[datetime, ZoneInfo]:
    """The database's now, and the zone their week runs in. (Tests set the day here.)"""
    zone_name = await session.scalar(select(User.time_zone).where(User.id == user_id))
    now: datetime | None = await session.scalar(select(func.now()))
    assert now is not None
    return now, ZoneInfo(zone_name or "UTC")


async def _so_far(session: AsyncSession, user_id: uuid.UUID) -> _SoFar:
    now, zone = await _clock(session, user_id)
    today = now.astimezone(zone).date()
    monday = week_rules.monday(today)
    rows = (
        await session.execute(
            select(WorkoutSession.finished_at, PlannedWorkout, Plan)
            .join(PlannedWorkout, PlannedWorkout.id == WorkoutSession.planned_workout_id)
            .join(Plan, Plan.id == PlannedWorkout.plan_id)
            .where(
                WorkoutSession.user_id == user_id,
                # A cheap first cut; the exact week is checked below on their calendar.
                WorkoutSession.finished_at > now - timedelta(days=9),
                exists().where(SetLog.session_id == WorkoutSession.id),
            )
        )
    ).all()
    this_week = [
        (at.astimezone(zone).date(), workout, plan)
        for at, workout, plan in rows
        if at is not None and week_rules.local_monday(at, zone) == monday
    ]
    room = rules.room(
        today, done=len(this_week), trained_today=any(day == today for day, _, _ in this_week)
    )
    if room.next_week:
        return _SoFar(monday + timedelta(weeks=1), room, 0, ())
    trained = {a for _, workout, plan in this_week for a in _areas(workout.kind, plan, workout)}
    return _SoFar(monday, room, len(this_week), split_rules.normalize(list(trained)))


# --- the picker screen ---------------------------------------------------------------------


@dataclass(frozen=True)
class _Now:
    """The current block and the week of it the next workout is in."""

    plan: Plan
    upcoming: PlannedWorkout
    waiting: list[PlannedWorkout]  # still to do in that week, in order
    started: bool  # a workout is open


async def _now(session: AsyncSession, user_id: uuid.UUID, *, lock: bool = False) -> _Now:
    if lock:  # two taps at once: the second waits, then sees the first one's week
        await session.execute(
            select(Plan.id)
            .where(Plan.user_id == user_id, Plan.ended_at.is_(None))
            .with_for_update()
        )
    plan = await plan_service.current_plan(session, user_id)
    if plan is None:
        raise plan_service.PlanNotFoundError
    queue = await plan_service.queue_of(session, plan)
    if queue.upcoming is None:
        raise plan_service.BlockCompleteError
    waiting = [
        w
        for w in plan.workouts
        if w.status == WorkoutStatus.PENDING and w.week == queue.upcoming.week
    ]
    return _Now(plan, queue.upcoming, waiting, bool(queue.started))


def _can_undo(now: _Now) -> bool:
    """Changed, and the whole changed week is still waiting."""
    changed = [
        w
        for w in plan_service.listed(now.plan)
        if w.week == now.upcoming.week and w.fitted is not None
    ]
    return (
        bool(changed)
        and not now.started
        and all(w.status == WorkoutStatus.PENDING for w in changed)
    )


def _fitted(so_far: _SoFar, workouts: int, split: FitSplit) -> rules.FittedWeek:
    return rules.FittedWeek(
        week_start=so_far.week_start,
        target=so_far.done + workouts,
        workouts=workouts,
        split=split,
        trained=so_far.trained,
    )


async def read(session: AsyncSession, user_id: uuid.UUID) -> ThisWeekRead:
    """Raises PlanNotFoundError, or BlockCompleteError when there is no week to change."""
    now = await _now(session, user_id)
    so_far = await _so_far(session, user_id)
    builder = await plan_service.WeekBuilder.load(session, now.plan)
    recovery = now.upcoming.recovery
    choices = []
    for workouts in range(1, so_far.room.most + 1):
        found = []
        for split in rules.options(builder.answers, workouts, so_far.trained):
            week = builder.build(_fitted(so_far, workouts, split), recovery=recovery)
            sessions = [WeekSession(title=w.title, minutes=w.total_minutes) for w in week]
            found.append(WeekOption(split=split, sessions=sessions))
        choices.append(WeekChoice(workouts=workouts, options=found))
    fitted = now.upcoming.fitted
    usual = await session.scalar(select(Profile.days_per_week).where(Profile.user_id == user_id))
    planned = await week_service.planned_in(session, user_id, so_far.week_start)
    assert usual is not None and planned is not None  # a plan needs a profile
    return ThisWeekRead(
        week_start=so_far.week_start,
        next_week=so_far.room.next_week,
        done=so_far.done,
        planned=planned,
        usual=usual,
        split=None if fitted is None else rules.FittedWeek.from_json(fitted).split,
        can_undo=_can_undo(now),
        choices=choices,
    )


# --- changing the week ----------------------------------------------------------------------


async def _make_room(session: AsyncSession, plan_id: uuid.UUID, after: int, by: int) -> None:
    """Later workouts move by `by` places: first far away, then to their new place, so no
    two ever share one. Each remembers where it was built (`built_as`)."""
    if by == 0:
        return
    later = (PlannedWorkout.plan_id == plan_id, PlannedWorkout.position > after)
    await session.execute(
        update(PlannedWorkout)
        .where(*later, PlannedWorkout.position < PARKED)
        .values(
            built_as=func.coalesce(PlannedWorkout.built_as, PlannedWorkout.position),
            position=PlannedWorkout.position + SHIFT,
        )
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        update(PlannedWorkout)
        .where(PlannedWorkout.plan_id == plan_id, PlannedWorkout.position > SHIFT)
        .values(position=PlannedWorkout.position - SHIFT + by)
        .execution_options(synchronize_session=False)
    )


async def _drop(session: AsyncSession, workouts: list[PlannedWorkout]) -> None:
    await session.execute(
        delete(PlannedWorkout)
        .where(PlannedWorkout.id.in_([w.id for w in workouts]))
        .execution_options(synchronize_session=False)
    )


async def _has_test(session: AsyncSession, workouts: list[PlannedWorkout]) -> bool:
    """The strength test is waiting in one of these: the fitted week gets it instead."""
    return bool(
        await session.scalar(
            select(
                exists().where(
                    PlannedWorkoutExercise.planned_workout_id.in_([w.id for w in workouts]),
                    PlannedWorkoutExercise.is_test,
                )
            )
        )
    )


async def change(session: AsyncSession, user_id: uuid.UUID, body: ThisWeekWrite) -> PlanRead:
    """Swap what's left of this week for `body.workouts` workouts. Raises PlanNotFoundError,
    BlockCompleteError, SessionInProgressError, WeekDoesntFitError (nothing saved)."""
    now = await _now(session, user_id, lock=True)
    if now.started:
        raise plan_service.SessionInProgressError
    so_far = await _so_far(session, user_id)
    builder = await plan_service.WeekBuilder.load(session, now.plan)
    if body.workouts > so_far.room.most:
        raise WeekDoesntFitError
    options = rules.options(builder.answers, body.workouts, so_far.trained)
    split = body.split or options[0]
    if split not in options:
        raise WeekDoesntFitError
    week = _fitted(so_far, body.workouts, split)
    recovery, number = now.upcoming.recovery, now.upcoming.week
    built = builder.build(week, recovery=recovery, with_test=await _has_test(session, now.waiting))

    plan_id = now.plan.id
    first, last = now.waiting[0].position, now.waiting[-1].position
    changed_before = [w for w in now.waiting if w.fitted is not None]
    set_aside = [w.id for w in now.waiting if w.fitted is None]
    await _drop(session, changed_before)  # changed again: only the first swap sets aside
    built_as = func.coalesce(PlannedWorkout.built_as, PlannedWorkout.position)
    await session.execute(
        update(PlannedWorkout)
        .where(PlannedWorkout.id.in_(set_aside))
        .values(
            status=WorkoutStatus.REPLACED_BY_FIT,
            status_changed_at=func.now(),
            built_as=built_as,
            position=PARKED + built_as,
        )
        .execution_options(synchronize_session=False)
    )
    await _make_room(session, plan_id, last, len(built) - (last - first + 1))
    session.add_all(
        PlannedWorkout(
            plan_id=plan_id,
            position=first + index,
            week=number,
            kind=workout.kind,
            letter=workout.letter,
            title=workout.title,
            format=workout.format,
            recovery=recovery,
            main_minutes=workout.main_minutes,
            total_minutes=workout.total_minutes,
            fitted=week.to_json(index),
            exercises=builder.rows(workout),
        )
        for index, workout in enumerate(built)
    )
    await events.week_fitted(
        session, user_id, workouts=body.workouts, split=split, done=so_far.done
    )
    await session.commit()
    return await plan_service.get_current_plan(session, user_id)


async def undo(session: AsyncSession, user_id: uuid.UUID) -> PlanRead:
    """Back to the normal week. Nothing changed: nothing happens. Raises WeekStartedError once
    a workout of the changed week was started, done or skipped."""
    now = await _now(session, user_id, lock=True)
    if now.upcoming.fitted is None:
        return await plan_service.get_current_plan(session, user_id)
    if not _can_undo(now):
        raise WeekStartedError
    plan_id, number = now.plan.id, now.upcoming.week
    first, last = now.waiting[0].position, now.waiting[-1].position
    back = sorted(
        (
            w
            for w in now.plan.workouts
            if w.week == number and w.status == WorkoutStatus.REPLACED_BY_FIT
        ),
        key=lambda w: w.position,
    )
    places = {w.id: first + index for index, w in enumerate(back)}
    await _drop(session, now.waiting)
    await _make_room(session, plan_id, last, len(back) - (last - first + 1))
    for workout_id, position in places.items():
        await session.execute(
            update(PlannedWorkout)
            .where(PlannedWorkout.id == workout_id)
            .values(status=WorkoutStatus.PENDING, status_changed_at=None, position=position)
            .execution_options(synchronize_session=False)
        )
    # An exercise swapped out while the changed week was up stays out of these too.
    session.expire_all()
    await plan_service.rebuild_pending(session, user_id)
    await session.commit()
    return await plan_service.get_current_plan(session, user_id)
