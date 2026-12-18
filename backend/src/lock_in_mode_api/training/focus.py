"""Focus blocks (ADR 0046, Lock In Pro): the same routine, plus extra hard sets a week for
one area. Pure: no database.

A focus never changes WHAT the plan is (routine, sessions, exercises, every head still
trained); it only adds sets to the exercises that already train the focus, in the sessions
that already have them. The rules, in the order they are checked:

- Up to 6 extra sets a week (4 for beginners and low-intensity users), one at a time,
  spread over the sessions round by round, never more than 3 in one session.
- Only on build-up weeks: the recovery week stays the same lighter week.
- Never past the knowledge base's weekly volume for the level (KB section 3, "Weekly volume
  by level"): a set counts 1 for its primary muscle and 0.5 for each secondary one. The
  focus muscle stays at or under the top of its level's range; a muscle that only helps
  (triceps on a bench press) stays under the KB's hard ceiling of 20. Low-intensity and
  stay-active users keep their gentle range (6 a week), so their focus adds little or
  nothing: their limits come first.
- Never past the sets one exercise should have (KB: 2-3 beginner, 3-4 experienced).
- Never longer than the minutes they chose (KB section 9). With no room left, one set may
  move from a smaller-priority exercise of another muscle (kept at 2 or more sets), so the
  session takes the same time. With no room at all, that session adds nothing.
- Not in circuits (rounds are shared by every move) and not on the strength test's open
  sets.

.NET: a pure static class that post-processes the generator's output, like a decorator
over the block builder.
"""

import math
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import replace

from lock_in_mode_api.models.enums import FitnessLevel, Focus, Goal, MuscleGroup, WorkoutFormat
from lock_in_mode_api.training import conditioning
from lock_in_mode_api.training.plan_types import BuildInputs, ExerciseInfo, PlannedExercise, Workout
from lock_in_mode_api.training.templates import STRENGTH_KINDS
from lock_in_mode_api.training.timing import estimate_seconds, timed_seconds

G = MuscleGroup

FOCUS_GROUPS: dict[Focus, tuple[MuscleGroup, ...]] = {
    Focus.ARMS: (G.BICEPS, G.TRICEPS),
    Focus.SHOULDERS: (G.SHOULDERS,),
    Focus.CHEST: (G.CHEST,),
    Focus.BACK: (G.BACK,),
    Focus.GLUTES: (G.GLUTES,),
    Focus.LEGS: (G.QUADS, G.HAMSTRINGS),
}

EXTRA_SETS = 6  # a week
GENTLE_EXTRA_SETS = 4  # beginners and low-intensity users
SESSION_MAX_EXTRA = 3
# KB "Weekly volume by level": the top of each range, the most a muscle gets a week.
WEEKLY_CAP: dict[FitnessLevel, float] = {
    FitnessLevel.BEGINNER: 10,
    FitnessLevel.SOME_EXPERIENCE: 14,
    FitnessLevel.EXPERIENCED: 18,
}
GENTLE_WEEKLY_CAP = 6.0  # stay-active and low-intensity users: 4 to 6 sets
HELPER_CEILING = 20.0  # KB: "never above 20" hard sets a week, for any muscle
# KB "Sets per exercise", the top of each range.
EXERCISE_MAX_SETS: dict[FitnessLevel, int] = {
    FitnessLevel.BEGINNER: 3,
    FitnessLevel.SOME_EXPERIENCE: 4,
    FitnessLevel.EXPERIENCED: 5,
}
GENTLE_EXERCISE_MAX_SETS = 3
DONOR_MIN_SETS = 2  # a set moved away never leaves an exercise below this

SECONDARY_SHARE = 0.5


def _gentle(answers: BuildInputs) -> bool:
    return answers.needs_low_intensity or answers.goal == Goal.STAY_ACTIVE


def weekly_cap(answers: BuildInputs) -> float:
    return GENTLE_WEEKLY_CAP if _gentle(answers) else WEEKLY_CAP[answers.level]


def extra_target(answers: BuildInputs) -> int:
    gentle = _gentle(answers) or answers.level == FitnessLevel.BEGINNER
    return GENTLE_EXTRA_SETS if gentle else EXTRA_SETS


def exercise_max_sets(answers: BuildInputs) -> int:
    return GENTLE_EXERCISE_MAX_SETS if _gentle(answers) else EXERCISE_MAX_SETS[answers.level]


def _counts(exercise: ExerciseInfo) -> dict[MuscleGroup, float]:
    """What one set of this exercise counts for, per muscle group (KB counting rule)."""
    counts: dict[MuscleGroup, float] = {}
    known = {g.value for g in MuscleGroup}
    for name in exercise.secondary_muscles:
        if name in known:
            counts[MuscleGroup(name)] = SECONDARY_SHARE
    if exercise.primary_muscle is not None:
        counts[exercise.primary_muscle] = 1.0
    return counts


def _is_strength(exercise: PlannedExercise) -> bool:
    """Strength sets a focus may add to or move: not the test, a skill track (0048) or a
    finisher (0050)."""
    return (
        exercise.reps_in_reserve is not None
        and not exercise.test
        and exercise.track is None
        and not exercise.burnout  # a finisher (ADR 0050) is as many as they can
    )


def _counted(workout: Workout) -> bool:
    return workout.kind in STRENGTH_KINDS and workout.format != WorkoutFormat.CIRCUIT


def weekly_sets(
    week: Sequence[Workout], by_slug: Mapping[str, ExerciseInfo]
) -> defaultdict[MuscleGroup, float]:
    """Hard sets per muscle group this week (main blocks of strength sessions)."""
    total: defaultdict[MuscleGroup, float] = defaultdict(float)
    for workout in week:
        if workout.kind not in STRENGTH_KINDS:
            continue
        for planned in workout.exercises:
            info = by_slug.get(planned.slug)
            if info is None or planned.reps_in_reserve is None:
                continue
            for group, share in _counts(info).items():
                total[group] += share * planned.sets
    return total


def focus_sets(week: Sequence[Workout], focus: Focus, by_slug: Mapping[str, ExerciseInfo]) -> int:
    """Sets this week of exercises whose primary muscle is the focus."""
    groups = FOCUS_GROUPS[focus]
    return sum(
        planned.sets
        for workout in week
        if workout.kind in STRENGTH_KINDS
        for planned in workout.exercises
        if planned.reps_in_reserve is not None
        and (info := by_slug.get(planned.slug)) is not None
        and info.primary_muscle in groups
    )


def _retime(workout: Workout, main: list[PlannedExercise]) -> Workout:
    """The same sums as sessions.build_session, for the changed main block."""
    main_seconds = estimate_seconds(main, workout.format) + timed_seconds(workout.finisher)
    practice = sum(e.practice_sets for e in main) * conditioning.PRACTICE_SET_SECONDS
    total = (
        timed_seconds(workout.warm_up) + practice + main_seconds + timed_seconds(workout.cool_down)
    )
    return replace(
        workout,
        exercises=tuple(main),
        main_minutes=math.ceil(main_seconds / 60),
        total_minutes=math.ceil(total / 60),
    )


def apply(
    week: Sequence[Workout],
    budgets: Sequence[float | None],
    focus: Focus,
    answers: BuildInputs,
    by_slug: Mapping[str, ExerciseInfo],
) -> list[Workout]:
    """One build-up week with the focus's extra sets. `budgets`: each workout's main-block
    seconds (None: no limit), as the builder fitted it."""
    groups = FOCUS_GROUPS[focus]
    cap = weekly_cap(answers)
    most = exercise_max_sets(answers)
    target = extra_target(answers)
    volume = weekly_sets(week, by_slug)
    mains = [list(w.exercises) for w in week]
    added: Counter[tuple[int, int]] = Counter()
    per_session: Counter[int] = Counter()
    per_group: Counter[MuscleGroup] = Counter()
    extra = 0

    def fits(index: int, main: list[PlannedExercise]) -> bool:
        budget = budgets[index]
        return budget is None or estimate_seconds(main, week[index].format) <= budget

    def room(counts: Mapping[MuscleGroup, float]) -> bool:
        return all(
            volume[g] + share <= (cap if g in groups else HELPER_CEILING)
            for g, share in counts.items()
        )

    def try_add(index: int, position: int) -> bool:
        main = mains[index]
        grown = [*main]
        grown[position] = replace(main[position], sets=main[position].sets + 1)
        if fits(index, grown):
            mains[index] = grown
            return True
        # No room: move one set from the last exercise (lowest priority) of another muscle.
        for donor in reversed(range(len(main))):
            given = main[donor]
            info = by_slug.get(given.slug)
            if (
                donor == position
                or not _is_strength(given)
                or given.sets <= DONOR_MIN_SETS
                or info is None
                or info.primary_muscle in groups
            ):
                continue
            traded = [*grown]
            traded[donor] = replace(given, sets=given.sets - 1)
            if fits(index, traded):
                for group, share in _counts(info).items():
                    volume[group] -= share
                mains[index] = traded
                return True
        return False

    progress = True
    while extra < target and progress:
        progress = False
        for index, workout in enumerate(week):
            if extra >= target:
                break
            if not _counted(workout) or per_session[index] >= SESSION_MAX_EXTRA:
                continue
            candidates = []
            for position, planned in enumerate(mains[index]):
                info = by_slug.get(planned.slug)
                if (
                    info is None
                    or info.primary_muscle not in groups
                    or not _is_strength(planned)
                    or planned.sets >= most
                ):
                    continue
                order = (added[(index, position)], per_group[info.primary_muscle], position)
                candidates.append((order, position, info))
            for _, position, info in sorted(candidates, key=lambda c: c[0]):
                counts = _counts(info)
                if not room(counts) or not try_add(index, position):
                    continue
                for group, share in counts.items():
                    volume[group] += share
                assert info.primary_muscle is not None
                per_group[info.primary_muscle] += 1
                added[(index, position)] += 1
                per_session[index] += 1
                extra += 1
                progress = True
                break

    return [
        _retime(workout, mains[index]) if per_session[index] else workout
        for index, workout in enumerate(week)
    ]
