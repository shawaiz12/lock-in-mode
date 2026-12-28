/**
 * "This week" (ADR 0055) through the REAL screens, the API faked. (Scaffolding as in
 * split.test.tsx.)
 *
 *   Home's week tile / Settings -> how many workouts fit -> what they'd be -> one tap ->
 *   Home with the changed week. Back to the normal one until a workout is started.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';

import type {
  Buddy,
  Me,
  Plan,
  Pro,
  Profile,
  ThisWeek,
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
  getThisWeek: jest.fn(),
  changeThisWeek: jest.fn(),
  undoThisWeek: jest.fn(),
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


const THIS_WEEK: ThisWeek = {
  week_start: '2026-12-28',
  next_week: false,
  done: 0,
  planned: 5,
  usual: 5,
  split: null,
  can_undo: false,
  choices: [
    { workouts: 1, options: [{ split: 'full_body', sessions: [{ title: 'Full body A', minutes: 58 }] }] },
    {
      workouts: 2,
      options: [
        { split: 'full_body', sessions: [{ title: 'Full body A', minutes: 58 }, { title: 'Full body B', minutes: 57 }] },
        { split: 'upper_lower', sessions: [{ title: 'Upper body A', minutes: 59 }, { title: 'Lower body A', minutes: 55 }] },
      ],
    },
    {
      workouts: 3,
      options: [
        { split: 'push_pull_legs', sessions: [{ title: 'Push', minutes: 57 }, { title: 'Pull', minutes: 58 }, { title: 'Legs', minutes: 60 }] },
        { split: 'full_body', sessions: [{ title: 'Full body A', minutes: 58 }, { title: 'Full body B', minutes: 57 }, { title: 'Full body C', minutes: 58 }] },
      ],
    },
  ],
};
const CHANGED: Plan = {
  ...PLAN,
  next_workout_id: 'p1',
  fitted_week: { week: 1, workouts: 3, split: 'push_pull_legs' },
  workouts: [
    { ...PLAN.workouts[0]!, id: 'p1', kind: 'push', title: 'Push' },
    { ...PLAN.workouts[0]!, id: 'p2', position: 2, kind: 'pull', title: 'Pull' },
    { ...PLAN.workouts[0]!, id: 'p3', position: 3, week: 2, title: 'Full body B' },
  ],
};
const CHANGED_WEEK: ThisWeek = { ...THIS_WEEK, done: 0, planned: 3, split: 'push_pull_legs', can_undo: true };
const problem = (code: string, detail: string) => new ApiError(409, code, detail);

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
  api.getThisWeek.mockResolvedValue(THIS_WEEK);
  api.changeThisWeek.mockResolvedValue(CHANGED);
  api.undoThisWeek.mockResolvedValue(PLAN);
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



it('Home → 3 workouts, push pull legs suggested, and Home shows the changed week', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('This week: 1 of 3 workouts'));
  await find('How many workouts this week?');
  // Nothing picked yet: no options and no button, so a look changes nothing.
  expect(screen.queryByText(/^Lock In: \d/)).toBeNull();
  expect(screen.queryByText('Back to my normal week')).toBeNull();

  await tap(screen.getByRole('radio', { name: '3 workouts' }));
  expect(screen.getByRole('radio', { name: /^Push pull legs \(recommended\)/ })).toBeSelected();
  expect(screen.getByText('Push · Pull · Legs · about 60 min each')).toBeOnTheScreen();
  expect(screen.getByText('These can be done on days in a row.')).toBeOnTheScreen();

  api.getOrCreatePlan.mockResolvedValue({ plan: CHANGED, justCreated: false });
  await tap('Lock In: 3 workouts');
  await wait(100);
  expect(api.changeThisWeek).toHaveBeenCalledWith(3, 'push_pull_legs');
  expect(await find('Week 1 · changed for this week')).toBeOnTheScreen(); // back on Home
  expect(screen.getByText('Week 2')).toBeOnTheScreen();
  expect(screen.getByText('Changed ›')).toBeOnTheScreen();
});

it('another split is one tap, and a new number starts from its own suggestion', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('This week'));
  await find('How many workouts this week?');
  await tap(screen.getByRole('radio', { name: '3 workouts' }));
  await tap('Full body');
  expect(screen.getByRole('radio', { name: /^Full body/ })).toBeSelected();
  expect(screen.getByText('Full body needs a rest day between workouts.')).toBeOnTheScreen();
  await tap(screen.getByRole('radio', { name: '2 workouts' }));
  expect(screen.getByRole('radio', { name: /^Full body \(recommended\)/ })).toBeSelected();
  await tap('Upper / lower');
  await tap(screen.getByRole('radio', { name: '3 workouts' }));
  expect(screen.getByRole('radio', { name: /^Push pull legs/ })).toBeSelected();
  await tap(screen.getByRole('radio', { name: '2 workouts' }));
  expect(screen.getByRole('radio', { name: /^Full body/ })).toBeSelected(); // not last time's pick
  await tap('Upper / lower');
  await tap('Lock In: 2 workouts');
  await wait(100);
  expect(api.changeThisWeek).toHaveBeenCalledWith(2, 'upper_lower');
});

it('one workout: no choice to make, and the streak line is honest', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('This week: 1 of 3 workouts'));
  await find('How many workouts this week?');
  await tap(screen.getByRole('radio', { name: '1 workout' }));
  expect(screen.getByText('Your week')).toBeOnTheScreen();
  expect(screen.queryByText(/recommended/)).toBeNull();
  expect(screen.getByText(/A week counts for your streak from 2/)).toBeOnTheScreen();
});

it('a changed week opens on what it is, and can go back to normal', async () => {
  api.getThisWeek.mockResolvedValue(CHANGED_WEEK);
  await renderRouter('./src/app');
  await tap(await findLabel('This week: 1 of 3 workouts'));
  await find('Back to my normal week');
  expect(screen.getByRole('radio', { name: '3 workouts' })).toBeSelected();
  expect(screen.getByRole('radio', { name: /^Push pull legs/ })).toBeSelected();
  expect(screen.queryByText(/^Lock In: \d/)).toBeNull(); // that is what it already is
  await tap('Back to my normal week');
  await wait(100);
  expect(api.undoThisWeek).toHaveBeenCalledTimes(1);
  expect(api.changeThisWeek).not.toHaveBeenCalled();
  expect(await find('Lock In: workout 1')).toBeOnTheScreen();
});

it('says why it can’t change now, and looks again when the week moved on', async () => {
  api.changeThisWeek.mockRejectedValue(problem('week_doesnt_fit', 'Look again at what still fits this week'));
  await renderRouter('./src/app');
  await tap(await findLabel('This week: 1 of 3 workouts'));
  await find('How many workouts this week?');
  await tap(screen.getByRole('radio', { name: '3 workouts' }));
  await tap('Lock In: 3 workouts');
  expect(await find(/Look again at what still fits/)).toBeOnTheScreen();
  expect(api.getThisWeek).toHaveBeenCalledTimes(2);

  await act(async () => {
    setConnected(false);
    onlineManager.setOnline(false);
  });
  await wait(100);
  expect(await find('Connect to change your week.')).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: /Lock In: 3 workouts/ })).toBeDisabled();
});

it('between blocks there is no week to change yet', async () => {
  api.getThisWeek.mockRejectedValue(problem('block_complete', 'Start the next block first'));
  await renderRouter('./src/app');
  await tap(await findLabel('This week: 1 of 3 workouts'));
  expect(await find(/Start your next one from Home/)).toBeOnTheScreen();
});
