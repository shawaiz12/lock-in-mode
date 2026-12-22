"""Picking a split (ADR 0047): ready-made switches inside the rules, and their own split with
the plan check that blocks only three things. Real library, pure."""

from dataclasses import replace

from lock_in_mode_api.models.enums import (
    FitnessLevel,
    Goal,
    Location,
    MuscleHead,
    RoutineKind,
    SessionKind,
    ShoulderDay,
    SplitArea,
)
from lock_in_mode_api.training import split as split_rules
from lock_in_mode_api.training.picker import GYM_WEIGHTED_ONLY, Picker
from lock_in_mode_api.training.plan_types import BUILD_WEEKS, Workout
from lock_in_mode_api.training.routine import (
    check_custom,
    choose_routine,
    custom_days,
    hard_muscles,
    split_options,
)
from lock_in_mode_api.training.sessions import build_block, main_budget_seconds
from lock_in_mode_api.training.templates import CHEST_PRESS, Template
from lock_in_mode_api.training.timing import estimate_seconds
from tests.training.test_blocks import LIBRARY, Answers

A = SplitArea
R = RoutineKind
S = SessionKind
SOME = FitnessLevel.SOME_EXPERIENCE
GYM5 = Answers(level=SOME, days_per_week=5, minutes_per_session=60)


def own(answers: Answers, *days: tuple[SplitArea, ...]) -> Answers:
    return replace(
        answers,
        split=R.CUSTOM,
        custom_split=tuple(tuple(a.value for a in day) for day in days),
    )


# --- ready-made splits (free) ----------------------------------------------------------


def test_only_the_splits_the_rules_allow() -> None:
    assert split_options(GYM5) == (R.FULL_BODY, R.UPPER_LOWER, R.UPPER_LOWER_PPL, R.BRO_SPLIT)
    assert split_options(replace(GYM5, days_per_week=4)) == (R.FULL_BODY, R.UPPER_LOWER)
    assert split_options(replace(GYM5, days_per_week=6)) == (
        R.FULL_BODY,
        R.UPPER_LOWER,
        R.PUSH_PULL_LEGS,
    )
    # Strength: no push pull legs (main lifts 2-3 times a week). Home with no pulling kit too.
    assert split_options(replace(GYM5, goal=Goal.STRENGTH, days_per_week=6)) == (
        R.FULL_BODY,
        R.UPPER_LOWER,
    )
    home = replace(GYM5, location=Location.HOME, equipment=(), days_per_week=6)
    assert split_options(home) == (R.FULL_BODY, R.UPPER_LOWER)


def test_one_right_shape_means_no_options() -> None:
    for answers in (
        replace(GYM5, level=FitnessLevel.BEGINNER),  # 3 hard days of full body
        replace(GYM5, needs_low_intensity=True),
        replace(GYM5, days_per_week=3),
        replace(GYM5, minutes_per_session=20),
        replace(GYM5, goal=Goal.LOSE_FAT),
        replace(GYM5, goal=Goal.STAMINA),
        replace(GYM5, goal=Goal.STAY_ACTIVE),
    ):
        assert split_options(answers) == ()


def test_a_picked_split_is_used() -> None:
    for kind in split_options(replace(GYM5, days_per_week=6)):
        routine = choose_routine(replace(GYM5, days_per_week=6, split=kind))
        assert routine.kind == kind
        assert any("as you chose" in reason for reason in routine.reasons)
    full_body = choose_routine(replace(GYM5, days_per_week=4, split=R.FULL_BODY))
    assert [s.kind for s in full_body.sessions].count(S.FULL_BODY) == 3  # 3 hard + easy


def test_a_pick_that_no_longer_fits_falls_back_to_ours() -> None:
    """E.g. push pull legs picked on 6 days, then they change to 4 days."""
    ours = choose_routine(replace(GYM5, days_per_week=4))
    assert choose_routine(replace(GYM5, days_per_week=4, split=R.PUSH_PULL_LEGS)) == ours
    assert choose_routine(replace(GYM5, level=FitnessLevel.BEGINNER, split=R.UPPER_LOWER)).kind == (
        R.FULL_BODY
    )


# --- their own split (Pro) -------------------------------------------------------------

UPPER_DAYS = (
    (A.CHEST, A.SHOULDERS, A.TRICEPS),
    (A.LEGS,),
    (A.BACK, A.BICEPS),
    (A.LEGS,),
    (),
)


def test_their_own_split_needs_own_split_allowed() -> None:
    answers = own(GYM5, *UPPER_DAYS)
    assert choose_routine(answers).kind != R.CUSTOM  # not Pro when the block was built
    routine = choose_routine(answers, own_split=True)
    assert routine.kind == R.CUSTOM
    assert sorted(s.kind for s in routine.sessions) == sorted([*[S.CUSTOM] * 4, S.EASY_CARDIO])


def test_their_days_get_titles_and_keep_muscles_apart() -> None:
    routine = choose_routine(own(GYM5, *UPPER_DAYS), own_split=True)
    by_day = dict(zip(routine.weekdays, routine.sessions, strict=True))
    for day, session in by_day.items():
        tomorrow = by_day.get((day + 1) % 7)
        if tomorrow is not None:
            assert not hard_muscles(session.kind, GYM5.shoulder_day, session.areas) & (
                hard_muscles(tomorrow.kind, GYM5.shoulder_day, tomorrow.areas)
            )
    block = build_block(own(GYM5, *UPPER_DAYS), routine, LIBRARY, 1)
    titles = sorted(w.title for w in block[0])
    assert titles == sorted(
        ["Chest, shoulders and triceps", "Legs", "Back and biceps", "Legs", "Easy walk"]
    )


def test_every_head_still_trained_in_the_week() -> None:
    """One area a day with no time limit: like the bro split, every head of each area."""
    answers = own(
        replace(GYM5, minutes_per_session=None),
        (A.CHEST,),
        (A.BACK,),
        (A.LEGS,),
        (A.SHOULDERS,),
        (A.TRICEPS, A.BICEPS),
    )
    routine = choose_routine(answers, own_split=True)
    picker = Picker(answers, LIBRARY)
    week = build_block(answers, routine, LIBRARY, 1)[0]
    heads = {h for w in week for e in w.exercises for h in picker.by_slug[e.slug].targets}
    for head in (
        MuscleHead.CHEST_UPPER,
        MuscleHead.CHEST_MID,
        MuscleHead.CHEST_LOWER,
        MuscleHead.DELT_FRONT,
        MuscleHead.DELT_SIDE,
        MuscleHead.DELT_REAR,
        MuscleHead.BICEPS_LONG,
        MuscleHead.BICEPS_SHORT,
        MuscleHead.TRICEPS_LONG,
        MuscleHead.TRICEPS_LATERAL,
        MuscleHead.LATS,
        MuscleHead.MID_BACK,
        MuscleHead.UPPER_TRAPS,
        MuscleHead.LOWER_TRAPS,
        MuscleHead.QUADS_VASTUS,
        MuscleHead.HAMSTRINGS_KNEE,
        MuscleHead.HAMSTRINGS_HIP,
        MuscleHead.GLUTE_MAX,
    ):
        assert head in heads, head
    assert heads & {MuscleHead.GASTROCNEMIUS, MuscleHead.SOLEUS}  # calves


def test_an_area_on_more_days_gets_a_share_each_day() -> None:
    """Weekly, not daily: chest twice = about 1.5 chest days split in two (8 moves, 4 a
    day), the flat press both days, every chest slot in the week."""
    twice = split_rules.templates([(A.CHEST,), (A.CHEST,)], EXP_DEPTH)
    once = split_rules.templates([(A.CHEST,)], EXP_DEPTH)
    assert [len(t or ()) - 1 for t in twice] == [4, 4]  # minus the core slot
    assert len(once[0] or ()) - 1 == 5
    assert all((t or ())[0].movement == CHEST_PRESS.movement for t in twice)  # flat press daily
    moves = {(s.movement, s.prefer) for t in twice for s in (t or ())[:-1]}
    assert moves == {(s.movement, s.prefer) for s in split_rules.AREA_SLOTS[A.CHEST]}


def test_short_days_keep_each_areas_first_move() -> None:
    """30 minutes, 3 areas: trimmed round-robin, so chest, back and biceps each keep a move
    (done area by area, dropped from the back, biceps would be cut first)."""
    answers = own(
        replace(GYM5, days_per_week=4, minutes_per_session=30),
        (A.CHEST, A.BACK, A.BICEPS),
        (A.LEGS, A.SHOULDERS, A.TRICEPS),
        (A.CHEST, A.BACK, A.BICEPS),
        (A.LEGS, A.SHOULDERS, A.TRICEPS),
    )
    routine = choose_routine(answers, own_split=True)
    picker = Picker(answers, LIBRARY)
    for planned, workout in zip(
        routine.sessions, build_block(answers, routine, LIBRARY, 1)[0], strict=True
    ):
        budget = main_budget_seconds(answers, planned)
        assert budget is not None
        assert estimate_seconds(workout.exercises, workout.format) <= budget
        groups = {str(picker.by_slug[e.slug].primary_muscle) for e in workout.exercises}
        if A.BICEPS in planned.areas:
            assert {"chest", "back"} <= groups
            assert "biceps" in groups, workout.title
        else:
            assert {"shoulders", "triceps"} <= groups


def test_saved_for_other_days_falls_back_to_ours() -> None:
    answers = own(replace(GYM5, days_per_week=4), *UPPER_DAYS)  # 5 days saved, 4 trained
    assert custom_days(answers) is None
    assert choose_routine(answers, own_split=True).kind != R.CUSTOM


def test_the_check_blocks_a_missing_area() -> None:
    days = [(A.CHEST,), (A.BACK,), (A.LEGS,), (A.CHEST,), ()]
    result = check_custom(GYM5, days)
    assert [p.code for p in result.problems] == ["missing_area"]
    assert (
        result.problems[0].text
        == "Add shoulders, triceps and biceps to a day, so every muscle is trained."
    )
    # Failing the check: never used, even with Pro.
    assert choose_routine(own(GYM5, *days), own_split=True).kind != R.CUSTOM


def test_the_check_blocks_the_same_muscle_two_days_running() -> None:
    every_day = tuple(A)
    days = [every_day] * 5  # whole body 5 times: no order keeps a muscle off back-to-back
    assert [p.code for p in check_custom(GYM5, days).problems] == ["back_to_back"]
    # Moved around by the app, it fits: upper and legs/shoulders days alternate on 4 days.
    four = replace(GYM5, days_per_week=4)
    upper = (A.CHEST, A.BACK, A.BICEPS)
    lower = (A.LEGS, A.SHOULDERS, A.TRICEPS)
    split = [upper, upper, lower, lower]
    assert check_custom(four, split).ok


def test_beginners_may_build_with_three_hard_days() -> None:
    beginner = replace(GYM5, level=FitnessLevel.BEGINNER, days_per_week=4)
    four_hard = [(A.CHEST, A.SHOULDERS, A.TRICEPS), (A.LEGS,), (A.BACK, A.BICEPS), (A.LEGS,)]
    result = check_custom(beginner, four_hard)
    assert [p.code for p in result.problems] == ["too_many_hard_days"]
    assert result.problems[0].text.startswith("3 training days a week at most at your level")
    three = [(A.CHEST, A.SHOULDERS, A.TRICEPS), (A.LEGS,), (A.BACK, A.BICEPS), ()]
    ok = check_custom(beginner, three)
    assert ok.ok
    assert "At your level, full body usually works best: every muscle 3 times a week." in ok.tips
    routine = choose_routine(own(beginner, *three), own_split=True)
    pairs = zip(routine.weekdays, routine.sessions, strict=True)
    hard_days = sorted(d for d, s in pairs if s.areas)
    assert all(b - a >= 2 for a, b in zip(hard_days, hard_days[1:], strict=False))  # rest days


def test_tips_never_block() -> None:
    result = check_custom(replace(GYM5, minutes_per_session=30), list(UPPER_DAYS))
    assert result.ok
    assert any("once a week: twice usually grows faster" in t for t in result.tips)
    tip = next(t for t in result.tips if "once a week" in t)
    assert not any(c.isupper() for c in tip[1:]), tip  # "Legs, chest and back once a week"
    assert any(t.startswith("With 30 minutes, 1 or 2 areas a day fit best") for t in result.tips)


def test_their_split_builds_a_whole_block() -> None:
    answers = own(GYM5, *UPPER_DAYS)
    routine = choose_routine(answers, own_split=True)
    block = build_block(
        answers, routine, LIBRARY, BUILD_WEEKS, first_block=True, recovery_week=True
    )
    assert len(block) == BUILD_WEEKS + 1
    assert any(e.test for w in block[0] for e in w.exercises)  # the strength test still runs


# --- ADR 0049: depth, biceps and triceps apart, no push-ups or pull-ups as gym lifts ---------


EXP_DEPTH = split_rules.base_depth(Goal.BUILD_MUSCLE, FitnessLevel.EXPERIENCED)


def _day(day: tuple[SplitArea, ...], base: split_rules.Depth = EXP_DEPTH) -> Template:
    """One day of the area(s) on its own in the week, the core slot left out."""
    return split_rules.day_template(day, {a: (0, 1) for a in day}, base)[:-1]


def test_a_deep_day_by_goal_and_level() -> None:
    """ADR 0050 (his call: flexible by intensity): strength 4 + 2 (heavier, longer
    rests); muscle: beginner 4 + 2, some experience 5 + 2, experienced 5 + 3."""
    want = {
        (Goal.STRENGTH, FitnessLevel.EXPERIENCED): (4, 2),
        (Goal.STRENGTH, FitnessLevel.BEGINNER): (4, 2),
        (Goal.BUILD_MUSCLE, FitnessLevel.BEGINNER): (4, 2),
        (Goal.BUILD_MUSCLE, SOME): (5, 2),
        (Goal.BUILD_MUSCLE, FitnessLevel.EXPERIENCED): (5, 3),
    }
    for (goal, level), (big, small) in want.items():
        base = split_rules.base_depth(goal, level)
        assert len(_day((A.CHEST,), base)) == big, (goal, level)
        assert len(_day((A.BACK, A.BICEPS), base)) == big + small, (goal, level)


def test_four_sets_on_the_first_big_move_three_on_the_rest() -> None:
    for area in (A.CHEST, A.BACK, A.SHOULDERS):
        assert [s.sets for s in _day((area,))] == [4, 3, 3, 3, 3], area
    for area in (A.BICEPS, A.TRICEPS):
        assert [s.sets for s in _day((area,))] == [3, 3, 3], area
    # Legs: 5 moves plus calves (if time).
    legs = _day((A.LEGS,))
    assert [s.sets for s in legs] == [4, 3, 3, 3, 3, 3]
    assert legs[-1].movement.value == "calves" and legs[-1].optional


def test_fewer_moves_each_when_big_muscles_share_the_day() -> None:
    """His call: one big muscle (+ arms) is a deep day; two share it, three or more more so."""

    def counts(day: tuple[SplitArea, ...]) -> list[int]:
        slots = _day(day)
        return [sum(1 for s in slots if s.movement in _movements(a)) for a in day]

    assert counts((A.CHEST, A.TRICEPS)) == [5, 3]
    assert counts((A.SHOULDERS, A.TRICEPS, A.BICEPS)) == [5, 3, 3]
    assert counts((A.CHEST, A.SHOULDERS, A.TRICEPS)) == [3, 3, 2]
    assert counts((A.BACK, A.BICEPS)) == [5, 3]
    assert counts((A.CHEST, A.BACK, A.SHOULDERS, A.TRICEPS, A.BICEPS)) == [2, 2, 2, 2, 2]
    assert counts((A.TRICEPS, A.BICEPS)) == [3, 3]
    some = split_rules.base_depth(Goal.BUILD_MUSCLE, SOME)
    assert len(_day((A.TRICEPS, A.BICEPS), some)) == 6  # an arms day: 3 each at any level  # noqa: PLR2004
    # The first big move still gets 4 sets on a crowded day.
    assert [s.sets for s in _day((A.CHEST, A.SHOULDERS, A.TRICEPS))[:3]] == [4, 3, 3]
    # A smaller deep day never grows when shared: strength stays at 3 + 3 + 2, 2 each.
    strength = split_rules.base_depth(Goal.STRENGTH, SOME)
    assert len(_day((A.CHEST, A.TRICEPS), strength)) == 4 + 2  # noqa: PLR2004
    assert len(_day((A.CHEST, A.SHOULDERS, A.TRICEPS), strength)) == 3 + 3 + 2  # noqa: PLR2004


def _movements(area: SplitArea) -> set[str]:
    return {s.movement for s in split_rules.AREA_SLOTS[area]}


def test_beginners_get_the_same_sets_only_lighter() -> None:
    """Every level: 4 sets on the first big move, 3 after. Beginners keep 3 reps in the
    tank (RIR 3) and get 4 + 2 moves on a deep day."""
    full = replace(GYM5, level=FitnessLevel.BEGINNER, days_per_week=2, minutes_per_session=None)
    answers = own(full, (A.CHEST, A.TRICEPS), (A.LEGS, A.BACK, A.SHOULDERS, A.BICEPS))
    week = build_block(answers, choose_routine(answers, own_split=True), LIBRARY, 1)[0]
    assert all(e.reps_in_reserve == 3 for w in week for e in w.exercises)  # noqa: PLR2004
    chest = [e.sets for e in week[0].exercises]
    assert chest[:6] == [4, 3, 3, 3, 3, 3]  # chest 4 + triceps 2


def test_low_intensity_keeps_its_two_sets() -> None:
    """The safety check's limits stay (ADR 0022): 2 sets a move."""
    answers = replace(
        own(
            replace(GYM5, days_per_week=2),
            (A.CHEST, A.TRICEPS),
            (A.LEGS, A.BACK, A.SHOULDERS, A.BICEPS),
        ),
        needs_low_intensity=True,
        minutes_per_session=None,
    )
    week = build_block(answers, choose_routine(answers, own_split=True), LIBRARY, 1)[0]
    assert {e.sets for w in week for e in w.exercises} == {2}


def test_triceps_with_chest_and_biceps_with_back() -> None:
    """His split: chest + triceps, back + biceps, legs, shoulders + arms."""
    answers = own(
        replace(GYM5, days_per_week=4),
        (A.CHEST, A.TRICEPS),
        (A.BACK, A.BICEPS),
        (A.LEGS,),
        (A.SHOULDERS, A.TRICEPS, A.BICEPS),
    )
    days = custom_days(answers)
    assert days is not None
    assert check_custom(answers, days).ok
    routine = choose_routine(answers, own_split=True)
    assert [split_rules.title(s.areas) for s in routine.sessions] == [
        "Chest and triceps",
        "Back and biceps",
        "Legs",
        "Shoulders, triceps and biceps",
    ]
    picker = Picker(answers, LIBRARY)
    week = build_block(answers, routine, LIBRARY, 1)[0]
    chest = [str(picker.by_slug[e.slug].primary_muscle) for e in week[0].exercises]
    back = [str(picker.by_slug[e.slug].primary_muscle) for e in week[1].exercises]
    assert chest.count("chest") >= 4 and chest.count("triceps") >= 2  # noqa: PLR2004
    assert "biceps" not in chest
    assert back.count("back") >= 3 and back.count("biceps") >= 2  # noqa: PLR2004
    assert "triceps" not in back


def test_titles_for_five_and_six_areas() -> None:
    """Fit the 40-character title; an upper day reads as one."""
    every = tuple(A)
    assert split_rules.title(every) == "Whole body"
    assert split_rules.title(tuple(a for a in every if a != A.LEGS)) == "Upper body"
    assert split_rules.title(tuple(a for a in every if a != A.BACK)) == "Whole body, no back"
    assert split_rules.title((A.CHEST, A.BACK, A.SHOULDERS, A.TRICEPS)) == (
        "Chest, back, shoulders and triceps"
    )


def test_old_arms_days_mean_biceps_and_triceps() -> None:
    """A split saved before ADR 0049 still loads: "arms" is both."""
    assert split_rules.from_saved(["chest", "arms"]) == (A.CHEST, A.TRICEPS, A.BICEPS)
    answers = replace(
        GYM5, days_per_week=2, split=R.CUSTOM, custom_split=(("chest", "arms"), ("back", "legs"))
    )
    assert custom_days(answers) == [(A.CHEST, A.TRICEPS, A.BICEPS), (A.LEGS, A.BACK)]


def test_gym_lifts_are_never_push_ups_or_pull_ups() -> None:
    """At the gym, presses, pulldowns and flies use kit: no push-ups, pull-ups or band
    moves as main lifts (ready-made splits and their own). A skill track they chose still
    practises its step."""
    family = {"horizontal_push", "vertical_push", "vertical_pull", "chest_fly"}
    for level in FitnessLevel:
        for goal in (Goal.BUILD_MUSCLE, Goal.STRENGTH):
            for days in (2, 3, 4, 5, 6):
                answers = replace(GYM5, level=level, goal=goal, days_per_week=days)
                routines = [
                    choose_routine(replace(answers, split=k)) for k in split_options(answers)
                ]
                routines.append(choose_routine(answers))
                picker = Picker(answers, LIBRARY)
                for routine in routines:
                    for week in build_block(answers, routine, LIBRARY, 4, first_block=True):
                        for workout in week:
                            for e in workout.exercises:
                                info = picker.by_slug[e.slug]
                                if info.movement_slot.value in family:
                                    assert info.equipment, (routine.kind, e.slug)
                                    assert "resistance_bands" not in info.equipment, e.slug
                                    assert "pull_up_bar" not in info.equipment, e.slug


def test_at_home_push_ups_and_pull_ups_are_still_the_lifts() -> None:
    """The gym rule is the gym's: at home, even with dumbbells and a bar, push-ups and
    pull-ups still share the work."""
    kit = ("dumbbells", "pull_up_bar")
    home = replace(GYM5, location=Location.HOME, equipment=kit, days_per_week=4)
    week = build_block(home, choose_routine(home), LIBRARY, 1)[0]
    slugs = {e.slug for w in week for e in w.exercises}
    assert "push-up" in slugs and "pull-up" in slugs


def test_the_gym_rule_covers_every_push_up_and_pull_up() -> None:
    """Every push-up, pull-up, chin-up and hang sits in a slot the gym rule covers (a wide
    push-up is a chest fly, a pike push-up a vertical press)."""
    family = [e for e in LIBRARY if any(w in e.slug for w in ("push-up", "pull-up", "chin-up"))]
    assert len(family) > 10  # noqa: PLR2004
    for e in family:
        if e.movement_slot.value != "warm_up":
            assert e.movement_slot in GYM_WEIGHTED_ONLY, e.slug


def _muscles(workout: Workout, picker: Picker) -> list[str]:
    return [str(picker.by_slug[e.slug].primary_muscle) for e in workout.exercises]


def test_ppl_and_bro_split_days_are_as_deep() -> None:
    """His pick: PPL and bro split days are built area by area too."""
    full = replace(GYM5, days_per_week=5, minutes_per_session=None, prefers_bro_split=True)
    bro = choose_routine(replace(full, split=R.BRO_SPLIT))
    assert bro.kind == R.BRO_SPLIT
    picker = Picker(full, LIBRARY)
    week = build_block(full, bro, LIBRARY, 1)[0]
    chest = next(w for w in week if w.kind == SessionKind.BRO_CHEST)
    assert _muscles(chest, picker).count("chest") >= 5  # noqa: PLR2004
    arms = next(w for w in week if w.kind == SessionKind.BRO_ARMS)
    assert _muscles(arms, picker).count("biceps") >= 3  # noqa: PLR2004
    assert _muscles(arms, picker).count("triceps") >= 3  # noqa: PLR2004

    six = replace(full, days_per_week=6, prefers_bro_split=False)
    ppl = choose_routine(replace(six, split=R.PUSH_PULL_LEGS))
    push = next(s for s in ppl.sessions if s.kind == SessionKind.PUSH)
    assert push.slots is not None
    assert {s.movement.value for s in push.slots} >= {"horizontal_push", "lateral_raise", "triceps"}


def test_ppl_shoulders_go_where_they_asked() -> None:
    assert split_rules.deep_areas(SessionKind.PUSH, ShoulderDay.PUSH) == (
        A.CHEST,
        A.SHOULDERS,
        A.TRICEPS,
    )
    assert split_rules.deep_areas(SessionKind.PUSH, ShoulderDay.LEGS) == (A.CHEST, A.TRICEPS)
    assert split_rules.deep_areas(SessionKind.LEGS, ShoulderDay.LEGS) == (A.LEGS, A.SHOULDERS)
    assert split_rules.deep_areas(SessionKind.LEGS, ShoulderDay.PUSH) == (A.LEGS,)


def test_short_on_time_drops_moves_never_sets_below_three() -> None:
    """45 minutes: the last moves go, every move left keeps 3+ sets (20: supersets)."""
    for minutes in (20, 30, 45, 60):
        answers = own(
            replace(GYM5, days_per_week=4, minutes_per_session=minutes),
            (A.CHEST, A.TRICEPS),
            (A.BACK, A.BICEPS),
            (A.LEGS,),
            (A.SHOULDERS, A.TRICEPS, A.BICEPS),
        )
        week = build_block(answers, choose_routine(answers, own_split=True), LIBRARY, 1)[0]
        for workout in week:
            assert all(e.sets >= 3 for e in workout.exercises), (minutes, workout.title)  # noqa: PLR2004
        if minutes == 45:  # noqa: PLR2004
            assert any(w.left_out > 0 for w in week)
