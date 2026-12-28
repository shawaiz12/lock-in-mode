/**
 * Moving to another phone (ADR 0042) through the REAL screens, with the API faked:
 *
 *   Settings → Move to another phone → "Show my code" → the code, how long it works.
 *   Settings (or onboarding's first screen) → I have a code → typed loosely, tidied,
 *   "Move here" → this phone becomes that account: everything saved for the old one is
 *   dropped and the startup runs again. A workout still waiting to send blocks it.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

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
import { resetNotifications } from '@/test/notifications';

jest.mock('@/api/client', () => ({
  auth: {
    ensureSignedIn: jest.fn(async () => false),
    moveIn: jest.fn(async () => {}),
    forget: jest.fn(async () => {}),
    onSignedOut: jest.fn(() => () => {}),
  },
  api: {},
}));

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
  makeMoveCode: jest.fn(),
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
  api.makeMoveCode.mockResolvedValue({ code: 'K7QF-3MXA', expires_at: new Date(Date.now() + 600_000).toISOString() });
  jest.mocked(auth.moveIn).mockReset().mockResolvedValue(undefined);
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


async function openSettings() {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find('Move to another phone')).toBeOnTheScreen();
}

async function typeCode(typed: string) {
  await tap(await find('I have a code'));
  expect(await find('Move your account here')).toBeOnTheScreen();
  await fireEvent.changeText(screen.getByLabelText('Move code'), typed);
}

it('Settings → Move to another phone: a code only when asked, and how long it works', async () => {
  await openSettings();
  await tap('Move to another phone');
  expect(await find('Show my code')).toBeOnTheScreen();
  expect(api.makeMoveCode).not.toHaveBeenCalled(); // a code is a key: none until asked

  await tap('Show my code');

  expect(await find('K7QF-3MXA')).toBeOnTheScreen();
  expect(screen.getByText(/^Works once, for (9|10) more minutes\.$/)).toBeOnTheScreen();
  await tap('Make a new code');
  await wait(100);
  expect(api.makeMoveCode).toHaveBeenCalledTimes(2);
});

it('I have a code: typed loosely, tidied, and this phone becomes that account', async () => {
  storage.setItemSync(JOURNAL_KEY, JSON.stringify({ ...begin('w1', 1, '2026-11-25T10:00:00Z'), done: true }));
  await openSettings();
  await typeCode('k7qf 3mxa');
  expect(screen.getByLabelText('Move code').props.value).toBe('K7QF-3MXA');
  const profileCalls = api.getProfileOrNull.mock.calls.length;

  await tap(screen.getByRole('button', { name: 'Move here' }));
  await wait(500);

  expect(auth.moveIn).toHaveBeenCalledWith('K7QF-3MXA');
  expect(storedItem(JOURNAL_KEY)).toBeNull(); // the old account's things are gone
  expect(api.getProfileOrNull.mock.calls.length).toBeGreaterThan(profileCalls); // started again
  expect(await find('Lock In: workout 1')).toBeOnTheScreen(); // that account's Home
});

it('a code that doesn’t work says so, and nothing changes', async () => {
  jest
    .mocked(auth.moveIn)
    .mockRejectedValue(new ApiError(400, 'invalid_move_code', 'That code didn’t work'));
  await openSettings();
  await typeCode('K7QF3MXA');

  await tap(screen.getByRole('button', { name: 'Move here' }));

  expect(await find(/^That code didn’t work\. Codes work once, for 10 minutes/)).toBeOnTheScreen();
  expect(screen.getByText('Move your account here')).toBeOnTheScreen();
});

it('a workout waiting to be sent blocks the move, so no training is lost', async () => {
  storage.setItemSync(JOURNAL_KEY, JSON.stringify(begin('w1', 1, '2026-11-25T10:00:00Z')));
  await openSettings();
  await typeCode('K7QF3MXA');

  await tap(screen.getByRole('button', { name: 'Move here' }));

  expect(await find(/hasn’t been sent yet/)).toBeOnTheScreen();
  expect(auth.moveIn).not.toHaveBeenCalled();
  expect(storedItem(JOURNAL_KEY)).not.toBeNull();
});

it('half a code can’t be sent', async () => {
  await openSettings();
  await typeCode('K7QF3');
  expect(screen.getByRole('button', { name: 'Move here' })).toBeDisabled();
});

it('a new phone can move in from the very first screen', async () => {
  api.getProfileOrNull.mockResolvedValue(null);
  await renderRouter('./src/app');
  expect(await find('What’s your goal?')).toBeOnTheScreen();

  await tap('Already training with us? I have a code');

  expect(await find('Move your account here')).toBeOnTheScreen();
});
