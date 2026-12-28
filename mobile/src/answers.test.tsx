/**
 * "Change my answers" (ADR 0043) through the REAL screens, with the API faked:
 *
 *   Settings → Your plan → Change my answers → the answers as rows → tap one → the
 *   onboarding's own question in a sheet → "Save changes" → "Rebuild your plan?" →
 *   saved (read fresh first, the level as the server has it) → back on Home.
 *   Not while a workout on this phone is waiting to send, nor offline.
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
import { default as storage, resetStorage } from '@/test/kv-store';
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
  saveProfile: jest.fn(),
  getFocus: jest.fn(),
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
  api.getFocus.mockResolvedValue({ focus: null, current: null, pro: false, choices: [] });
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
  api.saveProfile.mockImplementation(async (body) => ({ ...PROFILE, ...body }) as Profile);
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


async function openAnswers() {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find('Build muscle · 3 days')).toBeOnTheScreen(); // the Settings row
  await tap('Change my answers');
  expect(await find('Your answers')).toBeOnTheScreen();
}

const saveButton = () => screen.getByRole('button', { name: 'Save changes' });

it('change the days: one tap in the sheet, then save, rebuild, and Home', async () => {
  await openAnswers();
  expect(screen.getByText('Gym')).toBeOnTheScreen();
  expect(screen.getByText('45 min')).toBeOnTheScreen();
  expect(saveButton()).toBeDisabled(); // nothing changed yet

  await tap('Days a week');
  expect(await find('How many days a week can you train?')).toBeOnTheScreen();
  await tap('4 days');

  expect(await find('Days a week · changed')).toBeOnTheScreen();
  expect(screen.getByText('4 days')).toBeOnTheScreen();
  // Moving up happened on another phone meanwhile: the save reads the answers fresh.
  api.getProfileOrNull.mockResolvedValue({ ...PROFILE, level: 'some_experience' });
  const planCalls = api.getOrCreatePlan.mock.calls.length;
  await tap(saveButton());
  expect(await find('Rebuild your plan?')).toBeOnTheScreen();
  expect(screen.getByText(/Your streak, XP, bests and buddy stay/)).toBeOnTheScreen();
  expect(api.saveProfile).not.toHaveBeenCalled(); // asks first

  await tap('Rebuild my plan');
  await wait(300);

  expect(api.saveProfile).toHaveBeenCalledTimes(1);
  expect(api.saveProfile.mock.calls[0]?.[0]).toEqual({
    goal: 'build_muscle',
    level: 'some_experience', // never from this phone's old copy
    location: 'gym',
    equipment: [],
    limits: [],
    days_per_week: 4,
    minutes_per_session: 45,
    women_home_track: false,
    prefers_bro_split: false,
    shoulder_day: 'push',
    obstacles: [],
  });
  expect(await find('Lock In: workout 1')).toBeOnTheScreen(); // Home
  expect(api.getOrCreatePlan.mock.calls.length).toBeGreaterThan(planCalls); // the new plan
});

it('home kit and sore areas need Done; Cancel and Undo change nothing', async () => {
  await openAnswers();
  await tap('Where you train');
  await tap(await find('Home'));
  await tap(await find('Dumbbells'));
  await tap(screen.getByRole('button', { name: 'Done' }));
  expect(await find('Home · Dumbbells')).toBeOnTheScreen();

  await tap('Train around');
  await tap(await find('Knees'));
  await tap('Cancel'); // the sheet's draft is dropped
  await wait(100);
  expect(screen.getByText('Nothing')).toBeOnTheScreen();
  await tap('Train around');
  await tap(await find('Back'));
  await tap(screen.getByLabelText('Close')); // tapping outside the sheet drops it too
  await wait(100);
  expect(screen.getByText('Nothing')).toBeOnTheScreen();

  await tap('Goal');
  await tap(await find('Improve stamina'));
  expect(await find(/about half your days are cardio/)).toBeOnTheScreen(); // the goal's echo
  await tap('Undo my changes');
  await wait(100);
  expect(screen.getByText('Build muscle')).toBeOnTheScreen();
  expect(screen.getByText('Gym')).toBeOnTheScreen();
  expect(saveButton()).toBeDisabled();
});

it('a workout waiting to send on this phone blocks it', async () => {
  storage.setItemSync(JOURNAL_KEY, JSON.stringify(begin('w1', 1, '2026-11-25T10:00:00Z')));
  await openAnswers();
  await tap('Days a week');
  await tap(await find('5 days'));
  expect(await find('Finish today’s workout first, and let it send. Then change your answers.')).toBeOnTheScreen();
  expect(saveButton()).toBeDisabled();
});

it('offline: it says so and saves nothing', async () => {
  await openAnswers();
  await act(async () => {
    setConnected(false);
    onlineManager.setOnline(false);
  });
  await tap('Days a week');
  await tap(await find('2 days'));
  expect(await find('Connect to change your answers.')).toBeOnTheScreen();
  expect(saveButton()).toBeDisabled();
});

it('the level moved up elsewhere after loading: it says so and loads the answers again', async () => {
  api.saveProfile.mockRejectedValue(new ApiError(409, 'level_is_automatic', 'Only moving up changes the level'));
  await openAnswers();
  await tap('Time per workout');
  await tap(await find('30 min'));
  const loads = api.getProfileOrNull.mock.calls.length;
  await tap(saveButton());
  await tap(await find('Rebuild my plan'));

  expect(await find(/Your level moved up on another phone/)).toBeOnTheScreen();
  await wait(200);
  expect(api.getProfileOrNull.mock.calls.length).toBeGreaterThan(loads);
});
