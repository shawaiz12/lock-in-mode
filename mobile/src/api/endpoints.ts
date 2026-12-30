/**
 * Every API call the app makes, as plain async functions. Screens never call `api`
 * directly: they use these (through TanStack Query), so the "what does a 404 mean here"
 * rules from docs/errors.md live in one place.
 * .NET: a small service class over the generated client.
 */
import { api } from './client';
import { isApiError, toApiError } from './problem';
import type { components } from './schema';

type Schemas = components['schemas'];
export type Profile = Schemas['ProfileRead'];
export type ProfileWrite = Schemas['ProfileWrite'];
export type SafetyScreen = Schemas['SafetyScreen'];
export type Plan = Schemas['PlanRead'];
export type WorkoutSummary = Schemas['WorkoutSummary'];
export type WorkoutDetail = Schemas['WorkoutDetail'];
export type PlannedExercise = Schemas['PlannedExerciseRead'];
export type ExerciseDetail = Schemas['ExerciseDetail'];
export type Session = Schemas['SessionRead'];
export type SetLog = Schemas['SetLogRead'];
export type SetLogWrite = Schemas['SetLogWrite'];
export type SessionResult = Schemas['SessionResult'];
export type Feedback = Schemas['Feedback'];
export type SwapReason = Schemas['SwapReason'];
export type SwapResult = Schemas['SwapResult'];
export type BodyArea = Schemas['BodyArea'];
export type BodyLimit = Schemas['BodyLimit'];
export type Me = Schemas['UserRead'];
export type MeUpdate = Schemas['UserUpdate'];
export type Reminder = Schemas['Reminder'];
export type Week = Schemas['WeekRead'];
export type Totals = components['schemas']['TotalsRead'];
export type Buddy = Schemas['BuddyRead'];
export type BuddyChoice = Schemas['Buddy'];
export type NewBest = Schemas['NewBest'];
export type XpLevel = Schemas['XpLevel'];
export type XpGained = Schemas['XpGained'];
export type Muscles = Schemas['MusclesRead'];
export type MuscleGroup = Schemas['MuscleGroup'];
export type MuscleHead = Schemas['MuscleHead'];
export type LeavingReason = Schemas['LeavingReason'];
export type MoveCode = Schemas['MoveCodeRead'];
export type Pro = Schemas['ProRead'];
export type ProPlan = Schemas['ProPlan'];
export type ProPlacement = Schemas['ProPlacement'];
export type History = Schemas['HistoryRead'];
export type ExerciseProgress = Schemas['ExerciseProgress'];
export type ExerciseHistory = Schemas['ExerciseHistory'];
export type PastWorkout = Schemas['PastWorkout'];
export type PastWorkouts = Schemas['PastWorkouts'];
export type PastWorkoutDetail = Schemas['PastWorkoutDetail'];
export type PastExercise = Schemas['PastExercise'];
export type PastSet = Schemas['PastSet'];
export type WorkoutEditRead = Schemas['WorkoutEditRead'];
export type EditChoice = Schemas['EditChoice'];
export type EditItem = Schemas['EditItem'];
export type EditTrains = Schemas['EditTrains'];
export type LiveChoices = Schemas['LiveChoices'];
export type Customizing = Schemas['CustomizingRead'];
export type Ads = Schemas['AdsRead'];
export type EditCheckRead = Schemas['EditCheckRead'];
export type BlockTrend = Schemas['BlockTrend'];
export type FocusPicker = Schemas['FocusRead'];
export type Focus = Schemas['Focus'];
export type SplitRead = Schemas['SplitRead'];
export type ThisWeek = Schemas['ThisWeekRead'];
export type SplitCheck = Schemas['SplitCheckRead'];
export type SplitArea = Schemas['SplitArea'];
export type RoutineKind = Schemas['RoutineKind'];
export type TracksRead = Schemas['TracksRead'];
export type FinishersRead = Schemas['FinishersRead'];
export type SkillTrack = Schemas['SkillTrack'];
export type TrackMoment = Schemas['TrackMoment'];

/** openapi-fetch returns { data } or { error }; this turns the error into an ApiError. */
function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.data !== undefined) return result.data;
  throw toApiError(result.response.status, result.error);
}

/** For responses with no body (204): success is enough. */
function unwrapEmpty(result: { error?: unknown; response: Response }): void {
  if (result.response.ok) return;
  throw toApiError(result.response.status, result.error);
}

/** The onboarding answers, or null before onboarding is done (404 profile_not_found). */
export async function getProfileOrNull(): Promise<Profile | null> {
  try {
    return unwrap(await api.GET('/api/v1/me/profile'));
  } catch (error) {
    if (isApiError(error, 'profile_not_found')) return null;
    throw error;
  }
}

/** PUT replaces the whole profile (send every answer). Changed answers rebuild an
 * untouched plan on the server (ADR 0017). */
export async function saveProfile(profile: ProfileWrite): Promise<Profile> {
  return unwrap(await api.PUT('/api/v1/me/profile', { body: profile }));
}

/** The account: settings (time zone, reminder) and, for guests, what they'd lose. */
export async function getMe(): Promise<Me> {
  return unwrap(await api.GET('/api/v1/me'));
}

/** Change only what's sent (PATCH): the time zone, the reminder (null turns it off). */
export async function updateMe(changes: Partial<MeUpdate>): Promise<Me> {
  return unwrap(await api.PATCH('/api/v1/me', { body: changes }));
}

/** Google's client id for this server, or null: Google sign-in is off (ADR 0051). */
export async function getGoogleClientId(): Promise<string | null> {
  return unwrap(await api.GET('/api/v1/auth/providers')).google_client_id;
}

/** Save this account to a Google account (ADR 0006, 0051): same account, same progress.
 * 409 `provider_account_in_use`: that Google account already has a Lock In Mode account. */
export async function linkGoogle(idToken: string): Promise<Me> {
  return unwrap(await api.POST('/api/v1/me/link/google', { body: { id_token: idToken } }));
}

/** This week's ring and the weekly streak (ADR 0034). */
export async function getWeek(): Promise<Week> {
  return unwrap(await api.GET('/api/v1/me/week'));
}

/** Who they train with and the build stage (ADR 0038). 404 before onboarding. */
export async function getBuddy(): Promise<Buddy> {
  return unwrap(await api.GET('/api/v1/me/buddy'));
}

/** Pick or switch Mr. / Ms. Locked-In (ADR 0038). Switching keeps the stage. */
export async function pickBuddy(buddy: BuddyChoice): Promise<Buddy> {
  return unwrap(await api.PUT('/api/v1/me/buddy', { body: { buddy } }));
}

/** Save the buddy's band and tee colours (ADR 0045). 403 `pro_required` for a colour they
 * can't wear yet: the app only lets them try those on. */
export async function dressBuddy(look: Buddy['look']): Promise<Buddy> {
  return unwrap(await api.PUT('/api/v1/me/buddy/look', { body: look }));
}

/** The Lock In level and XP (ADR 0035). */
export async function getXp(): Promise<XpLevel> {
  return unwrap(await api.GET('/api/v1/me/xp'));
}

/** The optional name (Settings; null clears it). */
export async function saveDisplayName(name: string | null): Promise<void> {
  unwrap(await api.PATCH('/api/v1/me', { body: { display_name: name } }));
}

/** The muscle map (ADR 0036): every group and head, this week's sets, the next workout. */
export async function getMuscles(): Promise<Muscles> {
  return unwrap(await api.GET('/api/v1/me/muscles'));
}

/** Every new best so far, for the "new bests" tile (ADR 0036). */
export async function getBestsTotal(): Promise<number> {
  return unwrap(await api.GET('/api/v1/me/bests')).total;
}

/** Lifetime totals (ADR 0053): workouts, sets and weeks kept. They only go up. */
export async function getTotals(): Promise<Totals> {
  return unwrap(await api.GET('/api/v1/me/totals'));
}

/** A one-time code that signs another phone into this account (ADR 0042). */
export async function makeMoveCode(): Promise<MoveCode> {
  return unwrap(await api.POST('/api/v1/me/move-code'));
}

/** Free or Pro, and what the Pro screen offers (ADR 0041). */
export async function getPro(): Promise<Pro> {
  return unwrap(await api.GET('/api/v1/me/pro'));
}

/** We just bought or restored something: the server asks the store what's true (ADR 0054).
 * 503 store_unavailable: nothing is lost, ask again. */
export async function refreshPro(): Promise<Pro> {
  return unwrap(await api.POST('/api/v1/me/pro/refresh'));
}

/** "Get Pro" tapped before buying opens: counted on the server, nothing else (ADR 0041). */
export async function sayProInterest(plan: ProPlan, placement: ProPlacement): Promise<void> {
  unwrapEmpty(await api.POST('/api/v1/me/pro/interest', { body: { plan, placement } }));
}

/** The focus picker (ADR 0046): free to look at, with what each focus adds to their plan. */
export async function getFocus(): Promise<FocusPicker> {
  return unwrap(await api.GET('/api/v1/me/focus'));
}

/** Save the focus for the next blocks (Pro). 403 pro_required when free; 409
 * focus_doesnt_fit when it has no room in their plan. null: balanced. */
export async function pickFocus(focus: Focus | null): Promise<FocusPicker> {
  return unwrap(await api.PUT('/api/v1/me/focus', { body: { focus } }));
}

/** Changing a workout (ADR 0057): what can go in it. 409 session_in_progress once started. */
export async function getWorkoutEdit(workoutId: string): Promise<WorkoutEditRead> {
  return unwrap(await api.GET('/api/v1/workouts/{workout_id}/edit', { params: { path: { workout_id: workoutId } } }));
}

/** How long it takes this way, and friendly notes. Saves nothing. */
export async function checkWorkoutEdit(workoutId: string, exercises: EditItem[]): Promise<EditCheckRead> {
  return unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/edit/check', {
      params: { path: { workout_id: workoutId } },
      body: { exercises },
    }),
  );
}

/** Save it: this workout (free) or this day in every week (Pro, else 403 pro_required). */
export async function saveWorkoutEdit(workoutId: string, exercises: EditItem[], everyWeek: boolean): Promise<WorkoutDetail> {
  return unwrap(
    await api.PUT('/api/v1/workouts/{workout_id}/edit', {
      params: { path: { workout_id: workoutId } },
      body: { exercises, every_week: everyWeek },
    }),
  );
}

/** One step back: this workout's change, else the way its day is kept. */
export async function undoWorkoutEdit(workoutId: string): Promise<WorkoutDetail> {
  return unwrap(await api.DELETE('/api/v1/workouts/{workout_id}/edit', { params: { path: { workout_id: workoutId } } }));
}

/** Picking a split (ADR 0047): this block's routine, the ready-made options, their own. */
export async function getThisWeek(): Promise<ThisWeek> {
  return unwrap(await api.GET('/api/v1/me/this-week'));
}

/** What's left of this week becomes `workouts` workouts of this split. The block's new shape. */
export async function changeThisWeek(workouts: number, split: Schemas['FitSplit']): Promise<Plan> {
  return unwrap(await api.PUT('/api/v1/me/this-week', { body: { workouts, split } }));
}

export async function undoThisWeek(): Promise<Plan> {
  return unwrap(await api.DELETE('/api/v1/me/this-week'));
}

export async function getSplit(): Promise<SplitRead> {
  return unwrap(await api.GET('/api/v1/me/split'));
}

/** A new time per workout saved with a split (ADR 0049). null = no limit. */
export type NewTime = { minutes: number | null };
type SessionMinutes = NonNullable<Schemas['SplitWrite']['minutes_per_session']>;

function timeBody(newTime?: NewTime): { minutes_per_session?: SessionMinutes | null } {
  return newTime ? { minutes_per_session: newTime.minutes as SessionMinutes | null } : {};
}

/** Switch to a ready-made split, or null for ours (free), maybe with a new time per
 * workout. A new block starts now. */
export async function pickSplit(split: RoutineKind | null, newTime?: NewTime): Promise<SplitRead> {
  return unwrap(await api.PUT('/api/v1/me/split', { body: { split, ...timeBody(newTime) } }));
}

/** The plan check for their own split, as they build it (free to try). */
export async function checkOwnSplit(days: SplitArea[][]): Promise<SplitCheck> {
  return unwrap(await api.POST('/api/v1/me/split/check', { body: { days } }));
}

/** Save their own split, maybe with a new time per workout, and start a new block with
 * it (Pro). 409 split_check_failed. */
export async function saveOwnSplit(days: SplitArea[][], newTime?: NewTime): Promise<SplitRead> {
  return unwrap(await api.PUT('/api/v1/me/split/custom', { body: { days, ...timeBody(newTime) } }));
}

/** Skill tracks (ADR 0048): every track's steps and their progress (free to look). */
/** Build-your-own finishers (ADR 0050): each strength day, its moves and their picks (free). */
export async function getFinishers(): Promise<FinishersRead> {
  return unwrap(await api.GET('/api/v1/me/finishers'));
}

/** Save their finishers (Pro): day key -> move, for every day that gets one. */
export async function saveFinishers(days: Record<string, string>): Promise<FinishersRead> {
  return unwrap(await api.PUT('/api/v1/me/finishers', { body: { days } }));
}

export async function getTracks(): Promise<TracksRead> {
  return unwrap(await api.GET('/api/v1/me/tracks'));
}

/** Start or go on with a track (Pro), from a step or where they were. 409
 * too_many_tracks / track_not_available. */
export async function startTrack(track: SkillTrack, step: string | null): Promise<TracksRead> {
  return unwrap(await api.PUT('/api/v1/me/tracks/{track}', { params: { path: { track } }, body: { step } }));
}

/** Stop a track (free): its sets leave the workouts to do; the step is kept. */
export async function stopTrack(track: SkillTrack): Promise<TracksRead> {
  return unwrap(await api.DELETE('/api/v1/me/tracks/{track}', { params: { path: { track } } }));
}

/** Every exercise trained so far, first top set → best (free, ADR 0041). */
export async function getHistory(): Promise<History> {
  return unwrap(await api.GET('/api/v1/me/history'));
}

/** Every past workout, newest first, a page at a time (free, ADR 0056). */
export async function getPastWorkouts(before: string | null, limit = 20): Promise<PastWorkouts> {
  return unwrap(
    await api.GET('/api/v1/me/workouts', { params: { query: { limit, ...(before ? { before } : {}) } } }),
  );
}

/** One past workout, set by set. 404 past_workout_not_found: nothing was ticked in it. */
export async function getPastWorkout(workoutId: string): Promise<PastWorkoutDetail> {
  return unwrap(await api.GET('/api/v1/me/workouts/{workout_id}', { params: { path: { workout_id: workoutId } } }));
}

/** Fix a wrong number in a finished workout. Answers the workout as it is now. */
export async function fixPastSet(
  where: { workoutId: string; plannedExerciseId: string; setNumber: number },
  body: Schemas['PastSetFix'],
): Promise<PastWorkoutDetail> {
  return unwrap(
    await api.PUT('/api/v1/me/workouts/{workout_id}/sets/{planned_exercise_id}/{set_number}', {
      params: {
        path: {
          workout_id: where.workoutId,
          planned_exercise_id: where.plannedExerciseId,
          set_number: where.setNumber,
        },
      },
      body,
    }),
  );
}

/** One lift over time (Pro). 403 pro_required when free; 404 exercise_not_trained. */
export async function getExerciseHistory(exerciseId: string): Promise<ExerciseHistory> {
  return unwrap(
    await api.GET('/api/v1/me/history/exercises/{exercise_id}', {
      params: { path: { exercise_id: exerciseId } },
    }),
  );
}

/** How each block compares (Pro). 403 pro_required when free. */
export async function getBlockTrends(): Promise<BlockTrend[]> {
  return unwrap(await api.GET('/api/v1/me/history/blocks')).blocks;
}

/** The Lock In pact (ADR 0036): the last onboarding step. The drawing stays on the phone. */
export async function signPact(): Promise<Profile> {
  return unwrap(await api.POST('/api/v1/me/pact'));
}

/** "Download my data" (ADR 0027): everything stored about the account, as one object.
 * 429 rate_limited after 3 in an hour. */
export async function exportMyData(): Promise<unknown> {
  return unwrap(await api.GET('/api/v1/me/export'));
}

/** Delete the account (ADR 0024). A guest is erased at once (204). */
export async function deleteAccount(reason: LeavingReason | null): Promise<void> {
  unwrapEmpty(
    await api.DELETE('/api/v1/me', { params: { query: reason ? { reason } : {} } }),
  );
}

/** Only the result is stored on the server, never the four answers (ADR 0012). */
export async function submitSafetyScreen(answers: SafetyScreen): Promise<Profile> {
  return unwrap(await api.POST('/api/v1/me/safety-screen', { body: answers }));
}

export type CurrentPlan = { plan: Plan; justCreated: boolean };

/** The current plan; on the very first visit there is none yet, so build it
 * (POST /plans) and say so, for the "Building your plan" reveal. */
export async function getOrCreatePlan(): Promise<CurrentPlan> {
  try {
    return { plan: unwrap(await api.GET('/api/v1/plans/current')), justCreated: false };
  } catch (error) {
    if (!isApiError(error, 'plan_not_found')) throw error;
  }
  try {
    return { plan: unwrap(await api.POST('/api/v1/plans', { body: null })), justCreated: true };
  } catch (error) {
    // Two screens asked at once and the other one built it first: just read it.
    if (!isApiError(error, 'plan_in_progress')) throw error;
    return { plan: unwrap(await api.GET('/api/v1/plans/current')), justCreated: false };
  }
}

export async function getWorkout(workoutId: string): Promise<WorkoutDetail> {
  return unwrap(
    await api.GET('/api/v1/workouts/{workout_id}', {
      params: { path: { workout_id: workoutId } },
    }),
  );
}

/** Steps, cues and the common mistake ("How to do it"), plus the kit (weights or not). */
export async function getExercise(exerciseId: string): Promise<ExerciseDetail> {
  return unwrap(
    await api.GET('/api/v1/exercises/{exercise_id}', {
      params: { path: { exercise_id: exerciseId } },
    }),
  );
}

/** The workout in progress, or null when there is none (404 session_not_found). */
export async function getOpenSessionOrNull(): Promise<Session | null> {
  try {
    return unwrap(await api.GET('/api/v1/sessions/current'));
  } catch (error) {
    if (isApiError(error, 'session_not_found')) return null;
    throw error;
  }
}

/** "Lock In: start". Starts the next workout, or continues it if it's already open (the
 * server answers 201 or 200 with the same session), so calling it twice is safe.
 * `startedAt`: when the phone started it (ADR 0033: it may have been offline).
 * 409 not_next_workout: the plan moved on (refresh it). */
export async function startSession(workoutId: string, startedAt?: string): Promise<Session> {
  return unwrap(
    await api.POST('/api/v1/sessions', { body: { workout_id: workoutId, started_at: startedAt ?? null } }),
  );
}

type SetPath = { sessionId: string; plannedExerciseId: string; setNumber: number };

function setPath({ sessionId, plannedExerciseId, setNumber }: SetPath) {
  return {
    path: { session_id: sessionId, planned_exercise_id: plannedExerciseId, set_number: setNumber },
  };
}

/** Tick a set. PUT: sending it again (a retry, an edit) replaces it. `logged_at` in the
 * body: when the phone ticked it (ADR 0033). */
export async function logSet(where: SetPath, body: SetLogWrite): Promise<SetLog> {
  return unwrap(
    await api.PUT('/api/v1/sessions/{session_id}/sets/{planned_exercise_id}/{set_number}', {
      params: setPath(where),
      body,
    }),
  );
}

/** Untick a set (a mis-tap). */
export async function deleteSet(where: SetPath): Promise<void> {
  unwrapEmpty(
    await api.DELETE('/api/v1/sessions/{session_id}/sets/{planned_exercise_id}/{set_number}', {
      params: setPath(where),
    }),
  );
}

/** Finish, early or not: it counts either way. No feedback = skipped, never "just right".
 * `finishedAt`: when the phone finished it (ADR 0033). */
export async function finishSession(
  sessionId: string,
  feedback: Feedback | null,
  finishedAt?: string,
): Promise<SessionResult> {
  return unwrap(
    await api.POST('/api/v1/sessions/{session_id}/finish', {
      params: { path: { session_id: sessionId } },
      body: { feedback, finished_at: finishedAt ?? null },
    }),
  );
}

/** Skip the next workout (not started). 409 session_in_progress: started, offer finishing. */
export async function skipWorkout(workoutId: string): Promise<void> {
  unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/skip', {
      params: { path: { workout_id: workoutId } },
    }),
  );
}

/** "This hurts, swap it" (for good) or "Show another" (today only), ADR 0020.
 * 409 exercise_changed: a double tap already swapped it. 409 no_other_exercise: "Show
 * another" has nothing else. */
/** May they change a workout now (ADR 0061)? Pro always; free: one workout a month. */
export async function getCustomizing(): Promise<Customizing> {
  return unwrap(await api.GET('/api/v1/me/customizing'));
}

/** They watched an ad video to change this workout too (ADR 0062). Safe to send again.
 * 409 no_video_left: this month's are used. */
export async function openByVideo(workoutId: string): Promise<Customizing> {
  return unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/watched-video', { params: { path: { workout_id: workoutId } } }),
  );
}

/** Which ads this person may get (ADR 0062). Asked only by an app that can show them. */
export async function getAds(): Promise<Ads> {
  return unwrap(await api.GET('/api/v1/me/ads'));
}

/** While they train: every exercise they can pick instead, or add. */
export async function getLiveChoices(workoutId: string): Promise<LiveChoices> {
  return unwrap(
    await api.GET('/api/v1/workouts/{workout_id}/choices', { params: { path: { workout_id: workoutId } } }),
  );
}

/** Another exercise in this place, today only. The sets already done stay with the old one. */
export async function pickExercise(
  workoutId: string,
  row: { id: string; exerciseId: string },
  pick: string,
): Promise<WorkoutDetail> {
  return unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/exercises/{planned_exercise_id}/pick', {
      params: { path: { workout_id: workoutId, planned_exercise_id: row.id } },
      body: { exercise_id: row.exerciseId, pick },
    }),
  );
}

/** One more exercise at the end of the main block, today only. */
export async function addExercise(workoutId: string, pick: string): Promise<WorkoutDetail> {
  return unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/exercises', {
      params: { path: { workout_id: workoutId } },
      body: { pick },
    }),
  );
}

export async function swapExercise(
  workoutId: string,
  plannedExerciseId: string,
  exerciseId: string,
  reason: SwapReason,
): Promise<SwapResult> {
  return unwrap(
    await api.POST('/api/v1/workouts/{workout_id}/exercises/{planned_exercise_id}/swap', {
      params: { path: { workout_id: workoutId, planned_exercise_id: plannedExerciseId } },
      body: { exercise_id: exerciseId, reason },
    }),
  );
}

/** The optional "Where does it hurt?". May come back with a limit to offer after the
 * workout (never during it: changing the profile ends the workout, ADR 0020). */
export async function sayWhereItHurts(exerciseId: string, area: BodyArea): Promise<BodyLimit | null> {
  const result = unwrap(
    await api.PATCH('/api/v1/me/swapped-out/{exercise_id}', {
      params: { path: { exercise_id: exerciseId } },
      body: { body_area: area },
    }),
  );
  return result.suggest_limit ?? null;
}

/** The next block, once this one is complete. `levelUp`: "Ready for more?" said yes.
 * 409 plan_in_progress: a double tap already started it (read the plan instead). */
export async function startNextBlock(levelUp: boolean): Promise<Plan> {
  try {
    return unwrap(await api.POST('/api/v1/plans', { body: { level_up: levelUp } }));
  } catch (error) {
    if (!isApiError(error, 'plan_in_progress')) throw error;
    return unwrap(await api.GET('/api/v1/plans/current'));
  }
}

/** A full PUT body from what the server has, with some answers changed. Used by the
 * plan screen's small choices (shoulder day, bro split). */
export function profileWithChanges(profile: Profile, changes: Partial<ProfileWrite>): ProfileWrite {
  return {
    goal: profile.goal,
    level: profile.level,
    location: profile.location,
    equipment: profile.equipment,
    limits: profile.limits,
    days_per_week: profile.days_per_week,
    minutes_per_session: (profile.minutes_per_session ?? null) as ProfileWrite['minutes_per_session'],
    women_home_track: profile.women_home_track,
    prefers_bro_split: profile.prefers_bro_split,
    shoulder_day: profile.shoulder_day,
    obstacles: profile.obstacles,
    ...changes,
  };
}
