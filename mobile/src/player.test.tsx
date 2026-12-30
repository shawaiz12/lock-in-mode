/**
 * The workout player through the REAL screens and navigator, with the API faked and
 * time faked: plan -> preview -> warm-up timer -> sets and rests -> "How did that feel?"
 * -> what changed -> back to the plan. Plus continuing, editing, HIIT running by itself,
 * swaps, a failed save, and the next block.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

import type { Plan, Profile, Session, SessionResult, WorkoutDetail } from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { ApiError } from '@/api/problem';
import { resetStorage } from '@/test/kv-store';
import { setConnected } from '@/test/network';
import { detail, row, timed, workout } from '@/test/fixtures';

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
  saveProfile: jest.fn(),
  getOrCreatePlan: jest.fn(),
  getWorkout: jest.fn(),
  getOpenSessionOrNull: jest.fn(),
  startSession: jest.fn(),
  getExercise: jest.fn(),
  logSet: jest.fn(),
  deleteSet: jest.fn(),
  finishSession: jest.fn(),
  skipWorkout: jest.fn(),
  swapExercise: jest.fn(),
  sayWhereItHurts: jest.fn(),
  startNextBlock: jest.fn(),
  // Changing a workout (ADR 0061): Pro here, so the older tests aren't asked anything.
  getCustomizing: jest.fn(),
  getLiveChoices: jest.fn(),
  pickExercise: jest.fn(),
  addExercise: jest.fn(),
  // Home's skill-track card (ADR 0048): none running.
  getTotals: jest.fn(async () => ({ workouts: 0, sets: 0, weeks_kept: 0 })),
  getTracks: jest.fn(async () => ({ tracks: [], pro: false, max_active: 2 })),
}));

const mockAlerts = { countIn: jest.fn(), done: jest.fn(), ticked: jest.fn() };
jest.mock('@/ui/alerts', () => ({ useAlerts: () => mockAlerts }));
jest.mock('expo-keep-awake', () => ({ useKeepAwake: jest.fn() }));

const api = jest.mocked(endpoints);
/** Any phone time (ISO): the journal sends when each thing happened (ADR 0033). */
const AT = expect.any(String);
notifyManager.setScheduler((callback) => callback());

// A whole-app test does a lot: on a fresh checkout (CI) the first one also compiles every
// screen. Jest's default of 5 s per test is too tight on a busy machine.
jest.setTimeout(120_000);

// What the phone saved (the cache, the journal) starts empty, and the phone online.
beforeEach(() => {
  resetStorage();
  setConnected(true);
  onlineManager.setOnline(true);
});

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

function plan(overrides: Partial<Plan> = {}): Plan {
  return {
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
    ...overrides,
  };
}

/** Warm-up: one 5 s move. Main: dumbbell bench 2 × 8–12 at 40 kg, 60 s rest. */
const BENCH: WorkoutDetail = workout({
  warm_up: [timed('wu', 'March in place', { seconds: 5 })],
  main: [row('a', 'Dumbbell bench press', { sets: 2, rest_seconds: 60, weight_kg: 40 })],
});

function session(sets: Session['sets'] = []): Session {
  return { id: 's1', workout_id: 'w1', started_at: '2026-11-25T10:00:00Z', finished_at: null, feedback: null, sets };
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
    ...overrides,
  };
}

function setUp(w: WorkoutDetail = BENCH, open: Session | null = null) {
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: plan(), justCreated: false });
  api.getWorkout.mockResolvedValue(w);
  api.getOpenSessionOrNull.mockResolvedValue(open);
  api.startSession.mockResolvedValue(open ?? session());
  api.getExercise.mockImplementation(async (id: string) =>
    detail(id, { equipment: id === 'x-a' ? ['dumbbells'] : [], is_timed: id.startsWith('x-wu') }),
  );
  api.logSet.mockImplementation(async (where, body) => ({
    planned_exercise_id: where.plannedExerciseId,
    set_number: where.setNumber,
    reps: body.reps ?? null,
    weight_kg: body.weight_kg ?? null,
    seconds: body.seconds ?? null,
  }));
  api.finishSession.mockResolvedValue(result());
  api.getCustomizing.mockResolvedValue({ pro: true, workout_ids: [], free_used: false, videos_left: 0, next_on: '2100-01-01' });
}

beforeEach(() => {
  jest.clearAllMocks();
});

/** Tap the element showing `target` (or an element already found). */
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
    // The current set's label shows in its card and in the list below: either will do.
    const [element] = screen.queryAllByText(text);
    if (element) return element;
    await wait(50);
  }
  return screen.getByText(text);
}

/** Plan -> preview -> player. */
async function openPlayer() {
  const router = await renderRouter('./src/app');
  await tap(await find('Lock In: workout 1'));
  await tap(await find('Lock In: start'));
  return router;
}

it('does a whole workout: timer, sets, rest, feedback, what changed, back to the plan', async () => {
  setUp();
  api.finishSession.mockResolvedValue(
    result({ progress: [{ exercise: { id: 'x-a', slug: 'a', name: 'Dumbbell bench press', difficulty: 2 }, change: 'heavier', weight_kg: 42.5, seconds: null, set_change: 0 }] }),
  );
  const router = await openPlayer();

  // Warm-up: one Start runs the timer; at zero it beeps, buzzes and logs by itself.
  expect(await find('Lock In: start warm-up')).toBeOnTheScreen();
  expect(router.getPathname()).toBe('/workout/w1/play');
  expect(api.startSession).toHaveBeenCalledWith('w1', AT);
  await tap('Lock In: start warm-up');
  expect(await find('0:05')).toBeOnTheScreen();
  await wait(5_100);
  expect(mockAlerts.done).toHaveBeenCalledTimes(1);
  expect(api.logSet).toHaveBeenCalledWith(
    { sessionId: 's1', plannedExerciseId: 'wu', setNumber: 1 },
    { reps: null, weight_kg: null, seconds: 5, logged_at: AT },
  );

  // Main: pre-filled at the bottom of the range with the suggested weight; one tap.
  expect(await find('Set 1 of 2')).toBeOnTheScreen();
  await tap('✓ 8 reps · 40 kg');
  expect(api.logSet).toHaveBeenLastCalledWith(
    { sessionId: 's1', plannedExerciseId: 'a', setNumber: 1 },
    { reps: 8, weight_kg: 40, seconds: null, logged_at: AT },
  );

  // Rest: counts down, then beeps and shows the next set.
  expect(await find('1:00')).toBeOnTheScreen();
  expect(screen.getByText('Up next: Dumbbell bench press · set 2 of 2')).toBeOnTheScreen();
  await wait(60_100);
  expect(mockAlerts.done).toHaveBeenCalledTimes(2);
  expect(await find('Set 2 of 2')).toBeOnTheScreen();
  await tap(await find('✓ 8 reps · 40 kg'));

  // Last set: no rest, straight to the question.
  expect(await find('Workout done')).toBeOnTheScreen();
  await tap('Just right');
  expect(await find('Locked in.')).toBeOnTheScreen();
  expect(api.finishSession).toHaveBeenCalledWith('s1', 'just_right', AT);
  expect(screen.getByText('Stepping up')).toBeOnTheScreen();
  expect(screen.getByText('Dumbbell bench press: 42.5 kg next time')).toBeOnTheScreen();

  await tap('Lock In: done');
  await wait(200);
  expect(router.getPathname()).toBe('/plan');
});

it('continues an open workout where it was left', async () => {
  const open = session([
    { planned_exercise_id: 'wu', set_number: 1, reps: null, weight_kg: null, seconds: 5 },
    { planned_exercise_id: 'a', set_number: 1, reps: 10, weight_kg: 40, seconds: null },
  ]);
  setUp(BENCH, open);

  await renderRouter('./src/app');
  await tap(await find('Lock In: continue workout 1'));

  expect(await find('Set 2 of 2')).toBeOnTheScreen();
  expect(screen.getByText('2 of 3 sets')).toBeOnTheScreen(); // the warm-up move and set 1 were logged before
});

it('changes a set before ticking it: − / + by a real weight step', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 1, weight_kg: 40 })] }));
  await openPlayer();

  await find('Tap a number to change it');
  const [number] = screen.getAllByLabelText('Change the numbers');
  await tap(number!);
  await fireEvent.press(screen.getByLabelText('More reps'));
  await fireEvent.press(screen.getByLabelText('More reps'));
  await fireEvent.press(screen.getByLabelText('More weight'));
  await tap('Save');

  await tap(await find('✓ 10 reps · 42.5 kg'));
  expect(api.logSet).toHaveBeenCalledWith(expect.anything(), { reps: 10, weight_kg: 42.5, seconds: null, logged_at: AT });
});

it('an assisted machine: the kg is help, everywhere it is shown (ADR 0058)', async () => {
  const machine = row('a', 'Assisted pull-up machine', { sets: 1, weight_kg: 40 });
  setUp(workout({ main: [{ ...machine, exercise: { ...machine.exercise, assisted: true } }] }));
  await openPlayer();
  await tap(await find('kg help'));
  expect(screen.queryByLabelText('Weight')).toBeNull();
  await fireEvent.press(await screen.findByLabelText('Less help'));
  await tap('Save');
  expect(await find('✓ 8 reps · 37.5 kg help')).toBeOnTheScreen();
});

it('runs HIIT by itself after one Start: work, rest, next move, every round', async () => {
  setUp(
    workout({
      format: 'intervals',
      kind: 'hiit',
      main: [
        timed('h1', 'Squat jump', { sets: 2, seconds: 3, rest_seconds: 2, effort: 8 }),
        timed('h2', 'High knees', { sets: 2, seconds: 3, rest_seconds: 2, effort: 8 }),
      ],
    }),
  );
  await openPlayer();

  await tap(await find('Lock In: start HIIT'));
  await wait(3 * 3_000 + 3 * 2_000 + 3_500);

  expect(api.logSet).toHaveBeenCalledTimes(4);
  expect(mockAlerts.countIn).toHaveBeenCalled(); // 3, 2, 1 before each end
  expect(await find('Workout done')).toBeOnTheScreen();
});

it('the strength test asks how many, then saves it', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1, reps_min: null, reps_max: null, is_test: true })] }));
  await openPlayer();

  expect(await find('As many good reps as you can, stop with 2 left')).toBeOnTheScreen();
  await tap('How many did you do?');
  await fireEvent.changeText(screen.getByLabelText('Reps'), '14');
  await tap('Save');
  await tap(await find('✓ Save 14 reps'));

  expect(api.logSet).toHaveBeenCalledWith(expect.anything(), { reps: 14, weight_kg: null, seconds: null, logged_at: AT });
});

it('"This hurts": swaps it, asks where, and offers a limit after the workout', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 1 })] }));
  const swapped = workout({
    main: [
      row('a', 'Dumbbell bench press', { sets: 1, swapped_out: true }),
      row('b', 'Floor press', { sets: 1 }),
    ],
  });
  api.swapExercise.mockResolvedValue({
    workout: swapped,
    swapped_out: { id: 'x-a', slug: 'a', name: 'Dumbbell bench press', difficulty: 2 },
    swapped_in: { id: 'x-b', slug: 'b', name: 'Floor press', difficulty: 2 },
    left_out: false,
  });
  api.sayWhereItHurts.mockResolvedValue('shoulders');
  api.saveProfile.mockImplementation(async (body) => ({ ...PROFILE, ...body }) as Profile);
  await openPlayer();

  await tap(await find('More'));
  await tap('This hurts: swap it');
  expect(await find('Dumbbell bench press → Floor press')).toBeOnTheScreen();
  expect(api.swapExercise).toHaveBeenCalledWith('w1', 'a', 'x-a', 'hurts');
  await tap('Shoulders');
  expect(api.sayWhereItHurts).toHaveBeenCalledWith('x-a', 'shoulders');

  await tap(await find(/^✓ /));
  await tap(await find('Skip'));
  expect(await find('Go easy on your shoulders in every workout?')).toBeOnTheScreen();
  expect(api.finishSession).toHaveBeenCalledWith('s1', null, AT);
  await tap('Yes');
  await wait(100);
  expect(api.saveProfile).toHaveBeenCalledWith(expect.objectContaining({ limits: ['shoulders'] }));
});

it('a set that could not be sent waits on the phone, and goes when asked', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 2, rest_seconds: 0 })] }));
  api.logSet.mockRejectedValueOnce(new TypeError('Network request failed'));
  await openPlayer();

  await tap(await find('✓ 8 reps'));
  expect(await find('1 set is saved on this phone. It syncs when you’re online.')).toBeOnTheScreen();
  await tap('Try now');
  await wait(100);

  expect(screen.queryByText('1 set is saved on this phone. It syncs when you’re online.')).toBeNull();
  expect(api.logSet).toHaveBeenCalledTimes(2);
});

it('finishing sends a set that failed first, then shows what changed', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1 })] }));
  api.logSet.mockRejectedValueOnce(new TypeError('Network request failed'));
  await openPlayer();

  await tap(await find('✓ 8 reps'));
  await tap(await find('Just right'));

  expect(await find('Locked in.')).toBeOnTheScreen();
  expect(api.logSet).toHaveBeenCalledTimes(2);
  const [lastSet] = api.logSet.mock.invocationCallOrder.slice(-1);
  expect(lastSet).toBeLessThan(api.finishSession.mock.invocationCallOrder[0] ?? 0);
});

it('finishing early still counts, and can be taken back', async () => {
  setUp();
  await openPlayer();

  await tap(await find('More'));
  await tap('Finish workout now');
  expect(await find('Ending here?')).toBeOnTheScreen();
  await tap('‹ Keep going');
  expect(await find('Lock In: start warm-up')).toBeOnTheScreen();
});

it('starts the next block once this one is complete, after "Ready for more?"', async () => {
  setUp();
  const done = plan({
    block_complete: true,
    next_workout_id: null,
    level_up: {
      to: 'some_experience',
      reason: 'strength_marks',
      good_weeks: 4,
      what_changes: ['A little more volume each week.'],
      check_with_doctor: false,
    },
  });
  api.getOrCreatePlan.mockResolvedValue({ plan: done, justCreated: false });
  api.startNextBlock.mockResolvedValue(plan({ id: 'plan-2', block_number: 2 }));

  await renderRouter('./src/app');
  expect(await find('Ready for more?')).toBeOnTheScreen();
  expect(screen.getByText('A little more volume each week.')).toBeOnTheScreen();
  const profileLoads = api.getProfileOrNull.mock.calls.length;
  await tap('Yes, move up');

  expect(await find('Your plan · block 2 · 5 weeks')).toBeOnTheScreen();
  expect(api.startNextBlock).toHaveBeenCalledWith(true);
  // Moving up changed the level in the answers: they're loaded again (ADR 0043).
  expect(api.getProfileOrNull.mock.calls.length).toBeGreaterThan(profileLoads);
});

it('without an offer, the button starts the next block', async () => {
  setUp();
  api.getOrCreatePlan.mockResolvedValue({ plan: plan({ block_complete: true, next_workout_id: null }), justCreated: false });
  api.startNextBlock.mockResolvedValue(plan({ id: 'plan-2', block_number: 2 }));

  await renderRouter('./src/app');
  await tap(await find('Lock In: start block 2'));

  expect(await find('Your plan · block 2 · 5 weeks')).toBeOnTheScreen();
  expect(api.startNextBlock).toHaveBeenCalledWith(false);
});

it('shows how each move is done: its demo, or "coming soon" that opens the steps (ADR 0044)', async () => {
  // push-up has a demo (frames.ts); "a" (the bench) has none yet.
  setUp(workout({ main: [row('push-up', 'Push-up', { sets: 1 }), row('a', 'Dumbbell bench press', { sets: 1, weight_kg: 40 })] }));
  await openPlayer();

  await find('Push-up');
  expect(screen.getByTestId('demo-push-up')).toBeOnTheScreen();
  expect(screen.queryByTestId('demo-coming-soon')).toBeNull();

  // Tick the push-up: the rest shows the next move, the bench, which has no demo yet.
  await tap(await find(/^✓ \d+ reps$/));
  for (let waited = 0; waited < 1500 && !screen.queryByTestId('demo-coming-soon'); waited += 50) await wait(50);
  expect(screen.getByTestId('demo-coming-soon')).toBeOnTheScreen();
  expect(screen.getByText('Demonstration coming soon')).toBeOnTheScreen();
  expect(screen.queryByTestId('demo-push-up')).toBeNull();

  // "Tap for the steps" opens the bench's how-to: steps, cues, the common mistake.
  await fireEvent.press(screen.getByTestId('demo-coming-soon'));
  expect(await find('1. Start in position.')).toBeOnTheScreen();
  expect(screen.getByText('Common mistake')).toBeOnTheScreen();
});

// --- lifetime totals on the finish screen (ADR 0053) -------------------------------------------

async function finishWith(lifetime: SessionResult['lifetime']) {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1 })] }));
  api.finishSession.mockResolvedValue(result({ lifetime }));
  await openPlayer();
  await tap(await find('✓ 8 reps'));
  await tap(await find('Just right'));
  expect(await find('Locked in.')).toBeOnTheScreen();
}

it('the finish screen counts every workout so far, quietly, and Home’s row is read again', async () => {
  api.getTotals.mockClear();
  await finishWith({ workout_number: 23, milestone: false });
  expect(await find('23 workouts locked in so far.')).toBeOnTheScreen();
  expect(screen.queryByText('All time')).toBeNull();
  expect(api.getTotals.mock.calls.length).toBeGreaterThan(1);
});

it('a round number gets the gold card, said once, with no confetti', async () => {
  await finishWith({ workout_number: 100, milestone: true });
  expect(await find('Nobody can take that back. It only goes up from here.')).toBeOnTheScreen();
  expect(screen.getAllByText('100 workouts locked in.')).toHaveLength(1);
  expect(screen.queryByText(/so far/)).toBeNull();
  expect(screen.queryByTestId('confetti', { includeHiddenElements: true })).toBeNull();
});

it('nothing ticked: no count', async () => {
  await finishWith(null);
  await wait(3000);
  expect(screen.queryByText(/locked in so far|first workout is locked/)).toBeNull();
});

// --- extra sets (ADR 0056) ---------------------------------------------------------------

const TWO = workout({
  main: [
    row('a', 'Dumbbell bench press', { sets: 1, rest_seconds: 60, weight_kg: 40, group: 0 }),
    row('b', 'Push-up', { sets: 1, rest_seconds: 60, group: 1 }),
  ],
});

it('one more set while resting: back to that exercise, from the numbers just lifted, then on', async () => {
  setUp(TWO);
  await openPlayer();
  await find('Tap a number to change it');
  await tap(screen.getAllByLabelText('Change the numbers')[0]!);
  await fireEvent.press(screen.getByLabelText('More weight'));
  await tap('Save');
  await tap(await find('✓ 8 reps · 42.5 kg'));

  expect(await find('Up next: Push-up')).toBeOnTheScreen();
  expect(screen.getByText('+ Add a set')).toBeOnTheScreen(); // for the push-up below
  await tap('+ One more set of Dumbbell bench press');
  expect(await find('Up next: Dumbbell bench press · extra set')).toBeOnTheScreen();
  await tap('Skip rest');
  await tap(await find('✓ 8 reps · 42.5 kg'));

  expect(api.logSet).toHaveBeenLastCalledWith(
    { sessionId: 's1', plannedExerciseId: 'a', setNumber: 2 },
    { reps: 8, weight_kg: 42.5, seconds: null, logged_at: AT },
  );
  expect(await find('Up next: Push-up')).toBeOnTheScreen();
  expect(screen.getByText('2 of 3 sets')).toBeOnTheScreen();
});

it('a set added by mistake can be taken away again, a ticked one only unticked', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 2, rest_seconds: 0 })] }));
  await openPlayer();
  await tap(await find('+ Add a set'));
  await tap(await find('+ Add a set'));
  await tap(await find('Extra set'));
  await find('Save');
  expect(screen.queryByText('Remove this set')).toBeNull(); // not the last one: no gaps
  await tap('Cancel');
  await tap(await find('Extra set 2'));
  await tap(await find('Remove this set'));
  await wait(100);
  expect(screen.queryByText('Extra set 2')).toBeNull();
  await tap(await find('Extra set'));
  await tap(await find('Remove this set'));
  await wait(100);
  expect(screen.queryByText('Extra set')).toBeNull();
  expect(screen.getByText('0 of 2 sets')).toBeOnTheScreen();

  // A planned set can't be removed.
  await tap(screen.getAllByText('Set 2 of 2')[0]!);
  await find('Save');
  expect(screen.queryByText('Remove this set')).toBeNull();
  await tap('Cancel');
});

it('after everything is done there is still time for one more', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1 })] }));
  await openPlayer();
  await tap(await find('✓ 8 reps'));
  expect(await find('Workout done')).toBeOnTheScreen();
  await tap('+ Add a set');
  await tap(await find('+ One more set of Push-up'));
  await tap(await find('✓ 8 reps'));
  expect(api.logSet).toHaveBeenLastCalledWith(
    { sessionId: 's1', plannedExerciseId: 'a', setNumber: 2 },
    { reps: 8, weight_kg: null, seconds: null, logged_at: AT },
  );
  expect(await find('Workout done')).toBeOnTheScreen();
});

it('from "More": a set of something done earlier, not of what was skipped', async () => {
  setUp(
    workout({
      main: [
        row('a', 'Dumbbell bench press', { sets: 1, rest_seconds: 0, group: 0 }),
        row('b', 'Push-up', { sets: 1, rest_seconds: 0, group: 1 }),
        row('c', 'Squat', { sets: 1, rest_seconds: 0, group: 2 }),
      ],
    }),
  );
  await openPlayer();
  await tap(await find('More'));
  expect(screen.queryByText('Add a set to something you did')).toBeNull(); // nothing done yet
  await tap('Skip this exercise');
  await tap(await find('✓ 8 reps'));
  await find('Squat');
  await tap('More');
  await tap(await find('Add a set to something you did'));
  expect(await find('+ One more set of Push-up')).toBeOnTheScreen();
  expect(screen.queryByText('+ One more set of Dumbbell bench press')).toBeNull();
  await tap('+ One more set of Push-up');
  expect((await find('Extra set'))).toBeOnTheScreen();
});

it('an extra set done offline waits on the phone and is sent with the rest', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1 })] }));
  await openPlayer();
  await tap(await find('+ Add a set'));
  api.logSet.mockRejectedValueOnce(new TypeError('Network request failed'));
  await tap(await find('✓ 8 reps'));
  await tap(await find('Skip rest'));
  await tap(await find('✓ 8 reps'));
  await tap(await find('Just right'));
  expect(await find('Locked in.')).toBeOnTheScreen();
  const numbers = api.logSet.mock.calls.map(([where]) => where.setNumber);
  expect(numbers).toEqual([1, 1, 2]);
});

it('continues with the extra sets done before', async () => {
  const done = (id: string, n: number) => ({ planned_exercise_id: id, set_number: n, reps: 8, weight_kg: null, seconds: null });
  setUp(TWO, session([done('a', 1), done('a', 2)]));
  await renderRouter('./src/app');
  await tap(await find('Lock In: continue workout 1'));
  expect(await find('Push-up')).toBeOnTheScreen();
  expect(screen.getByText('2 of 3 sets')).toBeOnTheScreen();
});

it.each([
  ['a recovery week', { recovery: true }],
  ['back after a break', { comeback_week: 1 }],
])('%s: says once that the planned sets are enough, and still lets them', async (_, parts) => {
  setUp(workout({ ...parts, main: [row('a', 'Push-up', { sets: 2 })] }));
  await openPlayer();
  expect(await find('+ Add a set')).toBeOnTheScreen();
  expect(screen.getByText('This week is lighter on purpose. The planned sets are enough.')).toBeOnTheScreen();
});

it('an ordinary week says nothing about it, and the strength test offers no extra set', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 2 })] }));
  await openPlayer();
  expect(await find('+ Add a set')).toBeOnTheScreen();
  expect(screen.queryByText(/lighter on purpose/)).toBeNull();
});

it('no extra try at the strength test', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1, reps_min: null, reps_max: null, is_test: true })] }));
  await openPlayer();
  await find('How many did you do?');
  expect(screen.queryByText('+ Add a set')).toBeNull();
});

it('a ticked extra set is unticked like any other, and between two sets there is one button', async () => {
  const done = (n: number) => ({ planned_exercise_id: 'a', set_number: n, reps: 8, weight_kg: null, seconds: null });
  setUp(workout({ main: [row('a', 'Push-up', { sets: 3 })] }), session([done(1), done(4)]));
  await renderRouter('./src/app');
  await tap(await find('Lock In: continue workout 1'));
  await tap(await find('Extra set'));
  expect(await find('Untick this set')).toBeOnTheScreen();
  expect(screen.queryByText('Remove this set')).toBeNull();
  await tap('Cancel');

  await tap(await find('✓ 8 reps'));
  expect(await find('Up next: Push-up · set 3 of 3')).toBeOnTheScreen();
  expect(screen.getByText('+ Add a set')).toBeOnTheScreen();
  expect(screen.queryByText('+ One more set of Push-up')).toBeNull();
});

// --- ending a part, and double taps (ADR 0061) --------------------------------------------

const LONG_WARM_UP = workout({
  warm_up: [timed('w1', 'March in place', { seconds: 90 }), timed('w2', 'Leg swings'), timed('w3', 'Hip circles')],
  main: [row('a', 'Push-up', { sets: 2 })],
});

it('one tap ends the whole warm-up, keeps the seconds done, and can be taken back', async () => {
  setUp(LONG_WARM_UP);
  await openPlayer();
  await tap(await find('Lock In: start warm-up'));
  await wait(12_000);
  await tap('End warm-up');

  expect(await find('✓ 8 reps')).toBeOnTheScreen();
  expect(screen.queryByText(/^Start/)).toBeNull();
  expect(api.logSet).toHaveBeenCalledTimes(1);
  expect(api.logSet).toHaveBeenCalledWith(
    { sessionId: 's1', plannedExerciseId: 'w1', setNumber: 1 },
    { reps: null, weight_kg: null, seconds: 12, logged_at: AT },
  );

  expect(screen.getByText('Warm-up ended.')).toBeOnTheScreen();
  await tap('Go back');
  expect(await find('Start 30 s')).toBeOnTheScreen(); // the second move: the first is done
  expect(screen.queryByText('Warm-up ended.')).toBeNull();
  await wait(600);
  await tap('End warm-up'); // also while nothing runs
  expect(await find('✓ 8 reps')).toBeOnTheScreen();
  expect(api.logSet).toHaveBeenCalledTimes(1);
});

it('a double tap on "start warm-up" or "End warm-up" does one thing, not two', async () => {
  setUp(LONG_WARM_UP);
  await openPlayer();
  await tap(await find('Lock In: start warm-up'));
  await wait(150);
  await tap('End warm-up');
  expect(screen.getByText('Next move')).toBeOnTheScreen(); // still running
  await wait(600);
  await tap('Next move');
  await wait(100);
  await tap('End warm-up'); // not a double tap: another button. Under a second of leg swings:
  expect(api.logSet).toHaveBeenCalledTimes(1); // not worth a set
  await wait(100);
  await tap('✓ 8 reps');
  expect(await find('Set 1 of 2')).toBeOnTheScreen(); // not ticked
  expect(api.logSet).toHaveBeenCalledTimes(1);
  await wait(600);
  await tap('✓ 8 reps');
  expect(api.logSet).toHaveBeenCalledTimes(2);
});

it('"Next move" goes on by itself: the clock of the next one runs', async () => {
  setUp(LONG_WARM_UP);
  await openPlayer();
  await tap(await find('Lock In: start warm-up'));
  await wait(5_000);
  await tap('Next move');
  expect(await find('0:30')).toBeOnTheScreen();
  await wait(3_000);
  expect(await find('0:27')).toBeOnTheScreen();
  expect(api.logSet).toHaveBeenCalledWith(expect.objectContaining({ plannedExerciseId: 'w1' }), expect.objectContaining({ seconds: 5 }));
});

it('a HIIT move passed over is not a short one: it would make the next workout easier', async () => {
  setUp(workout({ format: 'intervals', kind: 'hiit', main: [timed('h1', 'Squat jump', { seconds: 20 }), timed('h2', 'High knees', { seconds: 20 })] }));
  await openPlayer();
  await tap(await find('Lock In: start HIIT'));
  await wait(6_000);
  await tap('Next move');
  await wait(1_000);
  expect(api.logSet).not.toHaveBeenCalled();
  expect(screen.queryByText('Swap exercise')).toBeNull(); // nothing to hit while it runs
  await tap('End HIIT');
  expect(await find('HIIT ended.')).toBeOnTheScreen(); // on the last screen: still a way back
  await tap('Go back');
  expect(await find('Start 20 s')).toBeOnTheScreen();
});

it('a double tap on one timer never starts it again', async () => {
  setUp(workout({ main: [timed('p', 'Plank', { sets: 2, seconds: 40, rest_seconds: 0 })] }));
  await openPlayer();
  await tap(await find('Start 40 s'));
  await wait(100);
  await tap('Stop early'); // the second half of a double tap on "Start"
  expect(screen.getByText('Stop early')).toBeOnTheScreen();
  await wait(8_000);
  await tap('Stop early');
  await tap(await find('Start 40 s')); // the second half of a double tap on "Stop"
  expect(screen.queryByText('Stop early')).toBeNull();
  expect(api.logSet).toHaveBeenCalledTimes(1);
  await wait(600);
  await tap('Start 40 s');
  expect(await find('Stop early')).toBeOnTheScreen();
});

// --- their own exercises while they train (ADR 0061) ---------------------------------------

const heads = (muscle: 'chest' | 'quads') => (muscle === 'chest' ? (['chest_mid'] as const) : (['quads_vastus'] as const));
const pickable = (id: string, name: string, muscle: 'chest' | 'quads' = 'chest') => ({
  exercise: { id, slug: id, name, difficulty: 2 },
  muscle,
  heads: [...heads(muscle)],
  movement: muscle === 'chest' ? ('horizontal_push' as const) : ('squat' as const),
  is_timed: false,
  hard: false,
  cautions: [],
  sets: 3,
  reps_min: 8,
  reps_max: 12,
  seconds: null,
  rest_seconds: 90,
});
const CHOICES = {
  circuit: false,
  trains: [{ exercise_id: 'x-a', muscle: 'chest' as const, heads: ['chest_mid' as const], movement: 'horizontal_push' as const }],
  choices: [pickable('x-sq', 'Goblet squat', 'quads'), pickable('x-a', 'Dumbbell bench press'), pickable('x-fly', 'Machine press')],
};
const FREE = { pro: false, workout_ids: [], free_used: false, videos_left: 0, next_on: '2100-01-01' };

it('picks another exercise in the middle of a set: same muscle first, the sets left on the new one', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 2, rest_seconds: 0 })] }));
  api.getLiveChoices.mockResolvedValue(CHOICES);
  api.pickExercise.mockResolvedValue(
    workout({ main: [row('a', 'Dumbbell bench press', { sets: 1, swapped_out: true }), row('fly', 'Machine press', { sets: 1 })] }),
  );
  await openPlayer();
  api.logSet.mockRejectedValueOnce(new TypeError('Network request failed')); // still on the phone
  await tap(await find('✓ 8 reps'));
  await tap(await find('Swap exercise'));
  await tap(await find('Pick one myself'));

  expect(await find('Closest match')).toBeOnTheScreen();
  expect(screen.getByText('Machine press')).toBeOnTheScreen();
  expect(screen.queryByText('Dumbbell bench press')).toBeNull(); // the one it replaces
  expect(screen.queryByText('Goblet squat')).toBeNull(); // another muscle: one tap further
  expect(screen.queryByLabelText('Quads')).toBeNull();
  await tap('Other muscles');
  await fireEvent.press(screen.getByLabelText('Quads'));
  expect(await find('Goblet squat')).toBeOnTheScreen();
  expect(screen.queryByText('Closest match')).toBeNull();
  await fireEvent.press(screen.getByLabelText('Chest'));
  await tap(await find('Machine press'));

  expect(await find('Dumbbell bench press → Machine press')).toBeOnTheScreen();
  expect(api.pickExercise).toHaveBeenCalledWith('w1', { id: 'a', exerciseId: 'x-a' }, 'x-fly');
  expect(api.logSet).toHaveBeenCalledTimes(2);
  const sent = api.logSet.mock.invocationCallOrder.at(-1);
  expect(sent).toBeLessThan(api.pickExercise.mock.invocationCallOrder[0]!); // the server knows the set first
  expect(await find('Set 1 of 1').catch(() => find('✓ 8 reps'))).toBeOnTheScreen();
});

it('adds an exercise once everything is done, and goes on with it', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 1 })] }));
  api.getLiveChoices.mockResolvedValue(CHOICES);
  api.addExercise.mockResolvedValue(
    workout({ main: [row('a', 'Dumbbell bench press', { sets: 1 }), row('fly', 'Machine press', { sets: 2, group: 1, added: true })] }),
  );
  await openPlayer();
  await tap(await find('✓ 8 reps'));
  expect(await find('Workout done')).toBeOnTheScreen();
  await tap('+ Add an exercise');
  expect(await find('The muscles you’re training today come first.')).toBeOnTheScreen();
  await tap(await find('Machine press'));

  expect(await find('Machine press is added.')).toBeOnTheScreen();
  expect(api.addExercise).toHaveBeenCalledWith('w1', 'x-fly');
  expect(await find('Set 1 of 2')).toBeOnTheScreen();
  expect(screen.getByText('1 of 1 sets')).toBeOnTheScreen(); // the workout is still whole
});

it('finishing early, then one more after all: back into the workout', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 2 })] }));
  api.getLiveChoices.mockResolvedValue(CHOICES);
  api.addExercise.mockResolvedValue(workout({ main: [row('a', 'Dumbbell bench press', { sets: 2 }), row('fly', 'Machine press', { added: true })] }));
  await openPlayer();
  await tap(await find('More'));
  await tap('Finish workout now');
  await tap(await find('+ Add an exercise'));
  await tap(await find('Machine press'));
  expect(await find('✓ 8 reps')).toBeOnTheScreen();
  expect(screen.queryByText('How did that feel?')).toBeNull();
});

it('free: asks once before using the month’s change, then anything goes in this workout', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 2 })] }));
  api.getCustomizing.mockResolvedValue(FREE);
  await openPlayer();
  expect((await screen.findAllByText('1 free')).length).toBe(2);
  await tap('+ Add a set');
  expect(await find('Use this month’s free change?')).toBeOnTheScreen();
  await tap('Not this one');
  await wait(100);
  expect(screen.queryByText('Extra set')).toBeNull();

  await tap('+ Add a set');
  await tap(await find('Change this workout'));
  expect(await find('Extra set')).toBeOnTheScreen();
  expect(screen.queryByText('1 free')).toBeNull();
  await tap('+ Add a set');
  expect(await find('Extra set 2')).toBeOnTheScreen();
  expect(screen.queryByText('Use this month’s free change?')).toBeNull();
});

it('free, and the month is used: says when the next one comes; swaps stay free', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 2 })] }));
  api.getCustomizing.mockResolvedValue({ pro: false, workout_ids: ['w0'], free_used: true, videos_left: 0, next_on: '2100-02-01' });
  api.swapExercise.mockResolvedValue({
    workout: workout({ main: [row('b', 'Floor press')] }),
    swapped_out: { id: 'x-a', slug: 'a', name: 'Dumbbell bench press', difficulty: 2 },
    swapped_in: { id: 'x-b', slug: 'b', name: 'Floor press', difficulty: 2 },
    left_out: false,
  });
  await openPlayer();
  await wait(100);
  for (const button of ['+ Add a set', '+ Add an exercise']) {
    await tap(button);
    expect(await find(/Your next free change is on 1 February\. With Lock In Pro/)).toBeOnTheScreen();
    await tap('Not now');
    await wait(100);
  }
  expect(screen.queryByText('Extra set')).toBeNull();
  await tap('Swap exercise');
  await tap(await find('Pick one myself'));
  expect(await find('You changed a workout this month')).toBeOnTheScreen();
  expect(api.getLiveChoices).not.toHaveBeenCalled();
  await tap('Not now');
  await tap('Swap exercise');
  await tap(await find('Show another (today only)'));
  expect(await find('Dumbbell bench press → Floor press')).toBeOnTheScreen();
});

it('the server refuses: said in its own words, and the month is read again', async () => {
  setUp(workout({ main: [row('a', 'Dumbbell bench press', { sets: 2 })] }));
  api.getLiveChoices.mockResolvedValue(CHOICES);
  api.pickExercise.mockRejectedValue(new ApiError(409, 'free_change_used', 'You changed a workout this month. The next free change is on 1 January.'));
  await openPlayer();
  await tap(await find('Swap exercise'));
  await tap(await find('Pick one myself'));
  const asked = api.getCustomizing.mock.calls.length;
  await tap(await find('Machine press'));
  expect(await find(/^You changed a workout this month\. The next/)).toBeOnTheScreen();
  expect(api.getCustomizing.mock.calls.length).toBeGreaterThan(asked);
});

it('the strength test and a cardio day: swapping only, nothing to pick or add', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 1, reps_min: null, reps_max: null, is_test: true })] }));
  await openPlayer();
  await tap(await find('Swap exercise'));
  expect(await find('This hurts: swap it')).toBeOnTheScreen();
  expect(screen.queryByText('Pick one myself')).toBeNull();
});

it('without a connection: no picking, sets still go on', async () => {
  setUp(workout({ main: [row('a', 'Push-up', { sets: 2 })] }));
  await openPlayer();
  await find('Swap exercise');
  await act(async () => {
    setConnected(false);
    onlineManager.setOnline(false);
  });
  expect(screen.getByRole('button', { name: '+ Add an exercise' })).toBeDisabled();
  await tap('Swap exercise');
  expect(await find(/^Swapping needs a connection/)).toBeOnTheScreen();
  await tap('Keep it');
  await tap('+ Add a set');
  expect(await find('Extra set')).toBeOnTheScreen();
});
