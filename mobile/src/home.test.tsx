/**
 * The redesign's new parts (ADR 0036) through the REAL screens, with the API faked:
 *
 *   Home: the world card speaks the next step, the "new bests" tile, the muscle map
 *   (front and back), and its sheet with every head.
 *   Settings: the name, the beep and vibration switches (this phone), "Share usage data",
 *   "Download my data" (a file offered to the share sheet), and "Delete account", which
 *   ends with this phone starting again as a brand-new guest.
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Animated } from 'react-native';

import { auth } from '@/api/client';
import type { Buddy, Me, Muscles, Plan, Profile, Week } from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { ApiError } from '@/api/problem';
import { FEEL_KEY, forgetFeel, getFeel } from '@/state/feel';
import { deviceTimeZone } from '@/state/reminders';
import { wardrobe, NO_STORE } from '@/test/fixtures';
import { resetFiles, shared, written } from '@/test/files';
import { resetStorage, storedItem } from '@/test/kv-store';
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
  getOpenSessionOrNull: jest.fn(),
  getMe: jest.fn(),
  updateMe: jest.fn(),
  getWeek: jest.fn(),
  getBuddy: jest.fn(),
  pickBuddy: jest.fn(),
  dressBuddy: jest.fn(),
  getPro: jest.fn(),
  getHistory: jest.fn(),
  getXp: jest.fn(),
  getMuscles: jest.fn(),
  getBestsTotal: jest.fn(),
  getTotals: jest.fn(async () => ({ workouts: 23, sets: 1412, weeks_kept: 9 })),
  saveDisplayName: jest.fn(),
  exportMyData: jest.fn(),
  deleteAccount: jest.fn(),
  // Home's skill-track card (ADR 0048): none running.
  getTracks: jest.fn(async () => ({ tracks: [], pro: false, max_active: 2 })),
}));
jest.mock('@/ui/alerts', () => ({
  useAlerts: () => ({ countIn: jest.fn(), done: jest.fn(), ticked: jest.fn() }),
  useSoundCheck: () => ({ loaded: true, playing: false, play: jest.fn() }),
}));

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

/** Chest and shoulders trained this week; back and biceps next. */
const MUSCLES = {
  week_start: '2026-11-23',
  next_workout: 'Pull',
  groups: [
    {
      group: 'chest',
      sets: 6,
      next_up: false,
      heads: [
        { head: 'chest_upper', sets: 3, next_up: false },
        { head: 'chest_mid', sets: 6, next_up: false },
        { head: 'chest_lower', sets: 0, next_up: false },
      ],
    },
    {
      group: 'back',
      sets: 0,
      next_up: true,
      heads: [
        { head: 'lats', sets: 0, next_up: true },
        { head: 'mid_back', sets: 0, next_up: true },
        { head: 'spinal_erectors', sets: 0, next_up: false },
      ],
    },
    {
      group: 'shoulders',
      sets: 1,
      next_up: false,
      heads: [
        { head: 'delt_front', sets: 1, next_up: false },
        { head: 'delt_side', sets: 0, next_up: false },
        { head: 'delt_rear', sets: 0, next_up: false },
      ],
    },
    {
      group: 'biceps',
      sets: 0,
      next_up: true,
      heads: [
        { head: 'biceps_long', sets: 0, next_up: true },
        { head: 'biceps_short', sets: 0, next_up: true },
        { head: 'brachialis', sets: 0, next_up: false },
      ],
    },
  ],
} as Muscles;

const BUDDY: Buddy = {
  enabled: true,
  buddy: 'him',
  stage: 2,
  path: 'lean',
  kept_weeks: 5,
  next_stage_at: 12,
  win_back_left: 0,
  look: { band: 'gold', tee: 'orange' },
  wardrobe: wardrobe(5),
};

function me(overrides: Partial<Me> = {}): Me {
  return {
    id: 'u1',
    is_guest: true,
    display_name: null,
    created_at: '2026-11-24T10:00:00Z',
    share_usage_data: true,
    time_zone: deviceTimeZone(),
    reminder: null,
    progress_summary: null,
    ...overrides,
  };
}

beforeEach(() => {
  jest.clearAllMocks();
  jest.mocked(auth.ensureSignedIn).mockResolvedValue(false);
  resetStorage();
  forgetFeel();
  resetFiles();
  resetNotifications();
  setConnected(true);
  onlineManager.setOnline(true);
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: PLAN, justCreated: false });
  api.getOpenSessionOrNull.mockResolvedValue(null);
  api.getMe.mockResolvedValue(me());
  api.updateMe.mockImplementation(async (changes) => ({ ...me(), ...changes }) as Me);
  api.getWeek.mockResolvedValue(WEEK);
  api.getBuddy.mockResolvedValue(BUDDY);
  api.pickBuddy.mockImplementation(async (who) => ({ ...BUDDY, buddy: who }));
  api.dressBuddy.mockImplementation(async (look) => ({ ...BUDDY, look }));
  api.getXp.mockResolvedValue({ total: 380, level: 4, xp_into: 80, xp_needed: 400 });
  api.getMuscles.mockResolvedValue(MUSCLES);
  api.getBestsTotal.mockResolvedValue(9);
  api.saveDisplayName.mockResolvedValue(undefined);
  api.exportMyData.mockResolvedValue({ account: { id: 'u1' } });
  api.deleteAccount.mockResolvedValue(undefined);
});

const tap = (target: string | RegExp | ReturnType<typeof screen.getByText>) =>
  fireEvent.press(typeof target === 'string' || target instanceof RegExp ? screen.getByText(target) : target);

async function wait(ms: number) {
  await act(async () => {
    await jest.advanceTimersByTimeAsync(ms);
  });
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
  await fireEvent.press(await findLabel('Settings'));
  expect(await find('Sound and feel')).toBeOnTheScreen();
}

// --- Home ----------------------------------------------------------------------------------

it('Home: the world speaks the next step, the streak runs along it, the bests tile counts', async () => {
  await renderRouter('./src/app');

  expect(await find('1 more this week?')).toBeOnTheScreen();
  expect(screen.getByText('4-week streak. 1 more workout keeps it going.')).toBeOnTheScreen();
  expect(screen.getByLabelText('1 of 3 workouts')).toBeOnTheScreen();
  expect(await findLabel('9 new bests')).toBeOnTheScreen();
  expect(screen.getByText('Lock In: workout 1')).toBeOnTheScreen();
  expect(screen.getByText('Pull · about 45 min')).toBeOnTheScreen();
});

it('Home: the buddy shows the week, by his stage and the week’s mood (ADR 0038)', async () => {
  await renderRouter('./src/app');
  expect(await findLabel('Mr. Locked-In, ready to train')).toBeOnTheScreen();
  expect(screen.getByText('1 more this week?')).toBeOnTheScreen();
});

it('Home: a kept week gets the mug; a missed one, a calm rest (never sad, never named in guilt)', async () => {
  api.getWeek.mockResolvedValue({ ...WEEK, done: 2, kept: true });
  await renderRouter('./src/app');
  expect(await findLabel('Mr. Locked-In, enjoying a hot drink')).toBeOnTheScreen();
  expect(screen.getByText('This week counts!')).toBeOnTheScreen();
});

it('the buddy stops moving behind another screen: there it only costs battery (ADR 0064)', async () => {
  const play = jest.spyOn(Animated, 'loop');
  await renderRouter('./src/app');
  await findLabel(/^Mr\. Locked-In/);
  expect(play).toHaveBeenCalled();
  const plays = play.mock.results.map((r) => jest.spyOn(r.value as Animated.CompositeAnimation, 'stop'));
  await fireEvent.press(screen.getByLabelText('Settings'));
  await find('Settings');
  for (const one of plays) expect(one).toHaveBeenCalled();
  play.mockRestore();
});

it('Home: after a missed week, the buddy rests until the next workout', async () => {
  api.getWeek.mockResolvedValue({ ...WEEK, done: 0, kept: false, streak: 0, last_week: 'missed' });
  api.getBuddy.mockResolvedValue({ ...BUDDY, buddy: 'her' });
  await renderRouter('./src/app');
  expect(await findLabel('Ms. Locked-In, resting')).toBeOnTheScreen();
  expect(screen.getByText('Locked-In’s resting. Ready when you are.')).toBeOnTheScreen();
  expect(screen.queryByText(/miss|sad|waiting/i)).toBeNull();
});

it('Home: on a first visit, the world card asks who trains with you; one tap picks', async () => {
  api.getBuddy.mockResolvedValue({ ...BUDDY, buddy: null });
  await renderRouter('./src/app');

  expect(await find('Who’s training with you?')).toBeOnTheScreen();
  expect(screen.getByLabelText('Train with Mr. Locked-In')).toBeOnTheScreen();
  await fireEvent.press(screen.getByLabelText('Train with Ms. Locked-In'));

  expect(api.pickBuddy.mock.calls[0]?.[0]).toBe('her');
  expect(await findLabel('Ms. Locked-In, ready to train')).toBeOnTheScreen();
  expect(screen.queryByText('Who’s training with you?')).toBeNull();
  expect(screen.getByText('4-week streak. 1 more workout keeps it going.')).toBeOnTheScreen();
});

it('Home: offline, the pick waits for a connection', async () => {
  api.getBuddy.mockResolvedValue({ ...BUDDY, buddy: null });
  await renderRouter('./src/app');
  expect(await find('Who’s training with you?')).toBeOnTheScreen();
  await act(async () => {
    setConnected(false);
    onlineManager.setOnline(false);
  });
  expect(screen.getByLabelText('Train with Mr. Locked-In')).toBeDisabled();
  await fireEvent.press(screen.getByLabelText('Train with Mr. Locked-In'));
  expect(api.pickBuddy).not.toHaveBeenCalled();
});

it('Home: with the buddy switched off on the server, the plain world card stays', async () => {
  api.getBuddy.mockResolvedValue({ ...BUDDY, enabled: false, buddy: null });
  await renderRouter('./src/app');
  expect(await find('1 more this week?')).toBeOnTheScreen();
  expect(screen.queryByText('Who’s training with you?')).toBeNull();
  expect(screen.queryByLabelText(/Locked-In/)).toBeNull();
});

it('Home: the muscle map says what was trained and what’s next, and shows every head', async () => {
  await renderRouter('./src/app');

  expect(await find('Chest, shoulders')).toBeOnTheScreen();
  expect(screen.getByText('Next up: back, biceps')).toBeOnTheScreen();
  await fireEvent.press(
    screen.getByLabelText('Muscles this week: Chest, shoulders. Next up: back, biceps.'),
  );

  expect(await find('Sets that trained each muscle since Monday. Warm-ups don’t count.')).toBeOnTheScreen();
  expect(screen.getAllByText('6 sets')).toHaveLength(2); // chest, and its mid head
  expect(screen.getByText('Upper chest')).toBeOnTheScreen();
  expect(screen.getByText('Rear delts')).toBeOnTheScreen(); // every head, trained or not
  expect(screen.getByText('Long head (outer)')).toBeOnTheScreen();
  expect(screen.getAllByText('Next up')).toHaveLength(2); // back and biceps
});

it('Home: before the first workout of the week, nothing is trained yet', async () => {
  api.getWeek.mockResolvedValue({ ...WEEK, done: 0, streak: 0 });
  api.getMuscles.mockResolvedValue({
    ...MUSCLES,
    groups: MUSCLES.groups.map((g) => ({ ...g, sets: 0, heads: g.heads.map((h) => ({ ...h, sets: 0 })) })),
  });
  api.getBestsTotal.mockResolvedValue(1);
  await renderRouter('./src/app');

  expect(await find('Ready when you are.')).toBeOnTheScreen();
  expect(await find('Nothing yet this week')).toBeOnTheScreen();
  expect(await findLabel('1 new best')).toBeOnTheScreen();
});

/** How many drawn shapes are painted in `colour` (react-native-svg hands the native side
 * colours as ARGB numbers: `{"type":0,"payload":…}`). */
function painted(colour: string): number {
  const argb = (0xff000000 | parseInt(colour.slice(1), 16)) >>> 0;
  const json = JSON.stringify(screen.toJSON());
  return json.split(`"payload":${argb}}`).length - 1 + json.split(`"payload":${argb | 0}}`).length - 1;
}

it('Home: tap the buddy for the wardrobe; a Pro colour can be tried on, not saved (ADR 0045)', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await findLabel('Mr. Locked-In, ready to train'));
  expect(await find('Mr. Locked-In’s look')).toBeOnTheScreen();
  expect(painted('#9B7BEA')).toBe(0);

  await fireEvent.press(screen.getByLabelText('Violet headband, Pro'));
  expect(painted('#9B7BEA')).toBeGreaterThan(0); // the preview wears it at once
  expect(screen.getByText('This look comes with Lock In Pro.')).toBeOnTheScreen();
  expect(screen.queryByText('Wear this')).toBeNull();
  expect(screen.getByText('See Lock In Pro ›')).toBeOnTheScreen();

  await fireEvent.press(screen.getByText('Back to the usual look'));
  expect(painted('#9B7BEA')).toBe(0);
  expect(screen.getByRole('button', { name: 'Wear this' })).toBeDisabled(); // nothing changed
  expect(api.dressBuddy).not.toHaveBeenCalled();
});

it('Home: an earned colour is worn for free and the buddy wears it at once', async () => {
  await renderRouter('./src/app'); // 5 kept weeks: Athletic's mint is earned
  await fireEvent.press(await findLabel('Mr. Locked-In, ready to train'));
  await fireEvent.press(await findLabel('Mint headband, Earned'));
  await fireEvent.press(screen.getByText('Wear this'));
  expect(api.dressBuddy.mock.calls[0]?.[0]).toEqual({ band: 'mint', tee: 'orange' });
  await wait(100);
  expect(screen.queryByText('Mr. Locked-In’s look')).toBeNull();
  expect(painted('#2FBF98')).toBeGreaterThan(0); // the world card's buddy
});

it('Home: a colour earned later says when; trying it on offers both ways, plainly', async () => {
  await renderRouter('./src/app');
  await fireEvent.press(await findLabel('Mr. Locked-In, ready to train'));
  await fireEvent.press(await findLabel('Charcoal tee, 12 kept weeks'));
  expect(screen.getByText('Free at 12 kept weeks, or with Lock In Pro.')).toBeOnTheScreen();
  api.getPro.mockResolvedValue({
    pro: false,
    source: null,
    ends_at: null,
    plans: [{ plan: 'yearly', price_usd: 29.99, trial_days: 14 }],
    founding_discount_percent: 50,
  ...NO_STORE,
  } as Awaited<ReturnType<typeof api.getPro>>);
  api.getHistory.mockResolvedValue({ exercises: [] } as unknown as Awaited<ReturnType<typeof api.getHistory>>);
  await fireEvent.press(screen.getByText('See Lock In Pro ›'));
  expect(await find('See how far you’ve come.', 3000)).toBeOnTheScreen();
  expect(api.getPro).toHaveBeenCalled();
});

// --- Settings ------------------------------------------------------------------------------

it('Settings: switch buddy; the stage stays, it comes from kept weeks', async () => {
  await openSettings();
  await fireEvent.press(screen.getByText('Training with'));
  expect(await find('Your progress stays the same: it comes from the weeks you keep.')).toBeOnTheScreen();
  await fireEvent.press(screen.getByText('Ms. Locked-In'));
  expect(api.pickBuddy.mock.calls[0]?.[0]).toBe('her');
  await fireEvent.press(screen.getByText('Done'));
  expect(await find('Ms. Locked-In')).toBeOnTheScreen();
});

it('Settings: the buddy’s look row opens the same wardrobe', async () => {
  api.getBuddy.mockResolvedValue({ ...BUDDY, buddy: 'her', look: { band: 'mint', tee: 'orange' } });
  await openSettings();
  expect(screen.getByText('Mint scrunchie · Orange tee')).toBeOnTheScreen();
  await fireEvent.press(screen.getByText('Buddy’s look'));
  expect(await find('Ms. Locked-In’s look')).toBeOnTheScreen();
  expect(screen.getByText('Scrunchie')).toBeOnTheScreen();
});

it('Settings: no buddy row while the buddy is switched off', async () => {
  api.getBuddy.mockResolvedValue({ ...BUDDY, enabled: false });
  await openSettings();
  expect(screen.queryByText('Training with')).toBeNull();
});

it('Settings: the beep and vibration switches are this phone’s, and stay switched', async () => {
  await openSettings();

  await fireEvent(screen.getByLabelText('Rest beep'), 'valueChange', false);
  expect(getFeel()).toEqual({ beep: false, vibration: true });
  await fireEvent(screen.getByLabelText('Vibration'), 'valueChange', false);

  expect(JSON.parse(storedItem(FEEL_KEY) ?? '{}')).toEqual({ beep: false, vibration: false });
  forgetFeel(); // the app opened again: read back from the phone
  expect(getFeel()).toEqual({ beep: false, vibration: false });
  expect(api.updateMe).not.toHaveBeenCalled(); // nothing sent to the account
});

it('Settings: "Share usage data" off is saved on the account', async () => {
  await openSettings();

  await fireEvent(screen.getByLabelText('Share usage data'), 'valueChange', false);
  await wait(100);

  expect(api.updateMe).toHaveBeenCalledWith({ share_usage_data: false });
  expect(screen.getByLabelText('Share usage data')).toHaveProp('value', false);
});

it('Settings: the name is optional and tidied', async () => {
  await openSettings();
  await tap('Your name');
  await fireEvent.changeText(await findLabel('Your name'), '  Shawaiz ');
  await tap('Save');
  await wait(100);

  expect(api.saveDisplayName).toHaveBeenCalledWith('Shawaiz');
});

it('Settings: "Download my data" writes one file and offers it to the share sheet', async () => {
  await openSettings();
  await tap('Download my data');
  await wait(100);

  expect(api.exportMyData).toHaveBeenCalledTimes(1);
  expect(JSON.parse(written.get('file:///cache/lock-in-mode-data.json') ?? '{}')).toEqual({
    account: { id: 'u1' },
  });
  expect(shared).toEqual([
    {
      uri: 'file:///cache/lock-in-mode-data.json',
      options: expect.objectContaining({ mimeType: 'application/json' }),
    },
  ]);
});

it('Settings: a phone that can’t share files says so instead of failing quietly', async () => {
  resetFiles(false);
  await openSettings();
  await tap('Download my data');

  expect(await find('This phone can’t share files. Try again on another phone.')).toBeOnTheScreen();
  expect(shared).toEqual([]);
});

it('Settings: a 4th download in an hour says to wait', async () => {
  api.exportMyData.mockRejectedValue(
    new ApiError(429, 'rate_limited'),
  );
  await openSettings();
  await tap('Download my data');

  expect(await find('That’s 3 downloads this hour. Try again in a little while.')).toBeOnTheScreen();
  expect(shared).toEqual([]);
});

it('Settings: deleting asks first, sends the optional reason, then starts a fresh guest', async () => {
  await openSettings();
  await tap('Delete account');

  expect(await find('Delete your account?')).toBeOnTheScreen();
  expect(api.deleteAccount).not.toHaveBeenCalled(); // asks first
  await tap('No time');

  // The server erased it: this phone starts again as a brand-new guest.
  jest.mocked(auth.ensureSignedIn).mockResolvedValue(true);
  api.getProfileOrNull.mockResolvedValue(null);
  await tap('Delete for good');

  expect(await find('What’s your goal?')).toBeOnTheScreen();
  expect(api.deleteAccount.mock.calls[0]?.[0]).toBe('no_time');
  expect(auth.forget).toHaveBeenCalled();
});

it('Settings: "Keep my account" closes without deleting', async () => {
  await openSettings();
  await tap('Delete account');
  await tap(await find('Keep my account'));
  await wait(100);

  expect(api.deleteAccount).not.toHaveBeenCalled();
  expect(screen.getByText('Sound and feel')).toBeOnTheScreen();
});

// --- all time (ADR 0053) ---------------------------------------------------------------------

it('Home: the all-time row counts workouts, sets and weeks, and opens Your workouts', async () => {
  api.getTotals.mockResolvedValue({ workouts: 23, sets: 1412, weeks_kept: 9 });
  await renderRouter('./src/app');

  const row = await findLabel('All time: 23 workouts, 1,412 sets, 9 weeks kept');
  expect(screen.getByText('1,412')).toBeOnTheScreen();
  await fireEvent.press(row);
  await wait(300);
  expect(screen).toHavePathname('/my-workouts');
});

it('Home: no row of zeros before the first workout', async () => {
  api.getTotals.mockResolvedValue({ workouts: 0, sets: 0, weeks_kept: 0 });
  await renderRouter('./src/app');
  await findLabel('9 new bests');
  expect(screen.queryByText('All time')).toBeNull();
});
