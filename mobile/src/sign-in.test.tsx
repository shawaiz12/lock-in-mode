/**
 * Signing in with Google and out again (ADR 0051) through the REAL screens, with Google's
 * picker and the API faked:
 *
 *   Settings, the finish screen's offer, onboarding's first screen → the same button.
 *   New to us → linked: same account, nothing lost. Already has an account → asked first
 *   (straight away on onboarding, where there's nothing to lose). Sign out keeps the
 *   account and starts this phone again. Unsent training blocks leaving, never linking.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Alert, Linking } from 'react-native';

import { auth } from '@/api/client';
import type {
  BlockTrend,
  Buddy,
  ExerciseHistory,
  History,
  Me,
  Plan,
  Pro,
  Profile,
  Session,
  SessionResult,
  Week,
} from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { ApiError } from '@/api/problem';
import { begin } from '@/features/offline/journal';
import { JOURNAL_KEY } from '@/state/journal';
import { deviceTimeZone } from '@/state/reminders';
import { detail, row, workout, wardrobe, NO_STORE } from '@/test/fixtures';
import { default as storage, resetStorage, storedItem } from '@/test/kv-store';
import { setConnected } from '@/test/network';
import { google, GoogleProblem, resetGoogle } from '@/test/google';
import { resetNotifications, scheduled } from '@/test/notifications';

jest.mock('@/api/client', () => ({
  auth: {
    ensureSignedIn: jest.fn(async () => false),
    signInWithGoogle: jest.fn(async () => false),
    signOut: jest.fn(async () => {}),
    forget: jest.fn(async () => {}),
    onSignedOut: jest.fn(() => () => {}),
  },
  api: {},
}));

// Google's picker, faked (src/test/google.tsx).
jest.mock('@/api/google', () => jest.requireActual('@/test/google'));

jest.mock('@/api/endpoints', () => ({
  ...jest.requireActual('@/api/endpoints'),
  getProfileOrNull: jest.fn(),
  getOrCreatePlan: jest.fn(),
  getWorkout: jest.fn(),
  getOpenSessionOrNull: jest.fn(),
  startSession: jest.fn(),
  getExercise: jest.fn(),
  logSet: jest.fn(),
  deleteSet: jest.fn(),
  finishSession: jest.fn(),
  getMe: jest.fn(),
  updateMe: jest.fn(),
  getWeek: jest.fn(),
  getXp: jest.fn(),
  getBuddy: jest.fn(),
  getMuscles: jest.fn(),
  getBestsTotal: jest.fn(),
  getTotals: jest.fn(async () => ({ workouts: 23, sets: 1412, weeks_kept: 9 })),
  getPro: jest.fn(),
  sayProInterest: jest.fn(),
  getHistory: jest.fn(),
  getExerciseHistory: jest.fn(),
  getBlockTrends: jest.fn(),
  getGoogleClientId: jest.fn(),
  linkGoogle: jest.fn(),
  deleteAccount: jest.fn(),
  getFocus: jest.fn(async () => ({ focus: null, current: null, pro: false, choices: [] })),
  // Home's skill-track card (ADR 0048): none running.
  getTracks: jest.fn(async () => ({ tracks: [], pro: false, max_active: 2 })),
}));

jest.mock('@/ui/alerts', () => ({
  useAlerts: () => ({ countIn: jest.fn(), done: jest.fn(), ticked: jest.fn() }),
  useSoundCheck: () => ({ loaded: true, playing: false, play: jest.fn() }),
}));
jest.mock('expo-keep-awake', () => ({ useKeepAwake: jest.fn() }));

const api = jest.mocked(endpoints);
notifyManager.setScheduler((callback) => callback());
jest.setTimeout(120_000);

const PROFILE = {
  goal: 'build_muscle',
  level: 'beginner',
  location: 'gym',
  equipment: [],
  limits: [],
  days_per_week: 3,
  minutes_per_session: 45,
  women_home_track: false,
  prefers_bro_split: false,
  shoulder_day: 'push',
  obstacles: [],
  needs_low_intensity: false,
  safety_screened_at: '2026-11-24T10:05:00Z',
  pact_signed_at: '2026-11-24T10:06:00Z',
  pact_due: false,
  created_at: '2026-11-24T10:00:00Z',
  updated_at: '2026-11-24T10:00:00Z',
  bro_split_available: false,
} as Profile;

const PLAN: Plan = {
  id: 'plan-1',
  block_number: 1,
  focus: null,
  routine_kind: 'full_body',
  reasons: ['3 days a week: full body each time.'],
  weekdays: [0, 2, 4],
  uses_push_pull_legs: false,
  weeks: 5,
  created_at: '2026-11-24T10:00:00Z',
  next_workout_id: 'w1',
  block_complete: false,
  comeback: null,
  level_up: null,
  fitted_week: null,
  workouts: [
    { id: 'w1', position: 1, week: 1, kind: 'full_body', title: 'Full body A', format: 'straight_sets', recovery: false, total_minutes: 30, status: 'pending', comeback_week: null },
  ],
};

const WEEK: Week = {
  week_start: '2026-11-23',
  done: 1,
  planned: 3,
  keep_at: 2,
  kept: false,
  streak: 2,
  best_streak: 2,
  freezes: 0,
  freeze_cap: 2,
  last_week: 'kept',
};

const BUDDY: Buddy = { enabled: true, buddy: 'him', stage: 1, path: 'lean', kept_weeks: 1, next_stage_at: 4, win_back_left: 0, look: { band: 'gold', tee: 'orange' }, wardrobe: wardrobe(1) };

const FREE: Pro = {
  pro: false,
  source: null,
  ends_at: null,
  plans: [
    { plan: 'yearly', price_usd: 29.99, trial_days: 14 },
    { plan: 'monthly', price_usd: 4.99, trial_days: 0 },
  ],
  founding_discount_percent: 50,
  ...NO_STORE,
};

const PUSH_UP = { id: 'x-push', slug: 'push-up', name: 'Push-up', difficulty: 2 };
const SQUAT = { id: 'x-squat', slug: 'goblet-squat', name: 'Goblet squat', difficulty: 2 };

const HISTORY: History = {
  pro: false,
  exercises: [
    { exercise: PUSH_UP, measure: 'reps', first: 8, best: 14, workouts: 4, last_trained_at: '2026-12-07T10:00:00Z' },
    { exercise: SQUAT, measure: 'weight', first: 20, best: 20, workouts: 1, last_trained_at: '2026-12-05T10:00:00Z' },
  ],
};

const LIFT: ExerciseHistory = {
  exercise: PUSH_UP,
  measure: 'reps',
  points: [
    { finished_at: '2026-11-24T10:00:00Z', value: 8, sets: 3, volume: 22 },
    { finished_at: '2026-11-28T10:00:00Z', value: 12, sets: 3, volume: 33 },
    { finished_at: '2026-12-02T10:00:00Z', value: 11, sets: 3, volume: 32 },
    { finished_at: '2026-12-07T10:00:00Z', value: 14, sets: 3, volume: 38 },
  ],
  bests: [
    { at: '2026-11-28T10:00:00Z', kind: 'reps', value: 12, previous: 8 },
    { at: '2026-12-07T10:00:00Z', kind: 'reps', value: 14, previous: 12 },
  ],
};

const BLOCKS: BlockTrend[] = [
  { block: 1, started_at: '2026-10-20T10:00:00Z', current: false, workouts_planned: 15, workouts: 13, sets: 160, reps: 1400, volume_kg: 9000, hold_seconds: 300, bests: 9 },
  { block: 2, started_at: '2026-11-24T10:00:00Z', current: true, workouts_planned: 15, workouts: 4, sets: 52, reps: 480, volume_kg: 3100, hold_seconds: 90, bests: 2 },
];

function me(): Me {
  return {
    id: 'u1',
    is_guest: true,
    display_name: null,
    created_at: '2026-11-24T10:00:00Z',
    share_usage_data: true,
    time_zone: deviceTimeZone(),
    reminder: null,
    progress_summary: null,
  };
}

function session(): Session {
  return { id: 's1', workout_id: 'w1', started_at: '2026-11-25T10:00:00Z', finished_at: null, feedback: null, sets: [] };
}

function result(overrides: Partial<SessionResult> = {}): SessionResult {
  return {
    ...session(),
    finished_at: '2026-11-25T10:30:00Z',
    placements: [],
    progress: [],
    intervals: null,
    recovery_earned: false,
    next_workout_id: 'w2',
    block_complete: false,
    sign_in_offer: null,
    new_bests: [],
    week: WEEK,
    offer_reminder: false,
    offer_pro: false,
    ...overrides,
  };
}

beforeEach(() => {
  jest.clearAllMocks();
  resetStorage();
  resetNotifications();
  resetGoogle();
  setConnected(true);
  onlineManager.setOnline(true);
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: PLAN, justCreated: false });
  api.getWorkout.mockResolvedValue(workout({ main: [row('a', 'Push-up', { sets: 1, rest_seconds: 0 })] }));
  api.getOpenSessionOrNull.mockResolvedValue(null);
  api.startSession.mockResolvedValue(session());
  api.getExercise.mockImplementation(async (id: string) => detail(id));
  api.logSet.mockImplementation(async (where) => ({
    planned_exercise_id: where.plannedExerciseId,
    set_number: where.setNumber,
    reps: 8,
    weight_kg: null,
    seconds: null,
  }));
  api.finishSession.mockResolvedValue(result());
  api.getMe.mockResolvedValue(me());
  api.updateMe.mockImplementation(async (changes) => ({ ...me(), ...changes }) as Me);
  api.getWeek.mockResolvedValue(WEEK);
  api.getXp.mockResolvedValue({ total: 320, level: 3, xp_into: 20, xp_needed: 400 });
  api.getBuddy.mockResolvedValue(BUDDY);
  api.getMuscles.mockResolvedValue({ week_start: '2026-11-23', next_workout: null, groups: [] });
  api.getBestsTotal.mockResolvedValue(9);
  api.getPro.mockResolvedValue(FREE);
  api.sayProInterest.mockResolvedValue(undefined);
  api.getHistory.mockResolvedValue(HISTORY);
  api.getExerciseHistory.mockResolvedValue(LIFT);
  api.getBlockTrends.mockResolvedValue(BLOCKS);
  api.getGoogleClientId.mockResolvedValue('web.id');
  api.linkGoogle.mockResolvedValue({ ...me(), is_guest: false });
  api.deleteAccount.mockResolvedValue(undefined);
  jest.mocked(auth.signInWithGoogle).mockReset().mockResolvedValue(false);
  jest.mocked(auth.signOut).mockReset().mockResolvedValue(undefined);
  jest.mocked(auth.ensureSignedIn).mockReset().mockResolvedValue(false);
});

const tap = (target: string | RegExp | ReturnType<typeof screen.getByText>) =>
  fireEvent.press(typeof target === 'string' || target instanceof RegExp ? screen.getByText(target) : target);

async function wait(ms: number) {
  for (let waited = 0; waited < ms; waited += 50) {
    await act(async () => {
      await jest.advanceTimersByTimeAsync(50);
    });
  }
}

async function find(text: string | RegExp, withinMs = 1500) {
  for (let waited = 0; waited < withinMs; waited += 50) {
    const [element] = screen.queryAllByText(text);
    if (element) return element;
    await wait(50);
  }
  return screen.getByText(text);
}

async function findLabel(label: string | RegExp, withinMs = 1500) {
  for (let waited = 0; waited < withinMs; waited += 50) {
    const [element] = screen.queryAllByLabelText(label);
    if (element) return element;
    await wait(50);
  }
  return screen.getByLabelText(label);
}


const SIGN_IN = 'Sign in with Google';
const TAKEN = new ApiError(409, 'provider_account_in_use', 'This Google account already belongs to another user');
const UNSENT = JSON.stringify(begin('w1', 1, '2026-11-25T10:00:00Z'));

const signedIn = () => api.getMe.mockResolvedValue({ ...me(), is_guest: false });

async function openSettings() {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find('Move to another phone')).toBeOnTheScreen();
}

async function finishWorkoutOne() {
  await renderRouter('./src/app');
  await tap(await find('Lock In: workout 1'));
  await tap(await find('Lock In: start'));
  await tap(await find('✓ 8 reps'));
  await tap(await find('Just right'));
  expect(await find('Locked in.')).toBeOnTheScreen();
}

// --- linking: the usual case -----------------------------------------------------------------

it('Settings: a guest signs in, and it’s the same account with nothing dropped', async () => {
  storage.setItemSync(JOURNAL_KEY, UNSENT); // linking doesn't leave the account: no need to wait
  await openSettings();
  expect(screen.getByText('Guest account')).toBeOnTheScreen();
  expect(screen.queryByText('Sign out')).toBeNull(); // a guest could never get back

  await tap(await find(SIGN_IN));

  expect(await find('Your account')).toBeOnTheScreen();
  expect(google.askedWith).toEqual(['web.id']); // the server's client id
  expect(api.linkGoogle).toHaveBeenCalledWith('google-id-token');
  expect(auth.signInWithGoogle).not.toHaveBeenCalled();
  expect(storedItem(JOURNAL_KEY)).not.toBeNull();
  expect(screen.queryByText(SIGN_IN)).toBeNull();
  expect(screen.getByText('Sign out')).toBeOnTheScreen();
});

it('closing Google’s picker changes nothing and complains about nothing', async () => {
  google.token = null;
  await openSettings();
  await tap(await find(SIGN_IN));
  await wait(200);
  expect(api.linkGoogle).not.toHaveBeenCalled();
  expect(screen.getByText('Guest account')).toBeOnTheScreen();
  expect(screen.queryByText(/didn’t work/)).toBeNull();
});

it('a problem on Google’s side is said in words, and they can try again', async () => {
  google.problem = new GoogleProblem('Google Play services is missing.');
  await openSettings();
  await tap(await find(SIGN_IN));
  expect(await find('Google Play services is missing.')).toBeOnTheScreen();

  google.problem = null;
  await tap(SIGN_IN);
  expect(await find('Your account')).toBeOnTheScreen();
});

it('offline the button waits for a connection', async () => {
  await openSettings();
  await find(SIGN_IN);
  await act(async () => setConnected(false));
  expect(await find('Connect to the internet to sign in.')).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: SIGN_IN })).toBeDisabled();
});

// --- where there is no button ------------------------------------------------------------------

it('Expo Go, iPhone and web: no button, no question to the server, the move code instead', async () => {
  google.here = false;
  await openSettings();
  await wait(200);
  expect(screen.queryByText(SIGN_IN)).toBeNull();
  expect(api.getGoogleClientId).not.toHaveBeenCalled();
  expect(screen.getByText(/Use “Move to another phone”/)).toBeOnTheScreen();
});

it('switched off on the server: no button, and no Sign out they couldn’t come back from', async () => {
  api.getGoogleClientId.mockResolvedValue(null);
  signedIn();
  await openSettings();
  expect(await find('Your account')).toBeOnTheScreen();
  expect(screen.queryByText(SIGN_IN)).toBeNull();
  expect(screen.queryByText('Sign out')).toBeNull();
});

// --- that Google account already has an account ------------------------------------------------

it('asks before switching: Stay here keeps everything', async () => {
  api.linkGoogle.mockRejectedValue(TAKEN);
  await openSettings();
  await tap(await find(SIGN_IN));

  expect(await find('You already have an account')).toBeOnTheScreen();
  expect(screen.getByText(/stays behind/)).toBeOnTheScreen();
  expect(auth.signInWithGoogle).not.toHaveBeenCalled();

  await tap('Stay here');
  await wait(200);
  expect(screen.queryByText('You already have an account')).toBeNull();
  expect(auth.signInWithGoogle).not.toHaveBeenCalled();
});

it('Switch opens that account with the same token and drops this phone’s copy', async () => {
  storage.setItemSync(JOURNAL_KEY, JSON.stringify({ ...begin('w1', 1, '2026-11-25T10:00:00Z'), done: true }));
  api.linkGoogle.mockRejectedValue(TAKEN);
  await openSettings();
  await tap(await find(SIGN_IN));
  await find('You already have an account');
  const profileCalls = api.getProfileOrNull.mock.calls.length;

  await tap('Switch to that account');

  expect(await find('Lock In: workout 1')).toBeOnTheScreen();
  expect(auth.signInWithGoogle).toHaveBeenCalledWith('google-id-token');
  expect(google.askedWith).toHaveLength(1); // Google asked once, not twice
  expect(storedItem(JOURNAL_KEY)).toBeNull();
  expect(api.getProfileOrNull.mock.calls.length).toBeGreaterThan(profileCalls);
});

it('a workout waiting to be sent blocks the switch, so no training is lost', async () => {
  storage.setItemSync(JOURNAL_KEY, UNSENT);
  api.linkGoogle.mockRejectedValue(TAKEN);
  await openSettings();
  await tap(await find(SIGN_IN));
  await find('You already have an account');

  await tap('Switch to that account');

  expect(await find(/hasn’t been sent yet/)).toBeOnTheScreen();
  expect(auth.signInWithGoogle).not.toHaveBeenCalled();
  expect(storedItem(JOURNAL_KEY)).not.toBeNull();
});

it('signing in to an account that was being deleted says it’s safe again', async () => {
  const alert = jest.spyOn(Alert, 'alert').mockImplementation(() => {});
  api.linkGoogle.mockRejectedValue(TAKEN);
  jest.mocked(auth.signInWithGoogle).mockResolvedValue(true);
  await openSettings();
  await tap(await find(SIGN_IN));
  await tap(await find('Switch to that account'));
  await wait(300);
  expect(alert).toHaveBeenCalledWith('Welcome back', expect.stringMatching(/won’t be deleted/));
});

// --- onboarding's first screen -------------------------------------------------------------------

it('a new phone: Google opens the old account at once, no question', async () => {
  api.getProfileOrNull.mockResolvedValueOnce(null);
  api.linkGoogle.mockRejectedValue(TAKEN);
  await renderRouter('./src/app');
  expect(await find('What’s your goal?')).toBeOnTheScreen();

  await tap(await find(SIGN_IN));

  expect(await find('Lock In: workout 1')).toBeOnTheScreen();
  expect(auth.signInWithGoogle).toHaveBeenCalledWith('google-id-token');
});

it('someone new who signs in first is saved, and the questions carry on', async () => {
  api.getProfileOrNull.mockResolvedValue(null);
  await renderRouter('./src/app');
  await tap(await find(SIGN_IN));

  expect(await find('Saved to your Google account.')).toBeOnTheScreen();
  expect(screen.getByText('What’s your goal?')).toBeOnTheScreen();
  expect(auth.signInWithGoogle).not.toHaveBeenCalled();
});

// --- the finish screen's offer (ADR 0026) ---------------------------------------------------------

const OFFER = result({
  sign_in_offer: {
    milestone: 'workout_3',
    summary: {
      workouts_finished: 3,
      sets_logged: 41,
      exercises_with_own_numbers: 0,
      exercises_left_out: 0,
      strength_test_moves: 0,
      lines: ['3 workouts finished', '41 sets logged'],
    },
  },
});

it('the offer shows their numbers and the button, then says it’s saved', async () => {
  api.finishSession.mockResolvedValue(OFFER);
  await finishWorkoutOne();
  expect(await find('41 sets logged')).toBeOnTheScreen();

  await tap(await find(SIGN_IN));

  expect(await find('Saved to your Google account.')).toBeOnTheScreen();
  expect(screen.queryByText(SIGN_IN)).toBeNull();
  expect(screen.getByText('Locked in.')).toBeOnTheScreen(); // still on their finish screen
});

it('without Google here, the offer promises nothing that isn’t there', async () => {
  google.here = false;
  api.finishSession.mockResolvedValue(OFFER);
  await finishWorkoutOne();
  expect(await find('41 sets logged')).toBeOnTheScreen();
  expect(screen.queryByText(SIGN_IN)).toBeNull();
  expect(screen.getByText(/Settings → Move to another phone/)).toBeOnTheScreen();
});

// --- signing out and deleting ----------------------------------------------------------------------

it('Sign out asks first, then this phone starts again with nothing of the old account', async () => {
  signedIn();
  await openSettings();
  scheduled.push({} as (typeof scheduled)[number]); // their reminder
  await tap(await find('Sign out'));
  expect(await find('Sign out?')).toBeOnTheScreen();
  expect(auth.signOut).not.toHaveBeenCalled();
  api.getProfileOrNull.mockResolvedValue(null);

  await tap(screen.getByRole('button', { name: 'Sign out' }));

  expect(await find('What’s your goal?')).toBeOnTheScreen();
  expect(auth.signOut).toHaveBeenCalledTimes(1);
  expect(google.forgotten).toBe(1);
  expect(scheduled).toHaveLength(0);
});

it('a workout waiting to be sent blocks signing out', async () => {
  storage.setItemSync(JOURNAL_KEY, UNSENT);
  signedIn();
  await openSettings();
  await tap(await find('Sign out'));
  await find('Sign out?');
  await tap(screen.getByRole('button', { name: 'Sign out' }));
  expect(await find(/hasn’t been sent yet/)).toBeOnTheScreen();
  expect(auth.signOut).not.toHaveBeenCalled();
});

it('deleting a Google account says 30 days, and Google is forgotten here too', async () => {
  signedIn();
  await openSettings();
  await find('Your account');
  await tap('Delete account');
  expect(await find(/erased after 30 days/)).toBeOnTheScreen();
  await tap('Delete my account');
  await wait(300);
  expect(api.deleteAccount).toHaveBeenCalled();
  expect(google.forgotten).toBe(1);
});

it('Settings opens the privacy policy and the terms (Google Play wants both)', async () => {
  const open = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  await openSettings();
  await tap('Privacy policy');
  expect(open).toHaveBeenLastCalledWith('https://lockinmode.org/privacy');
  await tap('Terms of service');
  expect(open).toHaveBeenLastCalledWith('https://lockinmode.org/terms');
});
