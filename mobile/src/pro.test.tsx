/**
 * Lock In Pro and deeper progress (ADR 0041) through the REAL screens, with the API faked:
 *
 *   workout 1's finish screen -> the Pro card (skippable) -> the Pro screen: yearly picked,
 *   the trial step by step, "Coming at launch" counts the tap, "Not now" goes back.
 *   Home's bests tile -> "Your progress": each lift first → best (free). A free tap opens
 *   Pro with their own numbers; a Pro tap opens the lift's graph and every best.
 *   Settings -> "Lock In Pro" (Free / Pro until a day). A finished block -> its trends.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Linking } from 'react-native';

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
import { deviceTimeZone } from '@/state/reminders';
import { detail, row, workout, wardrobe, NO_STORE } from '@/test/fixtures';
import { resetStorage } from '@/test/kv-store';
import { setConnected } from '@/test/network';
import { resetNotifications } from '@/test/notifications';

jest.mock('@/api/client', () => ({
  auth: {
    ensureSignedIn: jest.fn(async () => false),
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
const PRO: Pro = { ...FREE, pro: true, source: 'promo', ends_at: '2027-01-03T12:00:00Z' };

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

async function finishWorkoutOne() {
  await renderRouter('./src/app');
  await tap(await find('Lock In: workout 1'));
  await tap(await find('Lock In: start'));
  await tap(await find('✓ 8 reps'));
  await tap(await find('Just right'));
  expect(await find('Locked in.')).toBeOnTheScreen();
}

async function openProgress() {
  await renderRouter('./src/app');
  await tap(await findLabel('9 new bests'));
  expect(await find('Your progress')).toBeOnTheScreen();
}

// --- the first offer: workout 1's finish screen ----------------------------------------------

it('workout 1’s finish screen offers Pro last; the Pro screen counts the tap; Not now goes back', async () => {
  api.finishSession.mockResolvedValue(result({ offer_pro: true }));
  await finishWorkoutOne();

  expect(await find('See every lift grow: a graph per exercise and every new best as it happened.')).toBeOnTheScreen();
  await tap('See Pro ›');

  expect(await find('See how far you’ve come.')).toBeOnTheScreen();
  expect(screen.getByLabelText('Yearly, $29.99 a year, 14 days free')).toBeChecked();
  expect(screen.getByText('Save 49%')).toBeOnTheScreen();
  expect(screen.getByText('Cancel any time before day 14 and pay nothing.')).toBeOnTheScreen();
  expect(screen.getByText('Founding members get 50% off')).toBeOnTheScreen();
  expect(screen.queryByText('Coming soon')).toBeNull(); // everything listed is built (ADR 0045 to 0048)
  expect(screen.getByText(/^Free stays free/)).toBeOnTheScreen();

  await tap('Coming at launch ›');
  expect(await find('Got it. Buying opens when the app launches, right here.')).toBeOnTheScreen();
  expect(api.sayProInterest).toHaveBeenCalledWith('yearly', 'first_workout');

  await tap('Not now');
  expect(await find('Locked in.')).toBeOnTheScreen();
});

it('no Pro card when the server doesn’t offer it (workout 2 on, or already Pro)', async () => {
  await finishWorkoutOne();
  expect(screen.queryByText('See Pro ›')).toBeNull();
});

// --- your progress ---------------------------------------------------------------------------

it('free: each lift first → best; tapping one opens Pro with their own numbers', async () => {
  await openProgress();

  expect(screen.getByText('8 → 14 reps')).toBeOnTheScreen();
  expect(screen.getByText('Best 20 kg')).toBeOnTheScreen();
  expect(screen.getByLabelText('Example graph, not your data')).toBeOnTheScreen();
  expect(api.getBlockTrends).not.toHaveBeenCalled();

  await tap(screen.getByLabelText('Push-up, 8 → 14 reps, 4 workouts'));
  expect(await find('Push-up: 8 → 14 reps')).toBeOnTheScreen();
  expect(api.getExerciseHistory).not.toHaveBeenCalled();

  await tap(screen.getByLabelText('Monthly, $4.99 a month'));
  expect(screen.getByLabelText('Monthly, $4.99 a month')).toBeChecked();
  expect(screen.getByText('Pro unlocks. $4.99 a month.')).toBeOnTheScreen();
  await tap('Coming at launch ›');
  await find(/^Got it\./);
  expect(api.sayProInterest).toHaveBeenCalledWith('monthly', 'pro_feature');
});

it('free and offline: choosing a plan waits for a connection', async () => {
  await openProgress();
  await tap(screen.getByLabelText('Push-up, 8 → 14 reps, 4 workouts'));
  await find('See how far you’ve come.');
  await act(async () => {
    setConnected(false);
    onlineManager.setOnline(false);
  });
  expect(screen.getByRole('button', { name: /Coming at launch/ })).toBeDisabled();
  expect(screen.getByText('Connect to the internet to choose a plan.')).toBeOnTheScreen();
});

it('Pro: a lift’s graph with every best, and how each block compares', async () => {
  api.getHistory.mockResolvedValue({ ...HISTORY, pro: true });
  await openProgress();

  expect(await findLabel('Sets per block. Block 1: 160 sets, Block 2: 52 sets')).toBeOnTheScreen();
  expect(screen.getByText('Block 2 · now')).toBeOnTheScreen();
  expect(screen.getByText('4 of 15 workouts · 52 sets · 3,100 kg moved · 2 new bests')).toBeOnTheScreen();

  await tap(screen.getByLabelText('Push-up, 8 → 14 reps, 4 workouts'));
  expect(await findLabel(/^Graph of Push-up: from 8 reps to 14 reps over 4 workouts/)).toBeOnTheScreen();
  expect(api.getExerciseHistory).toHaveBeenCalledWith('x-push');
  expect(screen.getByText('Most reps in a set each workout')).toBeOnTheScreen();
  expect(screen.getByText('Since your first workout: +6 reps')).toBeOnTheScreen();
  expect(screen.getByText('14 reps (was 12 reps)')).toBeOnTheScreen();
  expect(screen.getByText('12 reps (was 8 reps)')).toBeOnTheScreen();
  expect(screen.getByText('Every workout · 4 workouts')).toBeOnTheScreen();
});

it('an assisted machine: the graph climbs as the help goes down (ADR 0058)', async () => {
  const at = (day: number) => new Date(2026, 11, day, 18).toISOString();
  const machine = { ...LIFT.exercise, id: 'x-m', name: 'Assisted pull-up machine', assisted: true };
  const point = (day: number, value: number) => ({ finished_at: at(day), value, sets: 3, volume: 30 });
  api.getHistory.mockResolvedValue({
    pro: true,
    exercises: [{ exercise: machine, measure: 'help', first: 40, best: 25, workouts: 3, last_trained_at: at(9) }],
  });
  api.getExerciseHistory.mockResolvedValue({
    exercise: machine,
    measure: 'help',
    points: [point(1, 40), point(5, 30), point(9, 25)],
    bests: [{ at: at(9), kind: 'help', value: 25, previous: 30 }],
  });
  await openProgress();
  await tap(screen.getByLabelText('Assisted pull-up machine, 40 → 25 kg help, 3 workouts'));

  const graph = await findLabel(/^Graph of Assisted pull-up machine: from 40 kg help to 25 kg help .* best 25 kg help$/);
  expect(screen.getByText('Least help each workout (less is better)')).toBeOnTheScreen();
  expect(screen.getByText('Since your first workout: 15 kg less help')).toBeOnTheScreen();
  expect(screen.getByText('25 kg help (was 30 kg help)')).toBeOnTheScreen();
  const heights = [...JSON.stringify(graph).matchAll(/"cy":"?([\d.]+)/g)].map((m) => Number(m[1]));
  expect(heights).toHaveLength(3);
  expect(heights[2]).toBeLessThan(heights[0]!); // a smaller y is higher up
});

it('the Pro screen links the terms and the privacy policy', async () => {
  const open = jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Lock In Pro'));
  await tap(await find('Terms of service'));
  expect(open).toHaveBeenLastCalledWith('https://lockinmode.org/terms');
  await tap('Privacy policy');
  expect(open).toHaveBeenLastCalledWith('https://lockinmode.org/privacy');
});

it('a lift opened after Pro ended: a way to Pro, never a blank screen', async () => {
  api.getHistory.mockResolvedValue({ ...HISTORY, pro: true });
  api.getExerciseHistory.mockRejectedValue(new ApiError(403, 'pro_required', 'Lock In Pro needed'));
  await openProgress();
  await tap(screen.getByLabelText('Push-up, 8 → 14 reps, 4 workouts'));

  expect(await find('This graph and every best are part of Lock In Pro.')).toBeOnTheScreen();
  await tap('See Pro ›');
  expect(await find('See how far you’ve come.')).toBeOnTheScreen();
});

it('nothing trained yet: the list says what will show up', async () => {
  api.getHistory.mockResolvedValue({ pro: false, exercises: [] });
  await openProgress();
  expect(screen.getByText('Finish a workout and your lifts show up here, each with its best.')).toBeOnTheScreen();
});

// --- the other placements -------------------------------------------------------------------

it('Settings: Free, and Lock In Pro opens from there', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find('Free')).toBeOnTheScreen();

  await tap('Lock In Pro');
  await tap(await find('Coming at launch ›'));
  await find(/^Got it\./);
  expect(api.sayProInterest).toHaveBeenCalledWith('yearly', 'settings');
});

it('Settings with a Pro pass: until when, and the Pro screen says you’re Pro', async () => {
  api.getPro.mockResolvedValue(PRO);
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find('Pro · until 3 Jan')).toBeOnTheScreen();

  await tap('Lock In Pro');
  expect(await find('You’re Pro.')).toBeOnTheScreen();
  expect(screen.queryByText('Coming at launch ›')).toBeNull();
  expect(screen.getByText('Lock In: back to training')).toBeOnTheScreen();
});

it('a finished block links to how it compares; Pro from there counts as block complete', async () => {
  api.getOrCreatePlan.mockResolvedValue({ plan: { ...PLAN, next_workout_id: null, block_complete: true }, justCreated: false });
  await renderRouter('./src/app');
  await tap(await find('See how this block compares ›'));
  expect(await find('Your progress')).toBeOnTheScreen();

  await tap('See Pro ›');
  await tap(await find('Coming at launch ›'));
  await find(/^Got it\./);
  expect(api.sayProInterest).toHaveBeenCalledWith('yearly', 'block_complete');
});
