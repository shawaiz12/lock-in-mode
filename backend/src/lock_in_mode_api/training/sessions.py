"""Stage 2 of the plan generator: build every workout of a block (ADR 0015, 0016, 0017).

routine (stage 1) + exercise library -> workouts with warm-up, main block, finisher and
cool-down, fitted to the user's minutes. Pure: no database. Rules: KB sections 2 (first
workout test), 3 (training variables), 5 (templates), 7 (HIIT and cardio), 8 (warm-up and
cool-down), 9 (fitting the session length) and 10 (the recovery week); rotation: ADR 0014.
"""

import math
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

from lock_in_mode_api.models.enums import (
    ExerciseType,
    FitnessLevel,
    Focus,
    Goal,
    MovementSlot,
    MuscleGroup,
    SessionKind,
    SkillTrack,
    WorkoutFormat,
)
from lock_in_mode_api.training import conditioning
from lock_in_mode_api.training import finishers as finisher_rules
from lock_in_mode_api.training import focus as focus_rules
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training import tracks as tracks_rules
from lock_in_mode_api.training.picker import Picker
from lock_in_mode_api.training.plan_types import (
    MAIN_BLOCK_MINUTES,
    NO_LIMIT_SPLIT,
    RECOVERY_EFFORT_DROP,
    RECOVERY_MIN_EFFORT,
    RECOVERY_REPS_IN_RESERVE,
    SESSION_SPLIT,
    TITLES,
    BuildInputs,
    ExerciseInfo,
    PlannedExercise,
    Workout,
    is_weighted,
)
from lock_in_mode_api.training.routine import PlannedSession, Routine
from lock_in_mode_api.training.templates import STRENGTH_KINDS, Slot, template
from lock_in_mode_api.training.timing import estimate_seconds, timed_seconds

__all__ = ["MAIN_BLOCK_MINUTES", "PlannedExercise", "Workout", "as_test_workout", "build_block"]

S = SessionKind
M = MovementSlot

MIN_SETS = 2
PROTECTED_SLOTS = 3  # never drop the first three slots: they are the session
TRACK_MAX_DROPPED = 2  # skill track sets may take the place of 2 moves a workout at most
HARD_BODYWEIGHT = 4  # difficulty from which a bodyweight move counts as heavy

# First workout: the KB section 2 test moves. Bodyweight users do these exact moves with
# an open target; the results place them on each ladder. Weighted lifts: pick a weight.
TEST_MOVES = {
    M.HORIZONTAL_PUSH: "push-up",
    M.SQUAT: "bodyweight-squat",
    M.BRACE: "plank",
    M.VERTICAL_PULL: "pull-up",
}
CARDIO_FORMATS = {
    S.HIIT: WorkoutFormat.INTERVALS,
    S.STEADY_CARDIO: WorkoutFormat.CONTINUOUS,
    S.LONG_CARDIO: WorkoutFormat.CONTINUOUS,
    S.EASY_CARDIO: WorkoutFormat.CONTINUOUS,
    S.MOBILITY: WorkoutFormat.FLOW,
}


# --- sets, reps, rest and effort (KB section 3) --------------------------------------


@dataclass(frozen=True)
class _Numbers:
    sets: int
    reps: tuple[int, int]
    rest: int
    rest_floor: int
    rir: int


def _numbers(answers: BuildInputs, slot: Slot, exercise: ExerciseInfo, lead: bool) -> _Numbers:
    goal, level = answers.goal, answers.level
    beginner = level == FitnessLevel.BEGINNER
    small = exercise.exercise_type == ExerciseType.ISOLATION or not slot.main
    weighted = is_weighted(exercise)

    if answers.needs_low_intensity or goal == Goal.STAY_ACTIVE or slot.light or beginner:
        sets = MIN_SETS
    elif goal in (Goal.LOSE_FAT, Goal.STAMINA):
        sets = 2 if small else 3
    elif goal == Goal.STRENGTH:
        sets = 3 if small else 4
    elif small:
        sets = 3 if level == FitnessLevel.EXPERIENCED else 2
    else:
        sets = 4 if lead and level == FitnessLevel.EXPERIENCED else 3
    if slot.sets is not None and not answers.needs_low_intensity and not slot.light:
        sets = slot.sets  # ADR 0049: area-by-area days, every level (beginners lift lighter)

    match goal:
        case Goal.STRENGTH if lead and weighted:
            numbers = _Numbers(sets, (5, 8) if beginner else (3, 6), 150, 120, 2)
        case Goal.STRENGTH:
            numbers = _Numbers(sets, (8, 12) if weighted else (6, 12), 75, 60, 2)
        case Goal.LOSE_FAT:
            numbers = _Numbers(sets, (8, 15) if weighted else (10, 20), 60, 45, 2)
        case Goal.STAMINA:
            numbers = _Numbers(sets, (12, 20), 30, 15, 3)
        case Goal.STAY_ACTIVE:
            numbers = _Numbers(sets, (8, 12), 60, 45, 3)
        case _ if not weighted and exercise.difficulty >= HARD_BODYWEIGHT:
            numbers = _Numbers(sets, (6, 12), 90, 60, 2)  # pull-ups, pistols: hard already
        case _ if not weighted:  # build muscle with bodyweight or bands: more reps
            numbers = _Numbers(sets, (15, 25) if small else (10, 20), 60 if small else 90, 45, 2)
        case _:
            reps = (6, 10) if lead else (10, 15) if small else (8, 12)
            numbers = _Numbers(sets, reps, 60 if small else 90, 45 if small else 60, 2)

    rir = numbers.rir
    if beginner:
        rir = 3  # learn the form before pushing (KB section 3)
    if answers.needs_low_intensity:
        rir = 4
    return replace(numbers, rir=rir)


def _timed_seconds(answers: BuildInputs) -> int:
    if answers.goal == Goal.STAMINA:
        return 40
    return {
        FitnessLevel.BEGINNER: 25,
        FitnessLevel.SOME_EXPERIENCE: 40,
        FitnessLevel.EXPERIENCED: 50,
    }[answers.level]


def _plan_exercise(
    answers: BuildInputs, slot: Slot, exercise: ExerciseInfo, lead: bool
) -> PlannedExercise:
    numbers = _numbers(answers, slot, exercise, lead)
    timed = exercise.is_timed
    return PlannedExercise(
        slug=exercise.slug,
        name=exercise.name,
        movement=exercise.movement_slot,
        sets=numbers.sets,
        reps_min=None if timed else numbers.reps[0],
        reps_max=None if timed else numbers.reps[1],
        seconds=_timed_seconds(answers) if timed else None,
        rest_seconds=numbers.rest,
        reps_in_reserve=numbers.rir,
        rest_floor=numbers.rest_floor,
    )


# --- format and time (KB section 9) --------------------------------------------------


def workout_format(kind: SessionKind, minutes: int | None) -> WorkoutFormat:
    if kind == S.CIRCUIT or minutes == 10:
        return WorkoutFormat.CIRCUIT
    if minutes == 20:
        return WorkoutFormat.SUPERSETS
    if minutes == 30:
        return WorkoutFormat.FIRST_STRAIGHT_THEN_SUPERSETS
    return WorkoutFormat.STRAIGHT_SETS


def _group(exercises: list[PlannedExercise], fmt: WorkoutFormat) -> list[PlannedExercise]:
    """Number the groups: alone, in pairs (supersets) or all together (circuit)."""
    grouped = []
    for index, exercise in enumerate(exercises):
        match fmt:
            case WorkoutFormat.CIRCUIT:
                group = 0
            case WorkoutFormat.SUPERSETS:
                group = index // 2
            case WorkoutFormat.FIRST_STRAIGHT_THEN_SUPERSETS:
                group = 0 if index == 0 else 1 + (index - 1) // 2
            case _:
                group = index
        grouped.append(replace(exercise, group=group))
    return grouped


# --- building one session ------------------------------------------------------------


def _circuit_settings(answers: BuildInputs, kind: SessionKind) -> tuple[int, int]:
    """(rounds, rest between exercises). 10-minute circuits run without rest."""
    rounds = 2 if answers.level == FitnessLevel.BEGINNER or answers.needs_low_intensity else 3
    rest = 30 if kind == S.CIRCUIT and answers.minutes_per_session != 10 else 0
    return rounds, rest


def _fit(
    exercises: list[tuple[int, PlannedExercise]],
    fmt: WorkoutFormat,
    budget_seconds: float | None,
    set_floor: int = MIN_SETS,
) -> list[PlannedExercise]:
    """KB section 9, in order: drop slots (lowest priority first), cut sets (never below
    `set_floor`: 2, or 3 on area-by-area days, ADR 0049), shorten rests to the low end.
    The three top-priority slots are never dropped.

    `exercises` holds (keep, exercise) pairs: lower `keep` is kept longer.
    """
    protected = sorted(keep for keep, _ in exercises)[:PROTECTED_SLOTS]

    def over(items: list[PlannedExercise]) -> bool:
        if budget_seconds is None:
            return False
        return estimate_seconds(_group(items, fmt), fmt) > budget_seconds

    kept = list(exercises)
    while over([e for _, e in kept]) and len(kept) > PROTECTED_SLOTS:
        worst = max(range(len(kept)), key=lambda i: (kept[i][0] not in protected, kept[i][0]))
        del kept[worst]
    items = [e for _, e in kept]
    for index in reversed(range(len(items))):
        while over(items) and items[index].sets > set_floor:
            fewer = items[index].sets - 1
            if fmt == WorkoutFormat.CIRCUIT:  # rounds are shared by the whole circuit
                items = [replace(e, sets=fewer) for e in items]
            else:
                items[index] = replace(items[index], sets=fewer)
    for index in range(len(items)):
        if over(items):
            items[index] = replace(items[index], rest_seconds=items[index].rest_floor)
    return items


def _strength_main(
    answers: BuildInputs,
    session: PlannedSession,
    letter: str,
    picker: Picker,
    budget_seconds: float | None,
) -> tuple[list[PlannedExercise], int]:
    """The main block of a strength session: slots → picks → numbers → fitted. Also how
    much the time left out: moves dropped plus sets cut (0 = the full day)."""
    kind = session.kind
    fmt = workout_format(kind, answers.minutes_per_session)
    slots = (
        session.slots if session.slots is not None else template(kind, letter, answers.shoulder_day)
    )

    used: set[str] = set()
    required: list[tuple[int, PlannedExercise]] = []
    optional: list[tuple[Slot, ExerciseInfo]] = []
    for position, slot in enumerate(slots):
        exercise = picker.pick(slot, used)
        if exercise is None:
            continue  # nothing fits (e.g. no kit for this isolation move): skip the slot
        used.add(exercise.slug)
        if slot.optional:
            optional.append((slot, exercise))
            continue
        lead = not required if answers.goal != Goal.STRENGTH else slot.main and len(required) < 2
        keep = position if slot.keep is None else slot.keep
        required.append((keep, _plan_exercise(answers, slot, exercise, lead)))

    if fmt == WorkoutFormat.CIRCUIT:
        rounds, rest = _circuit_settings(answers, kind)
        required = [
            (keep, replace(e, sets=rounds, rest_seconds=rest, rest_floor=rest))
            for keep, e in required
        ]

    deep = any(slot.sets is not None for slot in slots) and not answers.needs_low_intensity
    floor = split_rules.MOVE_SETS if deep and fmt != WorkoutFormat.CIRCUIT else MIN_SETS
    exercises = _fit(required, fmt, budget_seconds, floor)
    fitted = {e.slug: e.sets for e in exercises}
    left_out = sum(e.sets - fitted.get(e.slug, 0) for _, e in required)
    for slot, exercise in optional:  # "(if time)" slots: always with no limit, else if they fit
        extra = _plan_exercise(answers, slot, exercise, lead=False)
        if fmt == WorkoutFormat.CIRCUIT:
            extra = replace(extra, sets=exercises[0].sets, rest_seconds=exercises[0].rest_seconds)
        candidate = [*exercises, extra]
        if (
            budget_seconds is None
            or estimate_seconds(_group(candidate, fmt), fmt) <= budget_seconds
        ):
            exercises = candidate
    return _group(exercises, fmt), left_out


def _as_test(exercise: PlannedExercise, picker: Picker) -> PlannedExercise:
    """First workout: an open target that places the user on the ladder (KB section 2).

    Bodyweight: swap in the standard test move (push-up, squat, plank, pull-up) if it is
    safe for them, with no rep target: "as many as you can with good form, stop with 2
    left". Weighted lifts keep their reps: "pick a weight you can lift with 3 left".
    """
    chosen = picker.by_slug.get(exercise.slug)
    if chosen is not None and is_weighted(chosen):
        return replace(exercise, test=True)
    test_move = picker.by_slug.get(TEST_MOVES[exercise.movement])
    if test_move is not None:
        exercise = replace(exercise, slug=test_move.slug, name=test_move.name)
    return replace(exercise, reps_min=None, reps_max=None, seconds=None, test=True)


def _mark_tests(main: list[PlannedExercise], picker: Picker) -> list[PlannedExercise]:
    """Test each movement once; never swap in a move the workout already has. A skill
    track's practice sets are never the test (ADR 0048)."""
    tested: set[MovementSlot] = set()
    slugs = {e.slug for e in main}
    marked = []
    for exercise in main:
        if (
            exercise.track is None
            and exercise.movement in TEST_MOVES
            and exercise.movement not in tested
        ):
            test = _as_test(exercise, picker)
            if test.slug == exercise.slug or test.slug not in slugs:
                tested.add(exercise.movement)
                slugs.add(test.slug)
                exercise = test
        marked.append(exercise)
    return marked


def as_test_workout(main: Sequence[PlannedExercise], picker: Picker) -> list[PlannedExercise]:
    """Turn a saved main block into the strength test (ADR 0017: a skipped test moves on).

    The same marking as building it there: open targets need no practice sets.
    """
    marked = _mark_tests(list(main), picker)
    return [
        replace(e, practice_sets=0) if e.test and e.reps_min is None and e.seconds is None else e
        for e in marked
    ]


# --- the recovery week (KB section 10) -------------------------------------------------


def _lighter(exercise: PlannedExercise, steady: bool) -> PlannedExercise:
    """Half the sets (rounded up), and easier: strength stops 4 reps short, intervals
    drop 2 effort points. Walks, steady cardio and mobility are easy already: unchanged.
    """
    if exercise.reps_in_reserve is not None:  # strength
        return replace(
            exercise,
            sets=math.ceil(exercise.sets / 2),
            reps_in_reserve=max(exercise.reps_in_reserve, RECOVERY_REPS_IN_RESERVE),
        )
    if steady:
        return exercise
    effort = exercise.effort
    if effort is not None:
        effort = max(RECOVERY_MIN_EFFORT, effort - RECOVERY_EFFORT_DROP)
    return replace(exercise, sets=math.ceil(exercise.sets / 2), effort=effort)


def _with_practice_sets(
    main: list[PlannedExercise], picker: Picker, room_seconds: float
) -> list[PlannedExercise]:
    """1 to 2 lighter sets of the first lift, if the warm-up has room (KB section 8). Skill
    track sets (ADR 0048) come first but aren't the lift: they are practice already."""
    lead = next((i for i, e in enumerate(main) if e.track is None), None)
    if lead is None or main[lead].seconds is not None or main[lead].reps_min is None:
        return main  # holds and open test sets need no practice
    if room_seconds < conditioning.PRACTICE_SET_SECONDS:
        return main
    first = picker.by_slug.get(main[lead].slug)
    wanted = 2 if first is not None and is_weighted(first) else 1
    sets = min(wanted, int(room_seconds // conditioning.PRACTICE_SET_SECONDS))
    return [*main[:lead], replace(main[lead], practice_sets=sets), *main[lead + 1 :]]


def _with_tracks(
    main: list[PlannedExercise],
    fmt: WorkoutFormat,
    budget_seconds: float | None,
    tracks: Sequence[tuple[SkillTrack, tracks_rules.Step, ExerciseInfo]],
    turn: int,
) -> list[PlannedExercise]:
    """Skill tracks' practice sets first, in workouts that train their movement (ADR 0048).

    Never past the minutes: a track that doesn't fit takes the place of the last moves
    (the "if time" ones first), at most 2 a workout and never the first three, so the plan
    stays the plan; if it still doesn't fit, it waits for another workout. With
    two tracks the order turns each workout, so both get their turns when only one fits.
    """
    if fmt == WorkoutFormat.CIRCUIT or not tracks:
        return main
    movements = {e.movement for e in main}
    wanted = [t for t in tracks if tracks_rules.TRACKS[t[0]].movement in movements]
    if len(wanted) > 1 and turn % 2:
        wanted = wanted[::-1]

    def fits(items: list[PlannedExercise]) -> bool:
        return budget_seconds is None or estimate_seconds(_group(items, fmt), fmt) <= budget_seconds

    added: list[PlannedExercise] = []
    rest = list(main)
    for track, step, exercise in wanted:
        practice = tracks_rules.item(track, step, exercise)
        if fits([*added, practice, *rest]):
            added.append(practice)
            continue
        floor = max(PROTECTED_SLOTS, len(main) - TRACK_MAX_DROPPED)
        for keep in range(len(rest) - 1, floor - 1, -1):
            if fits([*added, practice, *rest[:keep]]):
                added.append(practice)
                rest = rest[:keep]
                break
    return _group([*added, *rest], fmt)


def _muscles(main: Sequence[PlannedExercise], picker: Picker) -> list[MuscleGroup | None]:
    return [
        picker.by_slug[e.slug].primary_muscle if e.slug in picker.by_slug else None for e in main
    ]


def main_budget_seconds(
    answers: BuildInputs, session: PlannedSession, burnout: bool = False
) -> int | None:
    """The main block's time, the finisher taken out (KB section 9): the intervals, or a
    burnout (ADR 0050) in their place. None: no limit."""
    minutes = answers.minutes_per_session
    main_min = NO_LIMIT_SPLIT[1] if minutes is None else SESSION_SPLIT[minutes][1]
    if main_min is None:
        return None
    if burnout:
        return main_min * 60 - finisher_rules.seconds_for(answers.level)
    finisher_min = conditioning.finisher_minutes(minutes) if session.finisher else 0
    return (main_min - finisher_min) * 60


def _takes_burnout(
    answers: BuildInputs,
    session: PlannedSession,
    move: ExerciseInfo | None,
    first_workout: bool,
    recovery: bool,
) -> bool:
    """A burnout they picked, on a normal strength day: never the strength test, the
    recovery week, a circuit or a low-intensity plan (ADR 0050)."""
    return (
        move is not None
        and session.kind in STRENGTH_KINDS
        and not first_workout
        and not recovery
        and not answers.needs_low_intensity
        and workout_format(session.kind, answers.minutes_per_session) != WorkoutFormat.CIRCUIT
    )


def build_session(
    answers: BuildInputs,
    session: PlannedSession,
    letter: str,
    picker: Picker,
    first_workout: bool = False,
    recovery: bool = False,
    tracks: Sequence[tuple[SkillTrack, tracks_rules.Step, ExerciseInfo]] = (),
    turn: int = 0,
    burnout: ExerciseInfo | None = None,
) -> Workout:
    """One complete workout: warm-up, main block, finisher, cool-down, fitted to the minutes.

    `recovery`: the block's lighter week. Same exercises, lighter numbers.
    """
    minutes = answers.minutes_per_session
    left_out = 0
    kind = session.kind
    burns = _takes_burnout(answers, session, burnout, first_workout, recovery)
    finisher_min = conditioning.finisher_minutes(minutes) if session.finisher and not burns else 0
    main_budget = main_budget_seconds(answers, session, burns)
    title = (
        split_rules.title(session.areas)
        if kind == S.CUSTOM
        else TITLES[kind] + (f" {letter}" if letter else "")
    )

    if kind in STRENGTH_KINDS:
        fmt = workout_format(kind, minutes)
        main, left_out = _strength_main(answers, session, letter, picker, main_budget)
        if first_workout:
            main = _mark_tests(main, picker)
        else:  # the strength test day stays the test
            main = _with_tracks(main, fmt, main_budget, tracks, turn)
        if burns and burnout is not None:  # last, in a group of its own
            group = max((e.group for e in main), default=0) + 1
            row = finisher_rules.burnout(burnout, answers.level)
            main = [*main, replace(row, group=group)]
    elif kind == S.HIIT:
        fmt, main = WorkoutFormat.INTERVALS, conditioning.hiit(picker, main_budget)
    elif kind == S.MOBILITY:
        fmt, main = WorkoutFormat.FLOW, conditioning.mobility(picker, main_budget)
    else:
        fmt, main = CARDIO_FORMATS[kind], conditioning.steady(picker, kind, main_budget)
    if not main and kind not in STRENGTH_KINDS:
        # Every move of this day hurts (ADR 0020): stretches instead of an empty workout.
        title = TITLES[S.MOBILITY]
        fmt, main = WorkoutFormat.FLOW, conditioning.mobility(picker, main_budget)

    finisher = conditioning.finisher(picker, finisher_min) if finisher_min else []
    if recovery:
        steady = fmt in (WorkoutFormat.CONTINUOUS, WorkoutFormat.FLOW)
        main = [_lighter(e, steady) for e in main]
        finisher = [_lighter(e, steady=False) for e in finisher]
    return _around(
        answers,
        Workout(
            kind=kind,
            letter=letter,
            title=title,
            format=fmt,
            exercises=tuple(main),
            main_minutes=0,
            finisher=tuple(finisher),
            recovery=recovery,
            left_out=left_out,
        ),
        picker,
    )


def _around(
    answers: BuildInputs, workout: Workout, picker: Picker, *, same_muscles: bool = False
) -> Workout:
    """The rest of a workout from its main block: the warm-up and cool-down for the muscles
    it trains, practice sets, and the minutes. `same_muscles`: the ones it has still fit."""
    minutes, kind = answers.minutes_per_session, workout.kind
    main, finisher = list(workout.exercises), workout.finisher
    warm_min, _, cool_min = NO_LIMIT_SPLIT if minutes is None else SESSION_SPLIT[minutes]
    # Easy walks and mobility are gentle already: no warm-up or cool-down around them.
    gentle = kind in (S.EASY_CARDIO, S.MOBILITY)
    muscles = _muscles(main, picker)
    if kind in (S.HIIT, S.STEADY_CARDIO, S.LONG_CARDIO):
        muscles = [MuscleGroup.QUADS, MuscleGroup.HAMSTRINGS, MuscleGroup.CALVES]
    if same_muscles:
        warm, cool = list(workout.warm_up), list(workout.cool_down)
    else:
        warm = [] if gentle else conditioning.warm_up(picker, warm_min * 60, muscles)
        cool = [] if gentle else conditioning.cool_down(picker, cool_min * 60, muscles)
    if kind in STRENGTH_KINDS and minutes != 10:
        room = warm_min * 60 - conditioning.warm_up_seconds(warm)
        main = _with_practice_sets(main, picker, room)

    main_seconds = estimate_seconds(main, workout.format) + timed_seconds(finisher)
    practice = sum(e.practice_sets for e in main) * conditioning.PRACTICE_SET_SECONDS
    total = timed_seconds(warm) + practice + main_seconds + timed_seconds(cool)
    return replace(
        workout,
        exercises=tuple(main),
        main_minutes=math.ceil(main_seconds / 60),
        warm_up=tuple(warm),
        cool_down=tuple(cool),
        total_minutes=math.ceil(total / 60),
    )


# --- a main block they changed themselves (ADR 0057) ------------------------------------


def with_main(
    answers: BuildInputs, workout: Workout, main: Sequence[PlannedExercise], picker: Picker
) -> Workout:
    """This workout with another main block: practice sets and minutes follow it, and so do
    the warm-up and cool-down when it trains other muscles."""
    plain = tuple(replace(e, practice_sets=0) for e in main)
    same = set(_muscles(plain, picker)) == set(_muscles(workout.exercises, picker))
    return _around(answers, replace(workout, exercises=plain), picker, same_muscles=same)


def lighter(exercise: PlannedExercise) -> PlannedExercise:
    """A strength exercise in the recovery week."""
    return _lighter(exercise, steady=False)


def suggest(answers: BuildInputs, exercise: ExerciseInfo, recovery: bool) -> PlannedExercise:
    """The numbers the plan would give this exercise, for one they add themselves."""
    planned = _plan_exercise(answers, Slot(exercise.movement_slot), exercise, lead=False)
    return lighter(planned) if recovery else planned


# --- a whole block -------------------------------------------------------------------


def _letters(kind: SessionKind, answers: BuildInputs, routine: Routine) -> str:
    """Full body rotates A/B for beginners and 2-day plans, A/B/C otherwise (KB section 4)."""
    if kind == S.FULL_BODY:
        per_week = sum(1 for s in routine.sessions if s.kind == S.FULL_BODY)
        return "AB" if answers.level == FitnessLevel.BEGINNER or per_week <= 2 else "ABC"
    if kind in (S.UPPER, S.LOWER, S.CIRCUIT):
        return "AB"
    return ""


def build_block(
    answers: BuildInputs,
    routine: Routine,
    library: Sequence[ExerciseInfo],
    weeks: int,
    first_block: bool = False,
    *,
    block_number: int = 1,
    recovery_week: bool = False,
    rungs: Mapping[MovementSlot, int] | None = None,
    excluded: Collection[str] = (),
    focus: Focus | None = None,
    tracks: Sequence[tuple[SkillTrack, str]] = (),
    finishers: Mapping[str, str] | None = None,
) -> list[list[Workout]]:
    """Every workout of a training block, week by week, with rotation applied.

    `weeks`: build-up weeks. `recovery_week`: add the lighter week after them (ADR 0017).
    `first_block`: the strength test is still to do, so the first strength workout is
    the test (ADR 0012, decision 4). `block_number` freshens the small moves (ADR 0017).
    `rungs`: where the strength test placed the user, per movement (ADR 0018).
    `excluded`: exercises the user swapped out (ADR 0020).
    `focus`: a focus block's extra sets on the build-up weeks (ADR 0046, focus.py).
    `tracks`: skill tracks and the slug of their current step (ADR 0048, tracks.py).
    `finishers`: their burnout per day ("chest+triceps" -> "push-up"; ADR 0050).
    """
    picker = Picker(answers, library, block_number, rungs, excluded)
    practice = [
        (track, tracks_rules.step_of(track, slug), picker.by_slug[slug])
        for track, slug in tracks
        if slug in picker.by_slug
    ]
    picks = finishers or {}
    moves = [
        finisher_rules.chosen_move(picker, s, picks, answers.shoulder_day) for s in routine.sessions
    ]
    turn = 0
    letter_turns: Counter[SessionKind] = Counter()
    tested = not first_block
    block: list[list[Workout]] = []
    for week_number in range(weeks + (1 if recovery_week else 0)):
        recovery = week_number == weeks
        week: list[Workout] = []
        for session, move in zip(routine.sessions, moves, strict=True):
            letters = _letters(session.kind, answers, routine)
            letter = letters[letter_turns[session.kind] % len(letters)] if letters else ""
            letter_turns[session.kind] += 1
            is_test = not tested and not recovery and session.kind in STRENGTH_KINDS
            tested = tested or is_test
            week.append(
                build_session(
                    answers,
                    session,
                    letter,
                    picker,
                    first_workout=is_test,
                    recovery=recovery,
                    tracks=practice,
                    turn=turn,
                    burnout=move,
                )
            )
            turn += session.kind in STRENGTH_KINDS
        if focus is not None and not recovery:
            budgets = [
                main_budget_seconds(answers, s, _takes_burnout(answers, s, m, False, False))
                for s, m in zip(routine.sessions, moves, strict=True)
            ]
            week = focus_rules.apply(week, budgets, focus, answers, picker.by_slug)
        block.append(week)
    return block
