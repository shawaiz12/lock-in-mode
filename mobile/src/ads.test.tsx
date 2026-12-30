/**
 * Ads for free accounts (ADR 0062) through the REAL screens, with Google's ads (src/test/ads.tsx)
 * and our API faked:
 *
 *   after a workout: once a day, on the way Home, never when leaving halfway
 *   the card: on two screens, only with something of theirs on it
 *   the video: opens one more workout for changes, only when they tap it and watch it
 *   Pro, or switched off: nothing anywhere
 *   Settings: personalized or not, and Google's form where the law wants one
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Linking } from 'react-native';

import { auth } from '@/api/client';
import type {
  Ads,
  Buddy,
  Customizing,
  ExerciseProgress,
  PastWorkouts,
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
import { deviceTimeZone } from '@/state/reminders';
import { detail, row, workout, wardrobe, NO_STORE } from '@/test/fixtures';
import { resetStorage } from '@/test/kv-store';
import { setConnected } from '@/test/network';
import { resetGoogle } from '@/test/google';
import { resetNotifications } from '@/test/notifications';
import { resetStore } from '@/test/store';
import { ads as shown, resetAds } from '@/test/ads';
import { forgetAds } from '@/state/ads';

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

// Google's ads, faked (src/test/ads.tsx).
jest.mock('@/api/ads', () => jest.requireActual('@/test/ads'));

// Google Play and RevenueCat, faked (src/test/store.ts).
jest.mock('@/api/store', () => jest.requireActual('@/test/store'));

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
  getAds: jest.fn(),
  getCustomizing: jest.fn(),
  openByVideo: jest.fn(),
  getPastWorkouts: jest.fn(),
  refreshPro: jest.fn(),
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

const ON: Ads = { running: true, units: { full_screen: 'full', card: 'card', video: 'video' } };
/** Another workout has this month's free change. */
const USED_UP: Customizing = { pro: false, workout_ids: ['w0'], free_used: true, videos_left: 2, next_on: '2100-02-01' };
const SESSION: Session = { id: 's1', workout_id: 'w1', started_at: '2026-11-25T10:00:00Z', finished_at: null, feedback: null, sets: [] };
const DONE: SessionResult = {
  ...SESSION, finished_at: '2026-11-25T10:30:00Z', placements: [], progress: [], intervals: null, recovery_earned: false,
  next_workout_id: 'w1', block_complete: false, sign_in_offer: null,
};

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

beforeEach(() => {
  jest.clearAllMocks();
  resetStorage();
  resetNotifications();
  resetGoogle();
  resetStore();
  setConnected(true);
  onlineManager.setOnline(true);
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: PLAN, justCreated: false });
  api.getWorkout.mockResolvedValue(workout({ main: [row('a', 'Push-up', { sets: 1, rest_seconds: 0 })] }));
  api.getOpenSessionOrNull.mockResolvedValue(null);
  api.getExercise.mockImplementation(async (id: string) => detail(id));
  api.getMe.mockResolvedValue(me());
  api.updateMe.mockImplementation(async (changes) => ({ ...me(), ...changes }) as Me);
  api.getWeek.mockResolvedValue(WEEK);
  api.getXp.mockResolvedValue({ total: 320, level: 3, xp_into: 20, xp_needed: 400 });
  api.getBuddy.mockResolvedValue(BUDDY);
  api.getMuscles.mockResolvedValue({ week_start: '2026-11-23', next_workout: null, groups: [] });
  api.getBestsTotal.mockResolvedValue(9);
  api.getPro.mockResolvedValue(FREE);
  api.getAds.mockResolvedValue(ON);
  api.getCustomizing.mockResolvedValue(USED_UP);
  api.getPastWorkouts.mockResolvedValue({ workouts: [], next: null });
  api.startSession.mockResolvedValue(SESSION);
  api.logSet.mockResolvedValue({ planned_exercise_id: 'a', set_number: 1, reps: 8, weight_kg: null, seconds: null });
  api.finishSession.mockResolvedValue(DONE);
  resetAds();
  forgetAds();
  api.getHistory.mockResolvedValue({ pro: false, exercises: [] });
  jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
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



async function openPlayer() {
  await renderRouter('./src/app');
  await tap(await find('Lock In: workout 1'));
  await tap(await find('Lock In: start'));
  await find(/^✓ 8 reps/);
}

const shows = () => shown.log.filter((line) => line === 'full screen').length;

/** Start to finish, and "Done". */
async function doWorkout() {
  await tap(await find('Lock In: workout 1'));
  await tap(await find('Lock In: start'));
  await tap(await find(/^✓ 8 reps/));
  await tap(await find('Just right'));
  await find('Locked in.');
  const before = shows();
  await wait(500);
  expect(shows()).toBe(before); // not over their results
  await tap(await find(DONE_BUTTON));
  await find('Lock In: workout 1');
}
const DONE_BUTTON = /^Lock In: /;

// --- after a workout -------------------------------------------------------------------------

it('one full-screen ad after a workout, on the way Home, once a day', async () => {
  await renderRouter('./src/app');
  await doWorkout();
  expect(shown.log).toEqual(['start', 'prepare full personal', 'full screen']);

  // Another workout the same day: not even loaded.
  await doWorkout();
  expect(shown.log.filter((line) => line !== 'start')).toEqual(['prepare full personal', 'full screen']);

  jest.setSystemTime(Date.now() + 24 * 60 * 60 * 1000);
  await doWorkout();
  expect(shows()).toBe(2);
});

it('nothing while they train, and none for leaving halfway', async () => {
  await openPlayer();
  expect(shown.log).toEqual(['start']);
  await tap(await find('‹ Leave'));
  await wait(300);
  expect(shown.log).toEqual(['start']);
});

it.each([
  ['Pro', { running: true, units: null }],
  ['switched off', { running: false, units: null }],
])('%s: no ad after a workout, none on the screens, nothing in Settings', async (_, answer) => {
  api.getAds.mockResolvedValue(answer);
  api.getHistory.mockResolvedValue({ pro: false, exercises: [LIFT] });
  await renderRouter('./src/app');
  await doWorkout();
  await tap(await findLabel('Settings'));
  await find('Your data');
  expect(screen.queryByText('Personalized ads')).toBeNull();
  await tap(await find('Your progress'));
  await find('Push-up');
  await wait(200);
  expect(shown.log).toEqual([]);
});

it('an app that can’t show ads never asks for them', async () => {
  shown.here = false;
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  expect(api.getAds).not.toHaveBeenCalled();
});

// --- the card ----------------------------------------------------------------------------------

const LIFT: ExerciseProgress = {
  exercise: { id: 'x-a', slug: 'push-up', name: 'Push-up', difficulty: 1 }, measure: 'reps',
  first: 8, best: 14,
  workouts: 3, last_trained_at: '2026-11-25T10:00:00Z',
};

it('a card marked “Ad” on Your progress, gone with the screen', async () => {
  api.getHistory.mockResolvedValue({ pro: false, exercises: [LIFT] });
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Your progress'));
  expect(await find('Shoes for running')).toBeOnTheScreen();
  for (const said of ['Ad', 'A shop', 'Light and quick.', 'Open']) expect(screen.getByText(said)).toBeOnTheScreen();
  expect(screen.getByTestId('ad-media')).toBeOnTheScreen();
  await tap(await findLabel('Back'));
  await wait(300);
  expect(shown.log).toEqual(['start', 'card card personal', 'card gone']);
});

it('and on Your workouts, below the workouts', async () => {
  const past: PastWorkouts = {
    workouts: [{ id: 'p1', title: 'Full body A', finished_at: '2026-11-25T10:00:00Z', minutes: 30, sets: 12, volume_kg: 0, new_bests: 0 } as unknown as PastWorkouts['workouts'][number]],
    next: null,
  };
  api.getPastWorkouts.mockResolvedValue(past);
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Your progress'));
  await tap(await find('All your workouts ›'));
  expect(await find('Shoes for running')).toBeOnTheScreen();
});

it('no card on an empty screen, and no gap when Google has none', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Your progress'));
  await find(/Finish a workout and your lifts/);
  await wait(200);
  expect(shown.log).toEqual(['start']);
  await tap(await findLabel('Back'));

  shown.hasCard = false;
  api.getHistory.mockResolvedValue({ pro: false, exercises: [LIFT] });
  await tap(await find('Your progress'));
  await wait(400);
  expect(screen.queryByTestId('ad-card')).toBeNull();
});

// --- the video ---------------------------------------------------------------------------------

const WATCH = 'Watch an ad: change this one too';

it('a video opens this workout too, and does what they wanted', async () => {
  api.openByVideo.mockResolvedValue({ ...USED_UP, workout_ids: ['w0', 'w1'], videos_left: 1 });
  await openPlayer();
  await tap(await find('+ Add a set'));
  expect(await find('One short video opens this workout for changes. 2 left this month.')).toBeOnTheScreen();
  await tap(WATCH);
  expect(await find('Extra set')).toBeOnTheScreen();
  expect(shown.log).toEqual(['start', 'video video personal']);
  expect(api.openByVideo).toHaveBeenCalledTimes(1);
  expect(api.openByVideo).toHaveBeenCalledWith('w1');
  // From now on it just does it.
  await tap('+ Add a set');
  expect(await find('Extra set 2')).toBeOnTheScreen();
});

it.each([
  ['closed' as const, 'The video has to play to the end. You can try again.'],
  ['none' as const, 'There’s no video to show right now. Try again later.'],
])('%s: nothing opens, and it says why', async (how, words) => {
  shown.video = how;
  await openPlayer();
  await tap(await find('+ Add a set'));
  await tap(await find(WATCH));
  expect(await find(words)).toBeOnTheScreen();
  expect(screen.getByText('Try again')).toBeOnTheScreen();
  expect(api.openByVideo).not.toHaveBeenCalled();
  expect(screen.queryByText('Extra set')).toBeNull();
  // Asked again later: a clean start.
  await tap('Not now');
  await wait(200);
  await tap('+ Add a set');
  expect(await find(WATCH)).toBeOnTheScreen();
});

it('watched, but our server didn’t hear it: trying again doesn’t mean another video', async () => {
  api.openByVideo.mockRejectedValueOnce(new ApiError(503, 'unavailable', 'Try again in a moment'));
  api.openByVideo.mockResolvedValue({ ...USED_UP, workout_ids: ['w0', 'w1'], videos_left: 1 });
  await openPlayer();
  await tap(await find('+ Add a set'));
  await tap(await find(WATCH));
  await tap(await find('Try again'));
  expect(await find('Extra set')).toBeOnTheScreen();
  expect(shown.log.filter((line) => line.startsWith('video'))).toHaveLength(1);
});

it('closing the question while the video loads: it never starts', async () => {
  let arrive = () => {};
  shown.hold = new Promise((done) => { arrive = done; });
  await openPlayer();
  await tap(await find('+ Add a set'));
  await tap(await find(WATCH));
  expect(await find('Getting the video…')).toBeOnTheScreen();
  await tap('Not now');
  await act(async () => arrive());
  await wait(200);
  expect(api.openByVideo).not.toHaveBeenCalled();
  expect(screen.queryByText('Extra set')).toBeNull();
});

it.each([
  ['none left this month', () => api.getCustomizing.mockResolvedValue({ ...USED_UP, videos_left: 0 })],
  ['no signal', () => {}],
  ['no video unit', () => api.getAds.mockResolvedValue({ running: true, units: { full_screen: 'full', card: null, video: null } })],
])('%s: the question stays as it was', async (why, set) => {
  set();
  await openPlayer();
  if (why === 'no signal') await act(async () => setConnected(false));
  await tap(await find('+ Add a set'));
  expect(await find('You changed a workout this month')).toBeOnTheScreen();
  expect(screen.queryByText(WATCH)).toBeNull();
});

// --- choices, and Pro ----------------------------------------------------------------------------

it('Settings: plain ads instead of personalized ones, kept on the phone', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  const toggle = await findLabel('Personalized ads');
  expect(toggle.props.value).toBe(true);
  expect(screen.queryByText('Ad privacy choices')).toBeNull();
  await fireEvent(toggle, 'valueChange', false);
  expect((await findLabel('Personalized ads')).props.value).toBe(false);
  forgetAds(); // the app opens again
  await tap(await findLabel('Back'));
  await doWorkout();
  expect(shown.log).toContain('prepare full plain');
});

it('where the law wants a form, Settings opens it again', async () => {
  shown.form = true;
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Ad privacy choices'));
  expect(shown.log).toEqual(['start', 'form']);
});

it('“No ads” is on the Pro screen only while free accounts get them', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Lock In Pro'));
  expect(await find('No ads')).toBeOnTheScreen();
});

it('and isn’t promised while there are none', async () => {
  api.getAds.mockResolvedValue({ running: false, units: null });
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Lock In Pro'));
  await find('Buddy wardrobe');
  expect(screen.queryByText('No ads')).toBeNull();
});
