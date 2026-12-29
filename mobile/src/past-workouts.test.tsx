/**
 * Past workouts (ADR 0056) through the REAL screens, the API faked. (Scaffolding as in
 * this-week.test.tsx.)
 *
 *   Home's all-time row / Your progress / a done workout -> the list -> one workout, every
 *   set -> fix a wrong number.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

import type {
  Buddy,
  Me,
  PastSet,
  PastWorkout,
  PastWorkoutDetail,
  Plan,
  Pro,
  Profile,
  Week,
} from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { ApiError } from '@/api/problem';
import { deviceTimeZone } from '@/state/reminders';
import { row, workout, wardrobe, NO_STORE } from '@/test/fixtures';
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
  getMe: jest.fn(),
  updateMe: jest.fn(),
  getWeek: jest.fn(),
  getXp: jest.fn(),
  getBuddy: jest.fn(),
  getMuscles: jest.fn(),
  getBestsTotal: jest.fn(),
  getTotals: jest.fn(async () => ({ workouts: 23, sets: 1412, weeks_kept: 9 })),
  getPro: jest.fn(),
  getFocus: jest.fn(async () => ({ focus: null, current: null, pro: false, choices: [] })),
  getHistory: jest.fn(),
  getPastWorkouts: jest.fn(),
  getPastWorkout: jest.fn(),
  fixPastSet: jest.fn(),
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



const ref = (id: string, name: string) => ({ id, slug: id, name, difficulty: 2 });
const DAY = (day: number) => new Date(2026, 11, day, 18).toISOString();
const past = (id: string, title: string, day: number, over: Partial<PastWorkout> = {}): PastWorkout => ({
  workout_id: id,
  title,
  block: 1,
  week: 1,
  finished_at: DAY(day),
  minutes: 48,
  sets: 4,
  volume_kg: 1120,
  ...over,
});
const set = (n: number, over: Partial<PastSet>): PastSet => ({ set_number: n, reps: null, weight_kg: null, seconds: null, ...over });
const PUSH: PastWorkoutDetail = {
  ...past('w-push', 'Push', 7),
  feedback: 'just_right',
  new_bests: [{ exercise: ref('x-bench', 'Bench press'), kind: 'weight', value: 400, previous: 40 }],
  exercises: [
    { planned_exercise_id: 'p-wu', part: 'warm_up', exercise: ref('x-wu', 'March in place'), weighted: false, weight_step: 2.5, sets: [set(1, { seconds: 30 })] },
    {
      planned_exercise_id: 'p-bench',
      part: 'main',
      exercise: ref('x-bench', 'Bench press'),
      weighted: true,
      weight_step: 2.5,
      sets: [set(1, { reps: 8, weight_kg: 400 }), set(2, { reps: 8, weight_kg: 40 })],
    },
    { planned_exercise_id: 'p-push', part: 'main', exercise: ref('x-push', 'Push-up'), weighted: false, weight_step: 2.5, sets: [set(1, { reps: 14 })] },
  ],
};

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
  api.getMe.mockResolvedValue(me());
  api.updateMe.mockImplementation(async (changes) => ({ ...me(), ...changes }) as Me);
  api.getWeek.mockResolvedValue(WEEK);
  api.getXp.mockResolvedValue({ total: 320, level: 3, xp_into: 20, xp_needed: 400 });
  api.getBuddy.mockResolvedValue(BUDDY);
  api.getMuscles.mockResolvedValue({ week_start: '2026-11-23', next_workout: null, groups: [] });
  api.getBestsTotal.mockResolvedValue(9);
  api.getPro.mockResolvedValue(FREE);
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

/** The app opened, then this screen on top of Home. */
async function openAt(path: string) {
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push(path as Href));
}

beforeEach(() => {
  api.getHistory.mockResolvedValue({ pro: false, exercises: [] });
  api.getPastWorkouts.mockResolvedValue({ workouts: [past('w-push', 'Push', 7), past('w-pull', 'Pull', 5, { minutes: null, volume_kg: 0 })], next: null });
  api.getPastWorkout.mockResolvedValue(PUSH);
});

it('from Home’s all-time row to every set of a workout', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await findLabel(/^All time/));
  expect(await find('Your workouts')).toBeOnTheScreen();
  expect(screen).toHavePathname('/my-workouts');
  expect(screen.getByText('48 min · 4 sets · 1,120 kg lifted')).toBeOnTheScreen();
  expect(screen.getByText('4 sets')).toBeOnTheScreen(); // left open, bodyweight: only what means something
  expect(screen.queryByText('Show older workouts')).toBeNull();

  await fireEvent.press(await findLabel(/^Push, Mon 7 Dec/));
  expect(await find('Bench press')).toBeOnTheScreen();
  expect(screen).toHavePathname('/my-workouts/w-push');
  expect(api.getPastWorkout).toHaveBeenCalledWith('w-push');
  expect(screen.getByText(/^Mon 7 Dec.* · Block 1, week 1$/)).toBeOnTheScreen();
  for (const text of ['48', '1,120', 'kg lifted', 'Felt just right', 'Warm-up', '30 s', '400 kg × 8', '40 kg × 8', '14 reps']) {
    expect(screen.getByText(text)).toBeOnTheScreen();
  }
  expect(screen.getByText('Bench press: 400 kg (was 40 kg)')).toBeOnTheScreen();
  expect(screen.queryByText('Cool-down')).toBeNull();
});

it('fixes a wrong number, and everything read from it asks again', async () => {
  const fixed: PastWorkoutDetail = {
    ...PUSH,
    new_bests: [],
    volume_kg: 640,
    exercises: PUSH.exercises.map((e) =>
      e.planned_exercise_id === 'p-bench' ? { ...e, sets: [set(1, { reps: 8, weight_kg: 40 }), e.sets[1]!] } : e,
    ),
  };
  api.fixPastSet.mockResolvedValue(fixed);
  await renderRouter('./src/app');
  await fireEvent.press(await findLabel(/^All time/));
  await fireEvent.press(await findLabel(/^Push, Mon 7 Dec/));
  await fireEvent.press(await findLabel('Bench press, set 1: 400 kg × 8'));
  expect(await find('Your bests, graphs and next weight follow. XP and your streak stay as you earned them.')).toBeOnTheScreen();
  expect(screen.queryByLabelText('Seconds')).toBeNull();
  api.getPastWorkout.mockResolvedValue(fixed);
  api.getPastWorkouts.mockClear();
  api.getBestsTotal.mockClear();
  api.getWorkout.mockClear();
  await fireEvent.changeText(screen.getByLabelText('Weight'), '40');
  await tap('Save changes');
  await wait(300);

  expect(api.fixPastSet).toHaveBeenCalledWith(
    { workoutId: 'w-push', plannedExerciseId: 'p-bench', setNumber: 1 },
    { reps: 8, weight_kg: 40, seconds: null },
  );
  expect(screen.queryByText('Save changes')).toBeNull();
  expect(screen.queryByText('400 kg × 8')).toBeNull();
  expect(screen.getAllByText('40 kg × 8')).toHaveLength(2);
  expect(screen.queryByText('New best')).toBeNull();
  expect(api.getPastWorkouts).toHaveBeenCalled();
  expect(api.getBestsTotal).toHaveBeenCalled();
  expect(api.getWorkout).toHaveBeenCalled(); // the next workout: its weight and "last time"
});

it('an assisted machine: help, not kg lifted (ADR 0058)', async () => {
  const machine = { ...PUSH.exercises[1]!, exercise: { ...ref('x-m', 'Assisted pull-up machine'), assisted: true } };
  api.getPastWorkout.mockResolvedValue({ ...PUSH, exercises: [machine], new_bests: [] });
  await openAt('/my-workouts/w-push');
  await fireEvent.press(await findLabel('Assisted pull-up machine, set 2: 40 kg help × 8'));
  expect(screen.getByText('40 kg help × 8')).toBeOnTheScreen();
  expect(await screen.findByLabelText('Help')).toBeOnTheScreen();
  expect(screen.getByText('Set 2: 40 kg help × 8')).toBeOnTheScreen();
});

it('a fix that can’t be sent says so and keeps what was typed', async () => {
  api.fixPastSet.mockRejectedValue(new TypeError('Network request failed'));
  await openAt('/my-workouts/w-push');
  await fireEvent.press(await findLabel('Push-up, set 1: 14 reps'));
  expect(screen.queryByLabelText('Weight')).toBeNull(); // no weight for a push-up
  await fireEvent.changeText(screen.getByLabelText('Reps'), '');
  await tap('Save changes');
  await wait(100);
  expect(api.fixPastSet).not.toHaveBeenCalled(); // no number: nothing to save yet
  await fireEvent.changeText(screen.getByLabelText('Reps'), '15');
  await tap('Save changes');
  expect(await find("Can't reach Lock In Mode. Check your connection and try again.")).toBeOnTheScreen();
  expect(screen.getByLabelText('Reps').props.value).toBe('15');
  await tap('Cancel');
  await wait(100);
  expect(screen.getByText('14 reps')).toBeOnTheScreen();
});

it('older workouts load when asked, once', async () => {
  api.getPastWorkouts.mockImplementation(async (before) =>
    before === null
      ? { workouts: [past('w-push', 'Push', 7)], next: 'w-push' }
      : { workouts: [past('w-old', 'Legs', 1)], next: null },
  );
  await openAt('/my-workouts');
  await tap(await find('Show older workouts'));
  expect(await find('Legs')).toBeOnTheScreen();
  expect(screen.getByText('Push')).toBeOnTheScreen();
  expect(api.getPastWorkouts).toHaveBeenLastCalledWith('w-push');
  expect(screen.queryByText('Show older workouts')).toBeNull();
});

it('nothing done yet: says what will be here', async () => {
  api.getPastWorkouts.mockResolvedValue({ workouts: [], next: null });
  await openAt('/my-workouts');
  expect(await find('Every workout you finish is kept here, set by set.')).toBeOnTheScreen();
});

it('Your progress shows the latest three and the way to all of them', async () => {
  await openAt('/progress');
  expect(await find('Push')).toBeOnTheScreen();
  expect(api.getPastWorkouts).toHaveBeenCalledWith(null, 3);
  await tap('All your workouts ›');
  await wait(300);
  expect(screen).toHavePathname('/my-workouts');
});

it('a done workout of the plan opens what was really done', async () => {
  api.getWorkout.mockResolvedValue(workout({ status: 'done', main: [row('a', 'Push-up')] }));
  await openAt('/workout/w1');
  await tap(await find('See what you did'));
  expect(await find('Bench press')).toBeOnTheScreen();
  expect(api.getPastWorkout).toHaveBeenCalledWith('w1');
});

it('finished without a single set: said plainly, no error', async () => {
  api.getPastWorkout.mockRejectedValue(new ApiError(404, 'past_workout_not_found', 'No finished workout with this id'));
  await openAt('/my-workouts/w1');
  expect(await find('No sets were ticked in this workout.')).toBeOnTheScreen();
  expect(api.getPastWorkout).toHaveBeenCalledTimes(1);
});
