/**
 * Picking a split (ADR 0047) through the REAL screens, the API faked. (Scaffolding as in
 * focus.test.tsx.)
 *
 *   Home "Change my split ›" / Settings "Your split" -> the ready-made options (free) ->
 *   one sheet -> a new block. "Build your own": tap areas per day, the server's check says
 *   what blocks and what's a tip; free opens Pro, Pro saves after one sheet.
 *
 * Was: Focus blocks and the bigger freeze bank (ADR 0046) through the REAL screens:
 *
 *   Block complete on Home -> "Pick a focus for block 2" -> every choice with what it adds to
 *   their plan; no-room ones listed apart. Free: try any, it says Pro, and the button opens
 *   the Pro screen (counted as block complete). Pro: save it for the next block, from Home
 *   or Settings -> Your plan -> Focus block. Home's label names this block's focus. A freeze
 *   bank of 4 reads right.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

import type {
  BlockTrend,
  FocusPicker,
  SplitCheck,
  SplitRead,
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
  getFocus: jest.fn(),
  pickFocus: jest.fn(),
  getSplit: jest.fn(),
  pickSplit: jest.fn(),
  checkOwnSplit: jest.fn(),
  saveOwnSplit: jest.fn(),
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
const PICKER: FocusPicker = {
  focus: null,
  current: null,
  pro: false,
  choices: [
    { focus: 'arms', muscles: ['biceps', 'triceps'], extra_sets: 6, fits: true },
    { focus: 'shoulders', muscles: ['shoulders'], extra_sets: 0, fits: false },
    { focus: 'chest', muscles: ['chest'], extra_sets: 2, fits: true },
    { focus: 'back', muscles: ['back'], extra_sets: 1, fits: false },
    { focus: 'glutes', muscles: ['glutes'], extra_sets: 2, fits: true },
    { focus: 'legs', muscles: ['quads', 'hamstrings'], extra_sets: 5, fits: true },
  ],
};
const PICKER_PRO: FocusPicker = { ...PICKER, pro: true };

const SPLIT: SplitRead = {
  current: 'upper_lower_ppl',
  split: null,
  options: [
    { split: 'full_body', sessions: ['full_body', 'full_body', 'easy_cardio', 'full_body', 'easy_cardio'], longest_minutes: 58, cut: false, fits_in: 60 },
    { split: 'upper_lower', sessions: ['upper', 'lower', 'full_body', 'upper', 'lower'], longest_minutes: 59, cut: false, fits_in: 60 },
    { split: 'upper_lower_ppl', sessions: ['upper', 'lower', 'push', 'pull', 'legs'], longest_minutes: 88, cut: true, fits_in: 90 },
  ],
  can_build: true,
  custom: null,
  start_from: [['chest', 'shoulders', 'triceps'], ['legs'], ['chest', 'shoulders', 'triceps'], ['back'], ['legs']],
  custom_fits: false,
  days_per_week: 5,
  minutes_per_session: 60,
  pro: false,
};
const MISSING: SplitCheck = {
  ok: false,
  problems: [{ code: 'missing_area', text: 'Add biceps to a day, so every muscle is trained.' }],
  tips: [],
  week: [],
  minutes_per_session: 60,
  cut: false,
  fits_in: 60,
};
const GOOD: SplitCheck = {
  ok: true,
  problems: [],
  tips: ['Chest and back once a week: twice usually grows faster.'],
  week: [
    { weekday: 0, title: 'Back and biceps', areas: ['back', 'biceps'], minutes: 52, cut: false },
    { weekday: 1, title: 'Legs', areas: ['legs'], minutes: 48, cut: false },
  ],
  minutes_per_session: 60,
  cut: false,
  fits_in: 60,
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
  api.getFocus.mockResolvedValue(PICKER);
  api.pickFocus.mockImplementation(async (focus) => ({ ...PICKER_PRO, focus }));
  api.getSplit.mockResolvedValue(SPLIT);
  api.pickSplit.mockImplementation(async (split) => ({ ...SPLIT, split, current: split ?? 'upper_lower_ppl' }));
  api.checkOwnSplit.mockImplementation(async (days) => (days.some((d) => d.includes('biceps')) ? GOOD : MISSING));
  api.saveOwnSplit.mockImplementation(async (days) => ({ ...SPLIT, pro: true, split: 'custom', current: 'custom', custom: days, custom_fits: true }));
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


it('Home → a ready-made split, one sheet, a new block', async () => {
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  expect(await find('This block: Upper / lower + push pull legs.')).toBeOnTheScreen();
  expect(screen.getByText('Upper · Lower · Full body · Upper · Lower')).toBeOnTheScreen();
  expect(screen.getByRole('radio', { name: /^Let the app choose/ })).toBeSelected();
  expect(screen.queryByText('Switch split')).toBeNull(); // nothing picked yet

  await tap('Upper / lower');
  await tap('Switch split');
  expect(await find('Switch to Upper / lower?')).toBeOnTheScreen();
  await tap('Switch and start a new block');
  await wait(100);
  expect(api.pickSplit).toHaveBeenCalledWith('upper_lower', undefined);
  expect(await find('Lock In: workout 1')).toBeOnTheScreen(); // back on Home
});

it('Settings → Your split; offline it waits', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Your split'));
  await find('Ready-made');
  setConnected(false);
  await act(async () => onlineManager.setOnline(false));
  await tap('Full body');
  expect(await find('Connect to switch your split.')).toBeOnTheScreen();
  expect(screen.getByText('Switch split')).toBeDisabled();
});

it('build your own, free: try it, the check says why, and the button opens Pro', async () => {
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  await tap(await find('Build your own'));
  expect(await find('Day 1 · Chest, shoulders and triceps')).toBeOnTheScreen();
  expect(screen.getByText(/^Building your own split is part of Lock In Pro\./)).toBeOnTheScreen();
  expect(await find('✋ Add biceps to a day, so every muscle is trained.')).toBeOnTheScreen();

  await tap(screen.getAllByLabelText('Biceps')[3]!);
  expect(await find('Day 4 · Back and biceps')).toBeOnTheScreen();
  expect(await find('Mon · Back and biceps · about 52 min')).toBeOnTheScreen();
  expect(screen.getByText('Tip: Chest and back once a week: twice usually grows faster.')).toBeOnTheScreen();
  expect(screen.queryByText(/^✋/)).toBeNull();
  await tap('See Lock In Pro ›');
  expect(await find('Coming at launch ›')).toBeOnTheScreen();
  expect(api.saveOwnSplit).not.toHaveBeenCalled();
});

it('build your own, Pro: saved after one sheet, only when the check passes', async () => {
  api.getPro.mockResolvedValue(PRO);
  api.getSplit.mockResolvedValue({ ...SPLIT, pro: true });
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  await tap(await find('Build your own'));
  await find('✋ Add biceps to a day, so every muscle is trained.');
  expect(screen.getByText('Save my split')).toBeDisabled();

  await tap(screen.getAllByLabelText('Biceps')[3]!);
  await find('Mon · Back and biceps · about 52 min');
  await tap('Save my split');
  await tap(await find('Save and start a new block'));
  await wait(100);
  expect(api.saveOwnSplit).toHaveBeenCalledWith([['chest', 'shoulders', 'triceps'], ['legs'], ['chest', 'shoulders', 'triceps'], ['back', 'biceps'], ['legs']], undefined);
  expect(await find('Lock In: workout 1')).toBeOnTheScreen();
});

it('a day longer than their time: the sheet raises it first, or keeps it (ADR 0049)', async () => {
  const LONG: SplitCheck = {
    ...GOOD,
    week: [{ weekday: 0, title: 'Shoulders, triceps and biceps', areas: ['shoulders', 'triceps', 'biceps'], minutes: 72, cut: true }],
    minutes_per_session: 45,
    cut: true,
    fits_in: 75,
  };
  api.checkOwnSplit.mockImplementation(async (days) => (days.some((d) => d.includes('biceps')) ? LONG : MISSING));
  api.getPro.mockResolvedValue(PRO);
  api.getSplit.mockResolvedValue({ ...SPLIT, pro: true, minutes_per_session: 45 });
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  await tap(await find('Build your own'));
  await find('Day 1 · Chest, shoulders and triceps');
  await tap(screen.getAllByLabelText('Biceps')[3]!);
  expect(await find('Mon · Shoulders, triceps and biceps · about 72 min')).toBeOnTheScreen();
  const line =
    'Some days need more than your 45 minutes, so their last moves get cut. With 75-minute workouts, every day stays whole.';
  expect(screen.getByText(line)).toBeOnTheScreen();

  await tap('Save my split');
  await tap(await find('Save with 75-minute workouts'));
  await wait(100);
  expect(api.saveOwnSplit).toHaveBeenLastCalledWith(expect.any(Array), { minutes: 75 });
});

it('keeping their time saves the split as it is', async () => {
  const LONG: SplitCheck = { ...GOOD, minutes_per_session: 45, cut: true, fits_in: null };
  api.checkOwnSplit.mockImplementation(async (days) => (days.some((d) => d.includes('biceps')) ? LONG : MISSING));
  api.getPro.mockResolvedValue(PRO);
  api.getSplit.mockResolvedValue({ ...SPLIT, pro: true, minutes_per_session: 45 });
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  await tap(await find('Build your own'));
  await find('Day 1 · Chest, shoulders and triceps');
  await tap(screen.getAllByLabelText('Biceps')[3]!);
  await find(/With no time limit, every day stays whole\.$/);
  await tap('Save my split');
  expect(await find('Save with no time limit')).toBeOnTheScreen();
  await tap('Save and keep 45 minutes');
  await wait(100);
  expect(api.saveOwnSplit).toHaveBeenLastCalledWith(expect.any(Array), undefined);
});

it('a ready-made split with longer days says so and can raise the time', async () => {
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  const hint = 'Upper · Lower · Push · Pull · Legs · days up to about 88 min (you picked 60)';
  expect(await find(hint)).toBeOnTheScreen();
  await tap('Upper / lower + push pull legs');
  await tap('Switch split');
  await tap(await find('Switch with 90-minute workouts'));
  await wait(100);
  expect(api.pickSplit).toHaveBeenCalledWith('upper_lower_ppl', { minutes: 90 });
});

it('an easy day clears the day', async () => {
  await renderRouter('./src/app');
  await tap(await find('Change my split ›'));
  await tap(await find('Build your own'));
  await find('Day 2 · Legs');
  await tap(screen.getAllByLabelText('Easy day')[1]!);
  expect(await find('Day 2 · Easy day')).toBeOnTheScreen();
  await tap('Start again');
  expect(await find('Day 2 · Legs')).toBeOnTheScreen();
});

it('Home: the bro-split pair only on a week it can change; the link only for goals with splits', async () => {
  api.getProfileOrNull.mockResolvedValue({ ...PROFILE, bro_split_available: true, prefers_bro_split: false });
  api.getOrCreatePlan.mockResolvedValue({ plan: { ...PLAN, routine_kind: 'upper_lower_ppl', uses_push_pull_legs: true }, justCreated: false });
  const first = await renderRouter('./src/app');
  expect(await find('Bro split')).toBeOnTheScreen();
  await first.unmount();
});

it('Home: a picked upper/lower isn’t overruled by the bro-split pair', async () => {
  api.getProfileOrNull.mockResolvedValue({ ...PROFILE, bro_split_available: true, prefers_bro_split: false });
  api.getOrCreatePlan.mockResolvedValue({ plan: { ...PLAN, routine_kind: 'upper_lower' }, justCreated: false });
  await renderRouter('./src/app');
  await find('Change my split ›');
  expect(screen.queryByText('Bro split')).toBeNull();
});

it('Home: no split link when the goal sets the week', async () => {
  api.getProfileOrNull.mockResolvedValue({ ...PROFILE, goal: 'lose_fat' });
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  expect(screen.queryByText('Change my split ›')).toBeNull();
});
