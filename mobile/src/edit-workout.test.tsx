/**
 * Changing a workout yourself (ADR 0057) through the REAL screens, the API faked.
 * (Scaffolding as in past-workouts.test.tsx.)
 *
 *   A workout -> "Change this workout" -> numbers, order, another exercise, one more ->
 *   Save: just this one, or every week with Pro -> undo.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

import type {
  Buddy,
  Me,
  EditChoice,
  EditItem,
  Plan,
  Pro,
  Profile,
  Week,
  WorkoutEditRead,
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
  getCustomizing: jest.fn(),
  getWorkoutEdit: jest.fn(),
  checkWorkoutEdit: jest.fn(),
  saveWorkoutEdit: jest.fn(),
  undoWorkoutEdit: jest.fn(),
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




const choice = (id: string, name: string, over: Partial<EditChoice> = {}): EditChoice => ({
  exercise: { id, slug: id, name, difficulty: 2 },
  muscle: 'chest',
  heads: ['chest_mid'],
  movement: 'horizontal_push',
  is_timed: false,
  hard: false,
  cautions: [],
  sets: 3,
  reps_min: 8,
  reps_max: 12,
  seconds: null,
  rest_seconds: 90,
  ...over,
});
const EDIT: WorkoutEditRead = {
  can_edit: true,
  why_not: null,
  day: 'Push',
  can_keep: true,
  why_not_keep: null,
  pro: false,
  edited: false,
  kept: false,
  circuit: false,
  trains: [
    { exercise_id: 'ex-bench', muscle: 'chest', heads: ['chest_mid'], movement: 'horizontal_push' },
    { exercise_id: 'x-press', muscle: 'shoulders', heads: ['delt_front'], movement: 'vertical_push' },
  ],
  choices: [
    choice('ex-bench', 'Bench press'),
    choice('ex-fly', 'Cable fly', { sets: 2, reps_min: 10, reps_max: 15, rest_seconds: 60 }),
    choice('ex-dip', 'Chest dip', { hard: true, cautions: ['shoulders'] }),
    choice('ex-curl', 'Dumbbell curl', { muscle: 'biceps' }),
    choice('ex-raise', 'Lateral raise', { muscle: 'shoulders', heads: ['delt_side'], movement: 'vertical_push' }),
    choice('ex-plank', 'Plank', { muscle: 'core', is_timed: true, reps_min: null, reps_max: null, seconds: 40 }),
  ],
};
const bench = row('bench', 'Bench press', { exercise: { id: 'ex-bench', slug: 'bench', name: 'Bench press', difficulty: 2 }, sets: 3, group: 0 });
const press = row('press', 'Shoulder press', { sets: 3, group: 1 });
const PUSH = workout({ title: 'Push', main: [bench, press], total_minutes: 40 });
const item = (r: typeof bench, over: Partial<EditItem> = {}): EditItem => ({
  planned_exercise_id: r.id,
  exercise_id: r.exercise.id,
  sets: r.sets,
  reps_min: r.reps_min,
  reps_max: r.reps_max,
  seconds: r.seconds,
  rest_seconds: r.rest_seconds,
  ...over,
});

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

beforeEach(() => {
  api.getWorkout.mockResolvedValue(PUSH);
  api.getWorkoutEdit.mockResolvedValue(EDIT);
  api.getCustomizing.mockResolvedValue({ pro: false, workout_ids: [], free_used: false, videos_left: 0, next_on: '2100-01-01' });
  api.checkWorkoutEdit.mockResolvedValue({ minutes: 52, tips: [] });
  api.saveWorkoutEdit.mockResolvedValue(PUSH);
  api.undoWorkoutEdit.mockResolvedValue(PUSH);
});

/** The app opened, the workout, then "Change this workout". */
async function openEdit() {
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push('/workout/w1' as Href));
  await tap(await find('Change this workout'));
  await wait(100);
}

const button = (name: string) => screen.getByRole('button', { name });

it('numbers, order, another exercise and one more, saved for just this workout', async () => {
  await openEdit();
  expect(await find('Tap an exercise to change it.')).toBeOnTheScreen();
  expect(screen).toHavePathname('/workout/w1/edit');
  expect(screen.getByText('About 40 min')).toBeOnTheScreen();
  expect(button('Save')).toBeDisabled();

  await tap('Bench press');
  await fireEvent.press(await findLabel('More: sets'));
  await fireEvent.press(screen.getByLabelText('Less: reps from'));
  await fireEvent.press(screen.getByLabelText('More: rest'));
  await tap('Move down');
  await tap('Done');
  await tap('Shoulder press');
  await tap(await find('Pick another exercise'));
  expect(await find('Instead of Shoulder press. Same muscle first, the closest match on top.')).toBeOnTheScreen();
  expect(await find('Lateral raise')).toBeOnTheScreen(); // shoulders, like the press
  expect(screen.queryByText('Cable fly')).toBeNull(); // chest: they have to ask for it
  await tap('Other muscles');
  await fireEvent.press(await findLabel('Chest'));
  expect(screen.queryByText('Bench press')).toBeNull(); // in it already
  await tap('Cable fly');
  await tap(await find('+ Add an exercise'));
  await tap(await find('Other muscles'));
  await fireEvent.press(await findLabel('Core'));
  await tap(await find('Plank'));

  expect(await find('About 52 min')).toBeOnTheScreen();
  await tap('Save');
  expect(await find('Keep it like this?')).toBeOnTheScreen();
  await tap('Just this workout');
  await wait(300);

  expect(api.saveWorkoutEdit).toHaveBeenCalledWith(
    'w1',
    [
      item(press, { exercise_id: 'ex-fly', sets: 2, reps_min: 10, reps_max: 15 }),
      item(bench, { sets: 4, reps_min: bench.reps_min! - 1, rest_seconds: bench.rest_seconds + 15 }),
      { planned_exercise_id: null, exercise_id: 'ex-plank', sets: 3, reps_min: null, reps_max: null, seconds: 40, rest_seconds: 90 },
    ],
    false,
  );
  expect(screen).toHavePathname('/workout/w1');
});

it('a place opens on its own muscle, not on the first of the workout', async () => {
  await openEdit();
  await tap(await find('Shoulder press'));
  await tap(await find('Pick another exercise'));
  expect(await find('Lateral raise')).toBeOnTheScreen();
  expect(screen.queryByText('Cable fly')).toBeNull();
  expect(screen.queryByLabelText('Core')).toBeNull();
});

it('taking one out, never the last one', async () => {
  await openEdit();
  await tap(await find('Bench press'));
  await tap(await find('Take it out'));
  await wait(100);
  expect(screen.queryByText('Bench press')).toBeNull();
  await tap('Shoulder press');
  await find('Done');
  expect(screen.queryByText('Take it out')).toBeNull();
});

it('the library: search looks everywhere, notes warn, what suits the muscle is there', async () => {
  await openEdit();
  await tap(await find('+ Add an exercise'));
  expect(await find('Cable fly')).toBeOnTheScreen();
  expect(screen.queryByText('Dumbbell curl')).toBeNull();
  expect(screen.getByText('Can bother sore shoulders · Hard for your level')).toBeOnTheScreen();
  await fireEvent.changeText(screen.getByLabelText('Search exercises'), 'curl dumb');
  expect(await find('Dumbbell curl')).toBeOnTheScreen();
  expect(screen.queryByText('Cable fly')).toBeNull();
  await fireEvent.changeText(screen.getByLabelText('Search exercises'), 'zzz');
  expect(await find('Nothing with that name for your equipment.')).toBeOnTheScreen();
});

it('every week is Pro: free goes to the Pro screen, Pro saves it', async () => {
  await openEdit();
  await tap(await find('Bench press'));
  await tap(await find('Take it out'));
  await tap('Save');
  await tap(await find('Every Push day'));
  await wait(300);
  expect(api.saveWorkoutEdit).not.toHaveBeenCalled();
  expect(screen.getByText('Lock In Pro')).toBeOnTheScreen();
});

it('with Pro it is kept for the day', async () => {
  api.getWorkoutEdit.mockResolvedValue({ ...EDIT, pro: true });
  await openEdit();
  await tap(await find('Bench press'));
  await tap(await find('Take it out'));
  await tap('Save');
  await tap(await find('Every Push day'));
  await wait(300);
  expect(api.saveWorkoutEdit).toHaveBeenCalledWith('w1', [item(press)], true);
});

it('a workout that can only change once saves without asking, and says why', async () => {
  api.getWorkoutEdit.mockResolvedValue({ ...EDIT, can_keep: false, why_not_keep: 'This is your lighter week. Changes here are for this workout only.' });
  await openEdit();
  expect(await find(/^This is your lighter week/)).toBeOnTheScreen();
  await tap('Bench press');
  await tap(await find('Take it out'));
  await tap('Save');
  await wait(300);
  expect(api.saveWorkoutEdit).toHaveBeenCalledWith('w1', [item(press)], false);
});

it('friendly notes show with the change, and a refused save says why and keeps the change', async () => {
  api.checkWorkoutEdit.mockResolvedValue({ minutes: 71, tips: ['About 71 minutes. You asked for 60.'] });
  api.saveWorkoutEdit.mockRejectedValue(new ApiError(409, 'edit_not_possible', 'This workout changed since you opened it'));
  await openEdit();
  await tap(await find('Bench press'));
  await tap(await find('Take it out'));
  expect(await find('About 71 minutes. You asked for 60.')).toBeOnTheScreen();
  await tap('Save');
  await tap(await find('Just this workout'));
  expect(await find('This workout changed since you opened it')).toBeOnTheScreen();
  expect(screen.queryByText('Bench press')).toBeNull();
  expect(screen).toHavePathname('/workout/w1/edit');
});

it('the strength test, a skill track and a finisher stay as they are', async () => {
  api.getWorkout.mockResolvedValue(
    workout({
      main: [
        row('t', 'Pull-up practice', { skill_track: 'pull_up' }),
        row('a', 'Push-up', { is_test: true, reps_min: null, reps_max: null }),
        row('b', 'Leg press', {}),
        row('f', 'Burnout', { is_burnout: true, reps_min: null, reps_max: null }),
      ],
    }),
  );
  await openEdit();
  expect(await find('From your skill track. Change it in Settings.')).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: /^Pull-up practice/ })).toBeDisabled();
  expect(screen.getByRole('button', { name: /^Burnout/ })).toBeDisabled();
  await tap('Push-up');
  expect(await find('Move down')).toBeOnTheScreen();
  for (const gone of ['Move up', 'Pick another exercise', 'Take it out', 'Sets']) expect(screen.queryByText(gone)).toBeNull();
});

it('undo asks first, and going back with changes too', async () => {
  api.getWorkoutEdit.mockResolvedValue({ ...EDIT, edited: true });
  await openEdit();
  await tap(await find('Undo my changes'));
  await tap(await find('Cancel'));
  expect(api.undoWorkoutEdit).not.toHaveBeenCalled();

  await tap('Bench press');
  await tap(await find('Take it out'));
  await wait(100);
  expect(screen.queryByText('Undo my changes')).toBeNull(); // first save or leave this one
  await fireEvent.press(screen.getAllByLabelText('Back').at(-1)!);
  await tap(await find('Keep editing'));
  expect(screen).toHavePathname('/workout/w1/edit');
  await fireEvent.press(screen.getAllByLabelText('Back').at(-1)!);
  await tap(await find('Leave'));
  await wait(200);
  expect(screen).toHavePathname('/workout/w1');
  expect(api.saveWorkoutEdit).not.toHaveBeenCalled();
});

it('undo a kept day', async () => {
  api.getWorkoutEdit.mockResolvedValue({ ...EDIT, pro: true, kept: true });
  await openEdit();
  await tap(await find('Back to the app’s Push day'));
  expect(await find('Push goes back to the app’s exercises, in every week.')).toBeOnTheScreen();
  await tap('Yes, change it back');
  await wait(300);
  expect(api.undoWorkoutEdit).toHaveBeenCalledWith('w1');
  expect(screen).toHavePathname('/workout/w1');
});

it('started on another phone meanwhile: says what to do instead', async () => {
  api.getWorkoutEdit.mockRejectedValue(new ApiError(409, 'session_in_progress', 'This workout is started already'));
  await openEdit();
  expect(await find(/^This workout is started\. Change it while you train/, 8000)).toBeOnTheScreen();
});

it.each([
  ['done', workout({ status: 'done' })],
  ['cardio', workout({ format: 'continuous' })],
])('a %s workout has no button for it', async (_, shown) => {
  api.getWorkout.mockResolvedValue(shown);
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push('/workout/w1' as Href));
  await wait(500);
  expect(screen.queryByText('Change this workout')).toBeNull();
});

it('offline: connect first', async () => {
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push('/workout/w1' as Href));
  await find('Change this workout');
  await act(async () => onlineManager.setOnline(false));
  await wait(100);
  expect(screen.queryByText('Change this workout')).toBeNull();
  await act(async () => router.push('/workout/w1/edit' as Href));
  expect(await find('Connect to change this workout.')).toBeOnTheScreen();
});

// --- one workout a month is free (ADR 0061) ------------------------------------------------

it('free: says this is the month’s change, and the button says one is left', async () => {
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push('/workout/w1' as Href));
  expect(await find('1 free')).toBeOnTheScreen();
  await tap('Change this workout');
  expect(await find(/^This is your free change for this month/)).toBeOnTheScreen();
  const asked = api.getCustomizing.mock.calls.length;
  await tap('Bench press');
  await tap(await find('Take it out'));
  await tap('Save');
  await tap(await find('Just this workout'));
  await wait(300);
  expect(api.saveWorkoutEdit).toHaveBeenCalled();
  expect(api.getCustomizing.mock.calls.length).toBeGreaterThan(asked); // used now: read again
});

it('the month is used: said before they spend time on it, with the way to Pro', async () => {
  api.getCustomizing.mockResolvedValue({ pro: false, workout_ids: ['w0'], free_used: true, videos_left: 0, next_on: '2100-02-01' });
  await renderRouter('./src/app');
  await findLabel(/^All time/);
  await act(async () => router.push('/workout/w1' as Href));
  expect(await find('Pro')).toBeOnTheScreen();
  await tap('Change this workout');
  expect(await find('You changed a workout this month')).toBeOnTheScreen();
  expect(screen.getByText(/are always free/)).toBeOnTheScreen();
  expect(screen).toHavePathname('/workout/w1');
  await tap('See Lock In Pro ›');
  await wait(300);
  expect(screen).toHavePathname('/lock-in-pro');
});

it('the workout that has the month’s change opens like for Pro', async () => {
  api.getCustomizing.mockResolvedValue({ pro: false, workout_ids: ['w1'], free_used: true, videos_left: 0, next_on: '2100-02-01' });
  await openEdit();
  expect(await find('This workout is open for changes: change it as often as you like.')).toBeOnTheScreen();
});
