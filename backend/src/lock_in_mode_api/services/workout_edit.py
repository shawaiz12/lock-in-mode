"""Changing a workout yourself (ADR 0057): reading the edit screen, checking, saving and
undoing. The rules are in training/customize.py.

Two ways to save:
- **This workout** (free once a month, ADR 0061; no limit with Pro): the rows are replaced
  and the workout is marked `edited`, so a rebuild leaves it alone. Reps or seconds they typed
  are marked `typed`: shown exactly as typed, and no step in their progress, or 3-5 heavy reps
  today would set the weight for next week's 8-12.
- **Every week** (Pro): saved per day on the profile, and the workouts still to do are rebuilt
  with it. Numbers they changed become the exercise's new starting point; progress goes on
  from there.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, replace

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from lock_in_mode_api.models import (
    Exercise,
    ExerciseTarget,
    Plan,
    PlannedWorkout,
    PlannedWorkoutExercise,
    Profile,
)
from lock_in_mode_api.models.enums import MuscleHead, WorkoutFormat, WorkoutPart, WorkoutStatus
from lock_in_mode_api.schemas.exercise import ExerciseRef
from lock_in_mode_api.schemas.plan import PlannedExerciseRead, WorkoutDetail
from lock_in_mode_api.schemas.workout_edit import (
    EditCheckRead,
    EditChoice,
    EditItem,
    EditTrains,
    WorkoutEditRead,
)
from lock_in_mode_api.services import customizing, events
from lock_in_mode_api.services import plans as plan_service
from lock_in_mode_api.services import pro as pro_service
from lock_in_mode_api.training import customize as rules
from lock_in_mode_api.training import sessions
from lock_in_mode_api.training.exercise_rules import cautions
from lock_in_mode_api.training.focus import weekly_cap
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import PlanAnswers, PlannedExercise, Workout

DONE = "This workout is done or skipped."
NOT_STRENGTH = "Cardio, HIIT and mobility days run on a timer, so they stay as they are."
RECOVERY = "This is your lighter week. Changes here are for this workout only."
COMEBACK = "You’re easing back in. Changes here are for this workout only."
TEST = "This is your strength test. Changes here are for this workout only."
THIS_WEEK = "This week is a one-off. Changes here are for this workout only."


class NotEditableError(Exception):
    """Done, or not a strength day. Callers answer 409."""


class EditNotPossibleError(Exception):
    """What they sent doesn't work for this workout; the message says why. Callers answer 409."""


class ProNeededError(Exception):
    """Keeping it every week is Lock In Pro. Callers answer 403."""


class CantKeepError(Exception):
    """This workout isn't one to keep every week. Callers answer 409."""


@dataclass(frozen=True)
class Opened:
    """A workout of the current block, with everything the rules need."""

    plan: Plan
    workout: PlannedWorkout
    answers: PlanAnswers
    library: list[Exercise]
    picker: Picker
    comeback: tuple[int, int] | None
    kept: rules.Kept

    @property
    def main(self) -> list[PlannedWorkoutExercise]:
        return [r for r in self.workout.exercises if r.part == WorkoutPart.MAIN]

    @property
    def day(self) -> str:
        w = self.workout
        return rules.day_key(w.kind, w.letter, w.title)

    @property
    def circuit(self) -> bool:
        return self.workout.format == WorkoutFormat.CIRCUIT

    def why_not(self) -> str | None:
        if self.workout.status != WorkoutStatus.PENDING:
            return DONE
        return None if rules.can_change(self.workout.kind) else NOT_STRENGTH

    def why_not_keep(self) -> str | None:
        if self.workout.recovery:
            return RECOVERY
        if self.comeback is not None:
            return COMEBACK
        if any(row.is_test for row in self.main):
            return TEST
        return THIS_WEEK if self.workout.fitted is not None else None


async def open_workout(
    session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID, *, live: bool = False
) -> Opened:
    """Raises WorkoutNotFoundError (not theirs, or an old block's), SessionInProgressError.
    `live`: changing it while they train is what this is for (services/live_change.py)."""
    plan = await plan_service.current_plan(session, user_id)
    queue = None if plan is None else await plan_service.queue_of(session, plan)
    workout = await plan_service.load_workout(session, user_id, workout_id, lock=True)
    if plan is None or queue is None or workout.plan_id != plan.id:
        raise plan_service.WorkoutNotFoundError
    if workout.id in queue.started and not live:
        raise plan_service.SessionInProgressError
    answers = PlanAnswers.from_json(plan.generated_from)
    library = await plan_service.exercise_library(session)
    picker = Picker(
        answers,
        library,
        plan.block_number,
        await plan_service.rungs_of(session, user_id),
        await plan_service.excluded_of(session, user_id),
    )
    if live and (queue.upcoming is None or queue.upcoming.id != workout.id):
        raise plan_service.NotNextWorkoutError
    return Opened(
        plan,
        workout,
        answers,
        library,
        picker,
        queue.weeks.get(workout.id),
        await plan_service.kept_for_build(session, user_id),
    )


# --- numbers: what the plan holds, and what they see ----------------------------------------


def seen_as(
    planned: PlannedExercise,
    exercise: Exercise,
    now: Opened,
    showing: plan_service.Showing,
) -> PlannedExerciseRead:
    """What the app would show for these planned numbers, their progress on top."""
    row = PlannedWorkoutExercise(
        id=uuid.uuid4(),
        part=WorkoutPart.MAIN,
        exercise_id=exercise.id,
        exercise=exercise,
        sets=planned.sets,
        reps_min=planned.reps_min,
        reps_max=planned.reps_max,
        seconds=planned.seconds,
        rest_seconds=planned.rest_seconds,
        reps_in_reserve=planned.reps_in_reserve,
        effort=planned.effort,
        group_number=0,
        practice_sets=0,
        is_test=planned.test,
        skill_track=planned.track,
        is_burnout=planned.burnout,
        swapped_out=False,
        typed=planned.typed,
        own_pick=planned.own_pick,
        added=False,
    )
    return plan_service.exercise_read(row, now.workout, showing)


type _Numbers = tuple[int, int | None, int | None, int | None]


def _numbers(e: EditItem | PlannedExerciseRead | PlannedExercise) -> _Numbers:
    return e.sets, e.reps_min, e.reps_max, e.seconds


def suggested(now: Opened, exercise: Exercise) -> PlannedExercise:
    """The plan's numbers for an exercise they add. In a circuit it joins the rounds."""
    planned = sessions.suggest(now.answers, exercise, now.workout.recovery)
    if now.circuit and now.main:
        planned = replace(planned, sets=now.main[0].sets, rest_seconds=now.main[0].rest_seconds)
    return replace(planned, group=-1, own_pick=True)


@dataclass(frozen=True)
class _Line:
    """One exercise as they want it: the numbers to plan, and the numbers they typed."""

    exercise: Exercise
    planned: PlannedExercise
    typed: PlannedExercise
    changed: bool  # they set its numbers themselves


def _line(
    item: EditItem,
    row: PlannedWorkoutExercise | None,
    exercise: Exercise,
    now: Opened,
    showing: plan_service.Showing,
) -> _Line:
    """Untouched numbers keep following their progress. Another number of sets moves the
    plan's own number, so progress stays on top. Anything else is taken as typed."""
    if row is not None and row.exercise_id == exercise.id:
        planned = plan_service.as_planned(row)
    else:
        planned = suggested(now, exercise)
        if row is not None:
            planned = replace(planned, group=row.group_number)
    planned = replace(planned, rest_seconds=item.rest_seconds)
    seen = seen_as(planned, exercise, now, showing)
    typed = replace(
        planned,
        sets=item.sets,
        reps_min=item.reps_min,
        reps_max=item.reps_max,
        seconds=item.seconds,
    )
    if _numbers(seen) == _numbers(item):
        return _Line(exercise, planned, typed, planned.typed)
    if _numbers(seen)[1:] == _numbers(item)[1:]:
        shifted = replace(planned, sets=planned.sets + item.sets - seen.sets)
        if shifted.sets >= 1 and seen_as(shifted, exercise, now, showing).sets == item.sets:
            return _Line(exercise, shifted, typed, planned.typed)
    return _Line(exercise, replace(typed, typed=True), typed, True)


def _lines(now: Opened, items: Sequence[EditItem], showing: plan_service.Showing) -> list[_Line]:
    """Raises EditNotPossibleError with the reason, in words for the screen."""
    rows = {row.id: row for row in now.main}
    by_id = {e.id: e for e in now.library}
    allowed = rules.choosable(now.answers, now.library, now.picker.excluded)
    lines = []
    for item in items:
        row = None
        if item.planned_exercise_id is not None:
            row = rows.pop(item.planned_exercise_id, None)
            if row is None:
                raise EditNotPossibleError("This workout changed since you opened it")
        exercise = by_id.get(item.exercise_id)
        if row is not None and rules.locked(plan_service.as_planned(row)):
            if exercise is None or row.exercise_id != exercise.id:
                raise EditNotPossibleError(f"{row.exercise.name} has to stay in this workout")
            planned = plan_service.as_planned(row)
            lines.append(_Line(exercise, planned, planned, False))
            continue
        same = row is not None and exercise is not None and row.exercise_id == exercise.id
        if exercise is None or (exercise.slug not in allowed and not same):
            raise EditNotPossibleError("You can't use that exercise right now")
        if exercise.is_timed != (item.seconds is not None) or (
            not exercise.is_timed and item.reps_min is None
        ):
            wanted = "seconds" if exercise.is_timed else "reps"
            raise EditNotPossibleError(f"{exercise.name} needs {wanted}")
        lines.append(_line(item, row, exercise, now, showing))
    left_behind = [r for r in rows.values() if rules.locked(plan_service.as_planned(r))]
    if left_behind:
        raise EditNotPossibleError(f"{left_behind[0].exercise.name} has to stay in this workout")
    if now.circuit and len({line.typed.sets for line in lines}) > 1:
        raise EditNotPossibleError("In a circuit everyone does the same number of rounds")
    return lines


def _as_workout(now: Opened, seen: bool, showing: plan_service.Showing) -> Workout:
    """The workout as saved. `seen`: with the numbers the app shows."""
    w = now.workout
    main = []
    for row in now.main:
        planned = plan_service.as_planned(row)
        if seen:
            planned = replace(planned, sets=plan_service.exercise_read(row, w, showing).sets)
        main.append(planned)

    def part(which: WorkoutPart) -> tuple[PlannedExercise, ...]:
        return tuple(plan_service.as_planned(r) for r in w.exercises if r.part == which)

    return Workout(
        kind=w.kind,
        letter=w.letter,
        title=w.title,
        format=w.format,
        exercises=tuple(main),
        main_minutes=w.main_minutes,
        warm_up=part(WorkoutPart.WARM_UP),
        finisher=part(WorkoutPart.FINISHER),
        cool_down=part(WorkoutPart.COOL_DOWN),
        total_minutes=w.total_minutes,
        recovery=w.recovery,
    )


def _built(
    now: Opened, lines: Sequence[_Line], showing: plan_service.Showing
) -> tuple[Workout, Workout]:
    """The changed workout: (as planned, to save; as they typed it, for the minutes)."""
    fmt = now.workout.format
    before = _as_workout(now, False, showing)
    typed = sessions.with_main(
        now.answers, before, rules.arrange([line.typed for line in lines], fmt), now.picker
    )
    planned = rules.arrange([line.planned for line in lines], fmt)
    main = tuple(
        replace(p, practice_sets=t.practice_sets)
        for p, t in zip(planned, typed.exercises, strict=True)
    )
    return replace(typed, exercises=main), typed


# --- the edit screen ------------------------------------------------------------------------


async def showing_of(session: AsyncSession, now: Opened) -> plan_service.Showing:
    allowed = rules.choosable(now.answers, now.library, now.picker.excluded)
    ids = [e.id for e in now.library if e.slug in allowed]
    return await plan_service.showing_for(session, now.workout, now.comeback, also=ids)


def choices_of(now: Opened, showing: plan_service.Showing) -> list[EditChoice]:
    allowed = rules.choosable(now.answers, now.library, now.picker.excluded)
    found = []
    for exercise in now.library:
        if exercise.slug not in allowed:
            continue
        planned = suggested(now, exercise)
        seen = seen_as(planned, exercise, now, showing)
        found.append(
            EditChoice(
                exercise=ExerciseRef.model_validate(exercise),
                muscle=exercise.primary_muscle,
                heads=[MuscleHead(head) for head in exercise.targets],
                movement=exercise.movement_slot,
                is_timed=exercise.is_timed,
                hard=rules.is_hard(now.answers, exercise),
                cautions=cautions(exercise, now.answers),
                sets=seen.sets,
                reps_min=seen.reps_min,
                reps_max=seen.reps_max,
                seconds=seen.seconds,
                rest_seconds=planned.rest_seconds,
            )
        )
    best = {e.id: -(e.effectiveness or 0) for e in now.library}
    return sorted(
        found,
        key=lambda c: (
            bool(c.cautions),
            c.hard,
            best[c.exercise.id],
            c.exercise.difficulty,
            c.exercise.name,
        ),
    )


def trains(now: Opened) -> list[EditTrains]:
    """What each exercise in the main block trains: the picker offers the same muscles first,
    also for one that isn't in `choices` (it hurt, or their kit changed)."""
    return [
        EditTrains(
            exercise_id=row.exercise_id,
            muscle=row.exercise.primary_muscle,
            heads=[MuscleHead(head) for head in row.exercise.targets],
            movement=row.exercise.movement_slot,
        )
        for row in now.main
        if not row.swapped_out
    ]


async def read(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> WorkoutEditRead:
    now = await open_workout(session, user_id, workout_id)
    why_not = now.why_not()
    why_not_keep = now.why_not_keep()
    choices = [] if why_not else choices_of(now, await showing_of(session, now))
    return WorkoutEditRead(
        can_edit=why_not is None,
        why_not=why_not,
        day=now.workout.title,
        can_keep=why_not is None and why_not_keep is None,
        why_not_keep=why_not_keep,
        pro=await pro_service.is_pro(session, user_id),
        edited=now.workout.edited,
        kept=now.day in now.kept,
        circuit=now.circuit,
        trains=trains(now),
        choices=choices,
    )


async def check(
    session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID, items: Sequence[EditItem]
) -> EditCheckRead:
    """The minutes and friendly notes for what's on the screen. Saves nothing."""
    now = await open_workout(session, user_id, workout_id)
    if now.why_not() is not None:
        raise NotEditableError
    showing = await showing_of(session, now)
    _, typed = _built(now, _lines(now, items, showing), showing)
    # Measured the same way, with the sets their progress added: those are no change of theirs.
    seen = _as_workout(now, True, showing)
    before = sessions.with_main(now.answers, seen, seen.exercises, now.picker)
    return EditCheckRead(
        minutes=typed.total_minutes,
        tips=rules.tips(
            before,
            typed,
            {e.slug: e for e in now.library},
            now.answers.minutes_per_session,
            weekly_cap(now.answers),
        ),
    )


# --- saving and undoing -----------------------------------------------------------------------


async def save(
    session: AsyncSession,
    user_id: uuid.UUID,
    workout_id: uuid.UUID,
    items: Sequence[EditItem],
    *,
    every_week: bool,
) -> WorkoutDetail:
    now = await open_workout(session, user_id, workout_id)
    if now.why_not() is not None:
        raise NotEditableError
    if every_week:
        if not await pro_service.is_pro(session, user_id):
            raise ProNeededError
        if now.why_not_keep() is not None:
            raise CantKeepError
    showing = await showing_of(session, now)
    lines = _lines(now, items, showing)
    if every_week:
        await _keep(session, user_id, now, lines)
    else:
        await customizing.use(session, user_id, now.workout)
        planned, _ = _built(now, lines, showing)
        await plan_service.set_exercises(
            session, now.workout, planned, {e.slug: e.id for e in now.library}
        )
        now.workout.edited = True
    await events.workout_edited(
        session, user_id, day=now.day, every_week=every_week, exercises=len(lines)
    )
    await session.commit()
    return await plan_service.get_workout(session, user_id, workout_id)


async def _keep(
    session: AsyncSession, user_id: uuid.UUID, now: Opened, lines: Sequence[_Line]
) -> None:
    """Save it for the day and rebuild the workouts still to do. Where they set the numbers
    themselves, those are the new start: the extra or missing set, the rep nudge and the
    longer hold on top of the old ones go. The suggested weight stays."""
    mine = [line for line in lines if not rules.locked(line.planned)]
    if not mine:
        raise EditNotPossibleError("Keep at least one exercise of your own in it")
    fresh = [line.exercise.id for line in mine if line.changed]
    await session.execute(
        update(ExerciseTarget)
        .where(ExerciseTarget.user_id == user_id, ExerciseTarget.exercise_id.in_(fresh))
        .values(set_change=0, reps_bonus=0, seconds=None, short_runs=0)
    )
    arranged = rules.arrange([line.planned for line in mine], now.workout.format)
    profile = await session.get(Profile, user_id)
    assert profile is not None  # a plan needs a profile
    saved = dict(profile.kept_workouts or {})
    saved[now.day] = [rules.Item.of(e).to_json() for e in arranged]
    profile.kept_workouts = saved
    now.workout.edited = False
    await session.flush()
    await plan_service.rebuild_pending(session, user_id)


async def undo(session: AsyncSession, user_id: uuid.UUID, workout_id: uuid.UUID) -> WorkoutDetail:
    """One step back: this workout's own change if it has one, else the way this day is kept
    every week. (Kept days wait on the profile when Pro ends: those are never touched.)"""
    now = await open_workout(session, user_id, workout_id)
    if now.workout.status != WorkoutStatus.PENDING:
        raise NotEditableError
    if now.workout.edited:
        now.workout.edited = False
        now.workout.free_change_at = None  # not used after all (ADR 0061)
    elif now.day in now.kept:
        profile = await session.get(Profile, user_id)
        assert profile is not None
        saved = dict(profile.kept_workouts or {})
        del saved[now.day]
        profile.kept_workouts = saved or None
    await session.flush()
    await plan_service.rebuild_pending(session, user_id)
    await session.commit()
    return await plan_service.get_workout(session, user_id, workout_id)
