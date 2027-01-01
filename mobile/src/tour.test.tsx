/**
 * The tour and the guide (ADR 0061) through the REAL screens: shown to someone new, once;
 * skipped for good with one tap; not in the way of someone who trains already; and asked for
 * again from Settings → "How the app works".
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { StyleSheet } from 'react-native';

import type { Buddy, Plan, Profile, Week, WorkoutDetail } from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { forgetTours, TOURS_KEY } from '@/state/tours';
import { detail, NO_STORE, row, timed, wardrobe, workout } from '@/test/fixtures';
import Storage, { resetStorage, storedItem } from '@/test/kv-store';
import { setConnected } from '@/test/network';

jest.mock('@/api/client', () => ({
  auth: { ensureSignedIn: jest.fn(async () => false), forget: jest.fn(async () => {}), onSignedOut: jest.fn(() => () => {}) },
  api: {},
}));
jest.mock('@/api/endpoints', () => ({
  ...jest.requireActual('@/api/endpoints'),
  getProfileOrNull: jest.fn(),
  getOrCreatePlan: jest.fn(),
  getOpenSessionOrNull: jest.fn(async () => null),
  getWorkout: jest.fn(),
  getExercise: jest.fn(),
  startSession: jest.fn(),
  logSet: jest.fn(),
  getWeek: jest.fn(),
  getBuddy: jest.fn(),
  getXp: jest.fn(async () => ({ total: 0, level: 1, xp_into: 0, xp_needed: 100 })),
  getMuscles: jest.fn(async () => ({ week_start: '2026-11-23', next_workout: null, groups: [] })),
  getBestsTotal: jest.fn(async () => 0),
  getTotals: jest.fn(async () => ({ workouts: 0, sets: 0, weeks_kept: 0 })),
  getTracks: jest.fn(async () => ({ tracks: [], pro: false, max_active: 2 })),
  getFocus: jest.fn(async () => ({ focus: null, current: null, pro: false, choices: [] })),
  getPro: jest.fn(),
  getCustomizing: jest.fn(async () => ({ pro: false, workout_ids: [], next_on: '2100-01-01' })),
}));
jest.mock('@/ui/alerts', () => ({
  useAlerts: () => ({ countIn: jest.fn(), done: jest.fn(), ticked: jest.fn() }),
  useSoundCheck: () => ({ loaded: true, playing: false, play: jest.fn() }),
}));
jest.mock('expo-keep-awake', () => ({ useKeepAwake: jest.fn() }));
jest.mock('@/ui/measure', () => ({ measure: jest.fn(async () => ({ x: 20, y: 300, width: 200, height: 80 })) }));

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
    { id: 'w1', position: 1, week: 1, kind: 'full_body', title: 'Pull', format: 'straight_sets', recovery: false, total_minutes: 45, status: 'pending', comeback_week: null },
  ],
};

const WEEK: Week = {
  week_start: '2026-11-23',
  done: 1,
  planned: 3,
  keep_at: 2,
  kept: false,
  streak: 4,
  best_streak: 4,
  freezes: 0,
  freeze_cap: 2,
  last_week: 'kept',
};


const BUDDY: Buddy = { enabled: true, buddy: 'him', stage: 1, path: 'lean', kept_weeks: 1, next_stage_at: 4, win_back_left: 0, look: { band: 'gold', tee: 'orange' }, wardrobe: wardrobe(1) };
const W1: WorkoutDetail = workout({ warm_up: [timed('wu', 'March', { seconds: 60 })], main: [row('a', 'Push-up', { sets: 2 })] });

beforeEach(() => {
  resetStorage();
  forgetTours();
  setConnected(true);
  onlineManager.setOnline(true);
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: PLAN, justCreated: false });
  api.getWorkout.mockResolvedValue(W1);
  api.getExercise.mockImplementation(async (id: string) => detail(id));
  api.startSession.mockResolvedValue({ id: 's1', workout_id: 'w1', started_at: '2026-11-25T10:00:00Z', finished_at: null, feedback: null, sets: [] });
  api.logSet.mockImplementation(async (where) => ({ planned_exercise_id: where.plannedExerciseId, set_number: where.setNumber, reps: null, weight_kg: null, seconds: 5 }));
  api.getWeek.mockResolvedValue(WEEK);
  api.getBuddy.mockResolvedValue(BUDDY);
  api.getPro.mockResolvedValue({ pro: false, source: null, ends_at: null, plans: [], founding_discount_percent: 50, ...NO_STORE });
});

const tap = (text: string | RegExp) => fireEvent.press(screen.getByText(text));

async function wait(ms: number) {
  for (let waited = 0; waited < ms; waited += 50) {
    await act(async () => {
      await jest.advanceTimersByTimeAsync(50);
    });
  }
}

async function find(text: string | RegExp, withinMs = 2500) {
  for (let waited = 0; waited < withinMs; waited += 50) {
    const [element] = screen.queryAllByText(text);
    if (element) return element;
    await wait(50);
  }
  return screen.getByText(text);
}

/** The ring is for the eyes only: screen readers are kept inside the bubble. */
const ring = () => screen.queryByTestId('tour-ring', { includeHiddenElements: true });
const seen = () => JSON.parse(storedItem(TOURS_KEY) ?? '[]') as string[];

it('someone new sees four things on Home, once', async () => {
  await renderRouter('./src/app');
  for (const [n, title] of ['Your week', 'Your buddy', 'Everything else'].entries()) {
    expect(await find(title)).toBeOnTheScreen();
    expect(screen.getByText(`${n + 1} of 4`)).toBeOnTheScreen();
    expect(ring()).toBeOnTheScreen();
    await tap('Next');
  }
  expect(await find('Start here')).toBeOnTheScreen();
  expect(screen.queryByText('Skip the tour')).toBeNull();
  expect(seen()).toEqual([]); // closed halfway: it starts again next time
  await tap('Got it');
  await wait(600);
  expect(ring()).toBeNull();
  expect(seen()).toEqual(['home']);
});

it('the bubble is whole on the screen, whatever its height: its buttons are the way on', async () => {
  await renderRouter('./src/app');
  await find('Your week');
  const layout = (height: number) => ({ nativeEvent: { layout: { x: 0, y: 0, width: 360, height } } });
  const bubble = () => screen.getByTestId('tour-bubble', { includeHiddenElements: true });
  const style = () => StyleSheet.flatten(bubble().props.style) as { top: number; opacity?: number; maxHeight?: number };
  await fireEvent(bubble().parent!, 'layout', layout(740));
  expect(style().opacity).toBe(0); // measured first, unseen
  // The week is at 300 to 380 here (the fake measure above).
  for (const height of [200, 314, 520, 690]) {
    await fireEvent(bubble(), 'layout', layout(height));
    expect(style().opacity).toBeUndefined();
    expect(style().top).toBeGreaterThanOrEqual(12);
    expect(style().top + height).toBeLessThanOrEqual(740 - 12);
  }
  expect(style().maxHeight).toBeLessThanOrEqual(740 - 24); // huge letters: the words scroll
});

it('one tap skips it for good', async () => {
  await renderRouter('./src/app');
  await find('Your week');
  await tap('Skip the tour');
  await wait(1000);
  expect(ring()).toBeNull();
  expect(seen()).toEqual(['home']);
});

it('someone who trains already isn’t stopped on Home', async () => {
  const [first] = PLAN.workouts;
  const plan = { ...PLAN, workouts: [{ ...first!, id: 'w0', status: 'done' as const }, { ...first!, position: 2 }] };
  api.getOrCreatePlan.mockResolvedValue({ plan, justCreated: false });
  await renderRouter('./src/app');
  await find('Lock In: workout 2');
  await wait(1000);
  expect(ring()).toBeNull();
});

it('the rest is said where it is used: before the workout, then at the first exercise', async () => {
  await renderRouter('./src/app');
  await find('Your week');
  await tap('Skip the tour');
  await tap('Lock In: workout 1');
  expect(await find('Make it yours')).toBeOnTheScreen();
  await tap('Got it');
  await tap('Lock In: start');
  await tap((await find('Lock In: start warm-up')) && 'Lock In: start warm-up');
  await wait(3000);
  expect(ring()).toBeNull(); // never while a timer runs
  await tap('End warm-up');
  await wait(1000);
  expect(ring()).toBeNull(); // "Warm-up ended" first
  await tap('OK');
  expect(await find('One tap per set')).toBeOnTheScreen();
  await tap('Next');
  expect(await find(/^Machine taken/)).toBeOnTheScreen();
  await tap('Next');
  await tap((await find('Got it')) && 'Got it');
  await wait(600);
  expect(seen().sort()).toEqual(['home', 'player', 'workout']);
});

it('someone faster than the tour is never stopped in a rest', async () => {
  api.getWorkout.mockResolvedValue(workout({ main: [row('a', 'Push-up', { sets: 2, rest_seconds: 60 })] }));
  Storage.setItemSync(TOURS_KEY, '["home","workout"]');
  await renderRouter('./src/app');
  await tap((await find('Lock In: workout 1')) && 'Lock In: workout 1');
  await tap((await find('Lock In: start')) && 'Lock In: start');
  await tap((await find('✓ 8 reps')) && '✓ 8 reps');
  await wait(5_000);
  expect(screen.getByText('Skip rest')).toBeOnTheScreen();
  expect(ring()).toBeNull();
  await tap('Skip rest');
  expect(await find('One tap per set')).toBeOnTheScreen();
});

it('Settings has the guide, and the tour again, also for someone who trains already', async () => {
  const [first] = PLAN.workouts;
  const plan = { ...PLAN, workouts: [{ ...first!, id: 'w0', status: 'done' as const }, { ...first!, position: 2 }] };
  api.getOrCreatePlan.mockResolvedValue({ plan, justCreated: false });
  Storage.setItemSync(TOURS_KEY, '["home","player"]'); // seen long ago
  await renderRouter('./src/app');
  await find('Lock In: workout 2');
  await fireEvent.press(screen.getByLabelText('Settings'));
  await tap((await find('How the app works')) && 'How the app works');
  expect(await find('Swap exercise')).toBeOnTheScreen();
  expect(screen).toHavePathname('/how-it-works');
  await tap('Show the tour again');
  await wait(300);
  expect(screen).toHavePathname('/plan');
  expect(await find('Your week')).toBeOnTheScreen();
  await tap('Skip the tour');
  await wait(800);
  expect(ring()).toBeNull();
});
