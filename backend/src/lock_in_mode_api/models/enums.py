from enum import StrEnum


class Goal(StrEnum):
    BUILD_MUSCLE = "build_muscle"
    STRENGTH = "strength"
    LOSE_FAT = "lose_fat"
    STAMINA = "stamina"
    STAY_ACTIVE = "stay_active"


class FitnessLevel(StrEnum):
    """Set from training history, never self-rating (ADR 0012).

    beginner: never, on and off, or under 6 months of steady training.
    some_experience: 6 months to 2 years. experienced: 2+ years, still progressing.
    """

    BEGINNER = "beginner"
    SOME_EXPERIENCE = "some_experience"
    EXPERIENCED = "experienced"


class Location(StrEnum):
    HOME = "home"
    GYM = "gym"


class ShoulderDay(StrEnum):
    """Push pull legs only: which day trains shoulders (KB section 5, ADR 0012)."""

    PUSH = "push"
    LEGS = "legs"


class Obstacle(StrEnum):
    """Answers to "What's made it hard before?". Changes tips, reminders, quests; not the plan."""

    NO_TIME = "no_time"
    DONT_KNOW_WHAT_TO_DO = "dont_know_what_to_do"
    LOSE_MOTIVATION = "lose_motivation"
    GET_BORED = "get_bored"


class Equipment(StrEnum):
    """Kit an exercise needs (ADR 0010).

    Home users own any mix of the first three. GYM means "only a gym has it" (machines,
    cables, barbells, benches, racks); the exact item is in the exercise's `also_needs`.
    Gym users have everything except bands.
    """

    DUMBBELLS = "dumbbells"
    RESISTANCE_BANDS = "resistance_bands"
    PULL_UP_BAR = "pull_up_bar"
    GYM = "gym"


class BodyLimit(StrEnum):
    KNEES = "knees"
    BACK = "back"
    SHOULDERS = "shoulders"


class RoutineKind(StrEnum):
    """The shape of a user's week (Knowledge Base section 4, ADR 0014)."""

    FULL_BODY = "full_body"
    UPPER_LOWER = "upper_lower"
    PUSH_PULL_LEGS = "push_pull_legs"
    UPPER_LOWER_PPL = "upper_lower_ppl"  # 5 days: mixes upper/lower with push pull legs
    BRO_SPLIT = "bro_split"
    STRENGTH_AND_CARDIO = "strength_and_cardio"  # lose fat, 4+ days
    CIRCUITS_AND_CARDIO = "circuits_and_cardio"  # improve stamina
    CUSTOM = "custom"  # ADR 0047: their own split (Lock In Pro)


class FitSplit(StrEnum):
    """The shape of one fitted week (ADR 0055): a routine's, or what's left to train."""

    WHATS_LEFT = "whats_left"
    FULL_BODY = "full_body"
    UPPER_LOWER = "upper_lower"
    PUSH_PULL_LEGS = "push_pull_legs"
    UPPER_LOWER_PPL = "upper_lower_ppl"
    BRO_SPLIT = "bro_split"
    STRENGTH_AND_CARDIO = "strength_and_cardio"
    CIRCUITS_AND_CARDIO = "circuits_and_cardio"


class SessionKind(StrEnum):
    """One session in the queue. Letters (full body A/B/C, upper A/B...) rotate in stage 2."""

    FULL_BODY = "full_body"
    UPPER = "upper"
    LOWER = "lower"
    PUSH = "push"
    PULL = "pull"
    LEGS = "legs"
    BRO_CHEST = "bro_chest"
    BRO_BACK = "bro_back"
    BRO_LEGS = "bro_legs"
    BRO_SHOULDERS = "bro_shoulders"
    BRO_ARMS = "bro_arms"
    CIRCUIT = "circuit"
    HIIT = "hiit"
    STEADY_CARDIO = "steady_cardio"
    LONG_CARDIO = "long_cardio"
    EASY_CARDIO = "easy_cardio"
    MOBILITY = "mobility"
    CUSTOM = "custom"  # ADR 0047: a day of their own split; its areas say what it trains


class SkillTrack(StrEnum):
    """A skill track (ADR 0048, Lock In Pro): steps to one move, practised inside the plan."""

    PULL_UP = "pull_up"
    PUSH_UP = "push_up"
    HANDSTAND_PUSH_UP = "handstand_push_up"


class SplitArea(StrEnum):
    """What a day of their own split trains (ADR 0047). Done in this order in a session:
    big muscles first, then triceps and biceps (ADR 0049: separate, so triceps can go with
    chest and biceps with back). Saved splits from before that say "arms" mean both."""

    LEGS = "legs"
    CHEST = "chest"
    BACK = "back"
    SHOULDERS = "shoulders"
    TRICEPS = "triceps"
    BICEPS = "biceps"


class WorkoutFormat(StrEnum):
    """How a session's exercises are done (KB section 9)."""

    STRAIGHT_SETS = "straight_sets"  # all sets of one exercise, then the next
    SUPERSETS = "supersets"  # pairs done back to back, sharing the rest
    FIRST_STRAIGHT_THEN_SUPERSETS = "first_straight_then_supersets"  # 30-minute sessions
    CIRCUIT = "circuit"  # every exercise in a row, then repeat the round
    INTERVALS = "intervals"  # HIIT: timed work and rest, repeated in rounds
    CONTINUOUS = "continuous"  # one steady activity: walk, cycle, jog
    FLOW = "flow"  # mobility: one gentle move after another


class WorkoutStatus(StrEnum):
    """Where a planned workout is in the queue (ADR 0017). The next one = first pending."""

    PENDING = "pending"
    DONE = "done"  # set by the sessions stage when the workout is finished
    SKIPPED = "skipped"  # "Skip" on the next workout: no penalty, the queue moves on
    # Too many "too hard" taps in a week: the rest of the build-up weeks make way for the
    # recovery week, which comes early as earned recovery (ADR 0019). Not a skip.
    REPLACED_BY_RECOVERY = "replaced_by_recovery"
    # Back after 14+ days with only the recovery week left: the break was the rest, so
    # the recovery week is dropped (ADR 0021). Not a skip, never shown as missed.
    REPLACED_BY_BREAK = "replaced_by_break"
    # "This week is different" (ADR 0055): a fitted week took this one's place. Kept, so
    # they can go back to their normal week; never listed, never counted as missed.
    REPLACED_BY_FIT = "replaced_by_fit"


class WorkoutPart(StrEnum):
    """Which part of a workout a planned exercise belongs to, in the order they're done."""

    WARM_UP = "warm_up"
    MAIN = "main"
    FINISHER = "finisher"
    COOL_DOWN = "cool_down"


class PlanEndReason(StrEnum):
    """Why a plan stopped being the current one (ADR 0017)."""

    FINISHED = "finished"  # every workout done or skipped, and the next block was started
    ANSWERS_CHANGED = "answers_changed"  # the profile or safety screen changed the plan


class ComebackEndReason(StrEnum):
    """Why a comeback after a break stopped easing workouts (ADR 0021)."""

    DONE = "done"  # all its eased workouts were trained
    OPTED_OUT = "opted_out"  # "I kept training elsewhere"
    NEW_BREAK = "new_break"  # another break of 14+ days started a new comeback


class EventName(StrEnum):
    """Funnel events the server records (ADR 0025). Each has fixed, typed details only."""

    SIGNED_UP = "signed_up"
    ACCOUNT_LINKED = "account_linked"
    ONBOARDING_DONE = "onboarding_done"
    PLAN_STARTED = "plan_started"
    WORKOUT_STARTED = "workout_started"
    WORKOUT_FINISHED = "workout_finished"
    BLOCK_COMPLETE = "block_complete"
    LEVEL_UP_ACCEPTED = "level_up_accepted"
    COMEBACK_STARTED = "comeback_started"
    DELETION_REQUESTED = "deletion_requested"
    DELETION_CANCELLED = "deletion_cancelled"
    SIGN_IN_OFFERED = "sign_in_offered"  # ADR 0026
    REMINDER_SET = "reminder_set"  # ADR 0034
    REMINDER_OFF = "reminder_off"  # ADR 0034
    LEVEL_UP = "level_up"  # ADR 0035
    PACT_SIGNED = "pact_signed"  # ADR 0036
    BUDDY_PICKED = "buddy_picked"  # ADR 0038
    PRO_OFFERED = "pro_offered"  # ADR 0041: the Pro card on workout 1's finish screen
    PRO_INTEREST = "pro_interest"  # ADR 0041: "Get Pro" tapped before buying is open
    PRO_STARTED = "pro_started"  # ADR 0054: {plan, source} the first trial, the first payment
    ACCOUNT_MOVED = "account_moved"  # ADR 0042: a move code signed another device in
    BUDDY_DRESSED = "buddy_dressed"  # ADR 0045: a new look saved in the wardrobe
    FOCUS_PICKED = "focus_picked"  # ADR 0046: a focus saved for the next blocks
    TRACK_STARTED = "track_started"  # ADR 0048: {track, step}
    TRACK_STEPPED = "track_stepped"  # ADR 0048: a step earned {track, step, done}
    SPLIT_CHANGED = "split_changed"  # ADR 0047: a ready-made split picked, or their own saved
    WEEK_FITTED = "week_fitted"  # ADR 0055: {workouts, split, done} one week changed
    WORKOUT_EDITED = "workout_edited"  # ADR 0057: {day, every_week, exercises}
    WORKOUT_CHANGED_LIVE = "workout_changed_live"  # ADR 0061: {what: replaced | added}
    VIDEO_WATCHED = "video_watched"  # ADR 0062: an ad video, to change one more workout
    FINISHERS_SET = "finishers_set"  # ADR 0050: {days: {day key: move}} their finishers


class Buddy(StrEnum):
    """Who the user trains with (ADR 0038): picked on Home's world card, never assigned."""

    HIM = "him"  # Mr. Locked-In
    HER = "her"  # Ms. Locked-In


class BuddyPath(StrEnum):
    """The buddy's starting body (ADR 0038): chubby for the fat-loss goal, else lean.
    Kept once the goal changes after training starts (ADR 0043)."""

    LEAN = "lean"
    CHUBBY = "chubby"


class BuddyBand(StrEnum):
    """The buddy's accent colour (ADR 0045): his headband or her scrunchie, plus the wristband,
    the sneaker stripe and her earrings. The app holds the paint; the server the rules."""

    GOLD = "gold"  # the usual look, everyone has it
    MINT = "mint"  # earned at Athletic (4 kept weeks), free
    SKY = "sky"
    PINK = "pink"
    VIOLET = "violet"
    WHITE = "white"


class BuddyTee(StrEnum):
    """The buddy's tee colour (ADR 0045). Brand orange stays the usual look (the bible: he is
    the brand); every colour keeps the cream logo readable."""

    ORANGE = "orange"  # the usual look, everyone has it
    CHARCOAL = "charcoal"  # earned at Buff (12 kept weeks), free
    NAVY = "navy"
    FOREST = "forest"
    PLUM = "plum"
    TEAL = "teal"


class Focus(StrEnum):
    """A focus block (ADR 0046, Pro): the same routine plus extra weekly sets for one area.
    None on a plan = balanced, as every plan was before."""

    ARMS = "arms"  # biceps + triceps
    SHOULDERS = "shoulders"
    CHEST = "chest"
    BACK = "back"
    GLUTES = "glutes"
    LEGS = "legs"  # quads + hamstrings


class ProSource(StrEnum):
    """Where a Pro pass came from (ADR 0041). The store's three come from
    RevenueCat (ADR 0054)."""

    TRIAL = "trial"  # the store's free trial (yearly plan only)
    STORE = "store"  # a paid subscription (Google Play, later the App Store)
    FOUNDING = "founding"  # a founding member's discounted first year (the waitlist offer)
    PROMO = "promo"  # given by hand: testers, creators (lock_in_mode_api.pro_grant)


class ProPlan(StrEnum):
    """The two plans on the Pro screen (ADR 0041): yearly first, one shorter one."""

    YEARLY = "yearly"
    MONTHLY = "monthly"


class ProPlacement(StrEnum):
    """Where the Pro screen was opened from (ADR 0041), so each placement can be measured."""

    FIRST_WORKOUT = "first_workout"  # the card on workout 1's finish screen
    PRO_FEATURE = "pro_feature"  # tapping something only Pro has (a lift's history)
    BLOCK_COMPLETE = "block_complete"  # "See how this block compares"
    SETTINGS = "settings"


class TrainsAt(StrEnum):
    """The waitlist's one optional tap, "Where do you train?" (ADR 0037)."""

    GYM = "gym"
    HOME = "home"
    BOTH = "both"


class LeavingReason(StrEnum):
    """The optional "Why are you leaving?" on the delete screen (ADR 0024). Saved with no
    link to the person, only once the account is really gone."""

    TOO_HARD = "too_hard"
    NO_TIME = "no_time"
    INJURY = "injury"
    SWITCHED_APPS = "switched_apps"
    PRIVACY = "privacy"
    OTHER = "other"


class Feedback(StrEnum):
    """The one tap after a workout (brief 3.2). Skipped = no answer, never "just right"."""

    TOO_EASY = "too_easy"
    JUST_RIGHT = "just_right"
    TOO_HARD = "too_hard"


class SwapReason(StrEnum):
    """Why an exercise was swapped (ADR 0020)."""

    HURTS = "hurts"  # "This hurts, swap it": gone for good, until they bring it back
    ANOTHER = "another"  # "Show another": a different pick for today only


class BodyArea(StrEnum):
    """Where a swapped-out exercise hurt (optional, ADR 0020). The first three match
    BodyLimit, so the app can offer to add that limit to the profile."""

    KNEES = "knees"
    BACK = "back"
    SHOULDERS = "shoulders"
    OTHER = "other"


class ProgressChange(StrEnum):
    """What progression changed for one exercise after a workout (ADR 0019)."""

    # Up
    HEAVIER = "heavier"  # suggested weight up one step; reps start at the bottom again
    EXTRA_SET = "extra_set"  # one more set (or a set given back after a step back)
    LONGER_HOLD = "longer_hold"  # holds: +5 s, up to 60 s
    LESS_HELP = "less_help"  # assisted machines: one step less help (ADR 0058)
    HARDER_MOVE = "harder_move"  # the next rung of the ladder (home, bodyweight)
    MORE_REPS = "more_reps"  # one "too easy": aim 2 reps higher next time
    # Back
    LIGHTER = "lighter"  # about 10% lighter
    MORE_HELP = "more_help"  # assisted machines: one step more help
    FEWER_SETS = "fewer_sets"  # an extra set taken away, or one set fewer
    SHORTER_HOLD = "shorter_hold"  # holds: -10 s
    EASIER_MOVE = "easier_move"  # one rung down the ladder


class Caution(StrEnum):
    """Why an exercise may not suit this user (ADR 0013). Shown as a warning, not hidden.

    The first three match BodyLimit. The plan generator never picks a cautioned exercise.
    """

    KNEES = "knees"
    BACK = "back"
    SHOULDERS = "shoulders"
    LOW_INTENSITY = "low_intensity"  # too intense after a "yes" on the safety screen
    NOT_QUIET = "not_quiet"  # jumping: not for the quiet, small-space track


class ExerciseCategory(StrEnum):
    PUSH = "push"
    PULL = "pull"
    LEGS = "legs"
    CORE = "core"
    CARDIO = "cardio"
    MOBILITY = "mobility"


class MuscleGroup(StrEnum):
    """Muscle groups the engine counts weekly sets for (knowledge base, section 3)."""

    CHEST = "chest"
    BACK = "back"
    SHOULDERS = "shoulders"
    TRAPS = "traps"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    FOREARMS = "forearms"
    QUADS = "quads"
    HAMSTRINGS = "hamstrings"
    GLUTES = "glutes"
    ADDUCTORS = "adductors"
    CALVES = "calves"
    CORE = "core"


class MuscleHead(StrEnum):
    """The part of a muscle an exercise emphasises (knowledge base, section 5).

    No exercise isolates one head; a target means "most of the work goes here".
    """

    CHEST_UPPER = "chest_upper"
    CHEST_MID = "chest_mid"
    CHEST_LOWER = "chest_lower"
    DELT_FRONT = "delt_front"
    DELT_SIDE = "delt_side"
    DELT_REAR = "delt_rear"
    BICEPS_LONG = "biceps_long"  # outer head
    BICEPS_SHORT = "biceps_short"  # inner head
    BRACHIALIS = "brachialis"
    TRICEPS_LONG = "triceps_long"
    TRICEPS_LATERAL = "triceps_lateral"
    TRICEPS_MEDIAL = "triceps_medial"
    LATS = "lats"
    MID_BACK = "mid_back"  # rhomboids and middle traps
    SPINAL_ERECTORS = "spinal_erectors"
    UPPER_TRAPS = "upper_traps"
    LOWER_TRAPS = "lower_traps"
    QUADS_VASTUS = "quads_vastus"
    RECTUS_FEMORIS = "rectus_femoris"
    HAMSTRINGS_HIP = "hamstrings_hip"  # worked by hinging
    HAMSTRINGS_KNEE = "hamstrings_knee"  # worked by curling
    GLUTE_MAX = "glute_max"
    GLUTE_MED = "glute_med"
    GASTROCNEMIUS = "gastrocnemius"  # upper calf, straight knee
    SOLEUS = "soleus"  # lower calf, bent knee
    UPPER_ABS = "upper_abs"
    LOWER_ABS = "lower_abs"
    OBLIQUES = "obliques"
    DEEP_CORE = "deep_core"
    FOREARM_FLEXORS = "forearm_flexors"
    FOREARM_EXTENSORS = "forearm_extensors"
    BRACHIORADIALIS = "brachioradialis"
    ADDUCTORS = "adductors"


# Which muscle group each head belongs to. A test checks that every head is listed.
HEAD_GROUP: dict[MuscleHead, MuscleGroup] = {
    MuscleHead.CHEST_UPPER: MuscleGroup.CHEST,
    MuscleHead.CHEST_MID: MuscleGroup.CHEST,
    MuscleHead.CHEST_LOWER: MuscleGroup.CHEST,
    MuscleHead.DELT_FRONT: MuscleGroup.SHOULDERS,
    MuscleHead.DELT_SIDE: MuscleGroup.SHOULDERS,
    MuscleHead.DELT_REAR: MuscleGroup.SHOULDERS,
    MuscleHead.BICEPS_LONG: MuscleGroup.BICEPS,
    MuscleHead.BICEPS_SHORT: MuscleGroup.BICEPS,
    MuscleHead.BRACHIALIS: MuscleGroup.BICEPS,
    MuscleHead.TRICEPS_LONG: MuscleGroup.TRICEPS,
    MuscleHead.TRICEPS_LATERAL: MuscleGroup.TRICEPS,
    MuscleHead.TRICEPS_MEDIAL: MuscleGroup.TRICEPS,
    MuscleHead.LATS: MuscleGroup.BACK,
    MuscleHead.MID_BACK: MuscleGroup.BACK,
    MuscleHead.SPINAL_ERECTORS: MuscleGroup.BACK,
    MuscleHead.UPPER_TRAPS: MuscleGroup.TRAPS,
    MuscleHead.LOWER_TRAPS: MuscleGroup.TRAPS,
    MuscleHead.QUADS_VASTUS: MuscleGroup.QUADS,
    MuscleHead.RECTUS_FEMORIS: MuscleGroup.QUADS,
    MuscleHead.HAMSTRINGS_HIP: MuscleGroup.HAMSTRINGS,
    MuscleHead.HAMSTRINGS_KNEE: MuscleGroup.HAMSTRINGS,
    MuscleHead.GLUTE_MAX: MuscleGroup.GLUTES,
    MuscleHead.GLUTE_MED: MuscleGroup.GLUTES,
    MuscleHead.GASTROCNEMIUS: MuscleGroup.CALVES,
    MuscleHead.SOLEUS: MuscleGroup.CALVES,
    MuscleHead.UPPER_ABS: MuscleGroup.CORE,
    MuscleHead.LOWER_ABS: MuscleGroup.CORE,
    MuscleHead.OBLIQUES: MuscleGroup.CORE,
    MuscleHead.DEEP_CORE: MuscleGroup.CORE,
    MuscleHead.FOREARM_FLEXORS: MuscleGroup.FOREARMS,
    MuscleHead.FOREARM_EXTENSORS: MuscleGroup.FOREARMS,
    MuscleHead.BRACHIORADIALIS: MuscleGroup.FOREARMS,
    MuscleHead.ADDUCTORS: MuscleGroup.ADDUCTORS,
}


class MovementSlot(StrEnum):
    """A job in a workout template; different exercises fill it for different users."""

    # Legs
    SQUAT = "squat"
    SINGLE_LEG = "single_leg"
    HINGE = "hinge"
    BRIDGE = "bridge"
    LEG_CURL = "leg_curl"
    LEG_EXTENSION = "leg_extension"
    CALVES = "calves"
    ADDUCTORS = "adductors"
    # Push
    HORIZONTAL_PUSH = "horizontal_push"
    VERTICAL_PUSH = "vertical_push"
    CHEST_FLY = "chest_fly"
    LATERAL_RAISE = "lateral_raise"
    FRONT_RAISE = "front_raise"
    TRICEPS = "triceps"
    # Pull
    HORIZONTAL_PULL = "horizontal_pull"
    VERTICAL_PULL = "vertical_pull"
    REAR_DELT = "rear_delt"
    TRAPS = "traps"
    BICEPS = "biceps"
    FOREARMS = "forearms"
    # Core
    BRACE = "brace"
    AB_CURL = "ab_curl"
    SIDE_AND_ROTATION = "side_and_rotation"
    LOWER_BACK = "lower_back"
    CARRY = "carry"
    # Cardio and mobility
    CONDITIONING = "conditioning"
    WARM_UP = "warm_up"
    COOL_DOWN = "cool_down"


class ExerciseType(StrEnum):
    COMPOUND = "compound"  # several joints move: squat, row, press
    ISOLATION = "isolation"  # one joint moves: curl, lateral raise
    CARDIO = "cardio"
    MOBILITY = "mobility"


class Impact(StrEnum):
    """How much jumping / pounding. Drives the knee, low-intensity and women-at-home filters."""

    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class XpSource(StrEnum):
    """What an XP award was for (ADR 0035)."""

    WORKOUT = "workout"  # a trained workout: 100 × the share of its sets done
    WEEK = "week"  # the week was kept (2 trained workouts)
    BEST = "best"  # new personal bests in a workout, 25 each, at most 3
    COMEBACK = "comeback"  # the first trained workout after a break
    BONUS = "bonus"  # the Locked-in bonus: the workout's XP once more
