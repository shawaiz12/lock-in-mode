/**
 * Buying Lock In Pro (ADR 0054) through the REAL screens, with Google Play, Google's sign-in
 * and our API faked:
 *
 *   the store's own prices -> Google's sheet -> our server confirms -> Pro
 *   closed / waiting for cash / our server a moment behind -> said plainly, nothing lost
 *   founding members: the 50% in the prices, or claimed with Google
 *   the trial's reminder, Home's card, managing it, and what deleting an account doesn't do
 */
import { notifyManager, onlineManager } from '@tanstack/react-query';
import { act, fireEvent, renderRouter, screen } from 'expo-router/testing-library';
import { Linking } from 'react-native';

import { auth } from '@/api/client';
import type {
  Buddy,
  Me,
  Plan,
  Pro,
  Profile,
  Week,
} from '@/api/endpoints';
import * as endpoints from '@/api/endpoints';
import { ApiError } from '@/api/problem';
import { deviceTimeZone } from '@/state/reminders';
import { MANAGE_URL } from '@/state/store';
import { detail, row, workout, wardrobe, NO_STORE } from '@/test/fixtures';
import { resetStorage, storedItem } from '@/test/kv-store';
import { setConnected } from '@/test/network';
import { google, resetGoogle } from '@/test/google';
import { asked, resetNotifications, scheduled } from '@/test/notifications';
import { resetStore, store, StoreProblem } from '@/test/store';

jest.mock('@/api/client', () => ({
  auth: {
    ensureSignedIn: jest.fn(async () => false),
    signInWithGoogle: jest.fn(async () => false),
    signOut: jest.fn(async () => {}),
    forget: jest.fn(async () => {}),
    onSignedOut: jest.fn(() => () => {}),
  },
  api: {},
}));

// Google's picker, faked (src/test/google.tsx).
jest.mock('@/api/google', () => jest.requireActual('@/test/google'));

// Google Play and RevenueCat, faked (src/test/store.ts).
jest.mock('@/api/store', () => jest.requireActual('@/test/store'));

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
  refreshPro: jest.fn(),
  sayProInterest: jest.fn(),
  getHistory: jest.fn(),
  getExerciseHistory: jest.fn(),
  getBlockTrends: jest.fn(),
  getGoogleClientId: jest.fn(),
  linkGoogle: jest.fn(),
  deleteAccount: jest.fn(),
  getFocus: jest.fn(async () => ({ focus: null, current: null, pro: false, choices: [] })),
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

const inDays = (days: number) => new Date(Date.now() + days * 24 * 60 * 60 * 1000).toISOString();
const OPEN: Pro = { ...FREE, buying_open: true, store_key: 'goog_public' };

function withPlan(rest: Partial<NonNullable<Pro['subscription']>> = {}): Pro {
  const subscription = {
    plan: 'yearly' as const,
    source: 'trial' as const,
    ends_at: inDays(14),
    renews: true,
    payment_failed: false,
    ...rest,
  };
  return { ...OPEN, pro: true, source: subscription.source, ends_at: subscription.ends_at, subscription };
}
const TRIAL = withPlan();
const FOUNDER: Pro = { ...OPEN, founding_member: true, founding_offer: true };
const UNFINISHED = 'lockin.unfinished-purchase';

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

beforeEach(() => {
  jest.clearAllMocks();
  resetStorage();
  resetNotifications();
  resetGoogle();
  resetStore();
  setConnected(true);
  onlineManager.setOnline(true);
  api.getProfileOrNull.mockResolvedValue(PROFILE);
  api.getOrCreatePlan.mockResolvedValue({ plan: PLAN, justCreated: false });
  api.getWorkout.mockResolvedValue(workout({ main: [row('a', 'Push-up', { sets: 1, rest_seconds: 0 })] }));
  api.getOpenSessionOrNull.mockResolvedValue(null);
  api.getExercise.mockImplementation(async (id: string) => detail(id));
  api.getMe.mockResolvedValue(me());
  api.updateMe.mockImplementation(async (changes) => ({ ...me(), ...changes }) as Me);
  api.getWeek.mockResolvedValue(WEEK);
  api.getXp.mockResolvedValue({ total: 320, level: 3, xp_into: 20, xp_needed: 400 });
  api.getBuddy.mockResolvedValue(BUDDY);
  api.getMuscles.mockResolvedValue({ week_start: '2026-11-23', next_workout: null, groups: [] });
  api.getBestsTotal.mockResolvedValue(9);
  api.getPro.mockResolvedValue(OPEN);
  api.getHistory.mockResolvedValue({ pro: false, exercises: [] });
  api.refreshPro.mockResolvedValue(TRIAL);
  jest.spyOn(Linking, 'openURL').mockResolvedValue(undefined);
  api.getGoogleClientId.mockResolvedValue('web.id');
  api.linkGoogle.mockResolvedValue({ ...me(), is_guest: false });
  api.deleteAccount.mockResolvedValue(undefined);
  jest.mocked(auth.signInWithGoogle).mockReset().mockResolvedValue(false);
  jest.mocked(auth.signOut).mockReset().mockResolvedValue(undefined);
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



const TRIAL_BUTTON = 'Lock In: 14 days free';

async function openPro() {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Lock In Pro'));
}

const trialReminders = () => scheduled.filter((n) => n.identifier === 'trial-ends');

// --- buying ---------------------------------------------------------------------------------

it('shows Google Play’s own prices and terms, buys, and our server makes it Pro', async () => {
  await openPro();
  expect(await find(TRIAL_BUTTON)).toBeOnTheScreen();
  expect(store.opened).toEqual([['goog_public', 'u1']]); // a guest can buy: known by a number only
  expect(screen.getByLabelText('Yearly, Rs 1,999 a year, 14 days free')).toBeChecked();
  expect(screen.getByText('Save 44%')).toBeOnTheScreen();
  expect(screen.getByText('Then Rs 1,999 a year')).toBeOnTheScreen();
  expect(screen.getByText('We remind you, so the charge is never a surprise.')).toBeOnTheScreen();
  expect(screen.queryByText(/\$/)).toBeNull(); // no dollars next to the real price
  expect(screen.queryByText('Coming at launch ›')).toBeNull();

  await tap(TRIAL_BUTTON);

  expect(await find('You’re Pro.')).toBeOnTheScreen();
  expect(store.bought).toEqual(['yearly']);
  expect(screen.getByText(/^Your free trial runs until /)).toBeOnTheScreen();
  // The promised reminder: asked for now, set two days before the charge.
  expect(asked.count).toBe(1);
  expect(trialReminders()).toHaveLength(1);
  expect(storedItem(UNFINISHED)).toBeNull();

  await tap('Manage subscription ›');
  expect(Linking.openURL).toHaveBeenCalledWith(MANAGE_URL);
});

it('monthly: no trial promised, and no reminder needed', async () => {
  api.refreshPro.mockResolvedValue(withPlan({ plan: 'monthly', source: 'store', ends_at: inDays(30) }));
  await openPro();
  await find(TRIAL_BUTTON);
  await tap(screen.getByLabelText('Monthly, Rs 299 a month'));
  expect(screen.queryByText(/remind you/)).toBeNull();
  await tap('Lock In: get Pro monthly');
  expect(await find('You’re Pro.')).toBeOnTheScreen();
  expect(store.bought).toEqual(['monthly']);
  expect(trialReminders()).toHaveLength(0);
});

it('closing Google’s sheet changes nothing and says nothing', async () => {
  store.result = 'closed';
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  await wait(300);
  expect(screen.getByRole('button', { name: /14 days free/ })).toBeEnabled();
  expect(api.refreshPro).not.toHaveBeenCalled();
  expect(storedItem(UNFINISHED)).toBeNull();
});

it('a payment still on its way is said, and remembered for the next opening', async () => {
  store.result = 'pending';
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  expect(await find(/waiting for your payment/)).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: /14 days free/ })).toBeDisabled();
  expect(storedItem(UNFINISHED)).toContain('u1');
});

it('our server a moment behind: asks again by itself', async () => {
  api.refreshPro.mockResolvedValueOnce(OPEN).mockRejectedValueOnce(new ApiError(503, 'store_unavailable', 'x'));
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  expect(await find('You’re Pro.', 6000)).toBeOnTheScreen();
  expect(api.refreshPro).toHaveBeenCalledTimes(3);
});

it('our server not reachable: the purchase is safe, and no second one can start', async () => {
  api.refreshPro.mockRejectedValue(new ApiError(503, 'store_unavailable', 'Store unavailable'));
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  expect(await find(/Google Play has your purchase/, 12_000)).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: /14 days free/ })).toBeDisabled();
  expect(storedItem(UNFINISHED)).toContain('u1');
});

it('the store’s problem in our words', async () => {
  store.problem = new StoreProblem('Can’t reach Google Play. Check your connection and try again.');
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  expect(await find(/^Can’t reach Google Play/)).toBeOnTheScreen();
  expect(screen.getByRole('button', { name: /14 days free/ })).toBeEnabled();
});

it('the next opening finishes what was left unfinished, once', async () => {
  store.result = 'pending';
  await openPro();
  await tap(await find(TRIAL_BUTTON));
  await find(/waiting for your payment/);

  api.refreshPro.mockResolvedValue(TRIAL);
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  await wait(200);
  expect(store.restored).toBe(1);
  expect(storedItem(UNFINISHED)).toBeNull();
  expect(trialReminders()).toHaveLength(1);
});

it('opening the app never asks the store when nothing is unfinished', async () => {
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  await wait(200);
  expect(store.opened).toEqual([]);
  expect(api.refreshPro).not.toHaveBeenCalled();
});

// --- restoring -----------------------------------------------------------------------------

it('Restore purchases: Pro is back, or a plain "nothing here"', async () => {
  api.refreshPro.mockResolvedValue(OPEN);
  await openPro();
  await tap(await find('Restore purchases'));
  expect(await find('No Lock In Pro on this Google account.', 4000)).toBeOnTheScreen();

  api.refreshPro.mockResolvedValue(withPlan({ source: 'store' }));
  await tap('Restore purchases');
  expect(await find('You’re Pro.')).toBeOnTheScreen();
  expect(store.restored).toBe(2);
});

it('switching to an existing Google account brings the subscription along', async () => {
  api.getPro.mockResolvedValue(TRIAL);
  api.linkGoogle.mockRejectedValue(new ApiError(409, 'provider_account_in_use', 'x'));
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Sign in with Google'));
  expect(await find('Your Lock In Pro subscription comes with you.')).toBeOnTheScreen();

  api.getMe.mockResolvedValue({ ...me(), id: 'u2', is_guest: false });
  api.getPro.mockResolvedValue(OPEN);
  await tap('Switch to that account');
  await wait(500);
  expect(store.opened.at(-1)).toEqual(['goog_public', 'u2']);
  expect(store.restored).toBe(1);
  expect(api.refreshPro).toHaveBeenCalled();
});

// --- where it isn't sold ---------------------------------------------------------------------

it('buying open, but not in this app: says where, sells nothing', async () => {
  store.here = false;
  await openPro();
  expect(await find(/^Pro is sold in the Android app/)).toBeOnTheScreen();
  expect(screen.queryByText('Restore purchases')).toBeNull();
  expect(screen.queryByText('Coming at launch ›')).toBeNull();
  expect(screen.getByText('Not now')).toBeOnTheScreen();
  expect(store.opened).toEqual([]);
});

it('buying closed: nothing is asked of the store, not even here', async () => {
  api.getPro.mockResolvedValue(FREE);
  await openPro();
  expect(await find('Coming at launch ›')).toBeOnTheScreen();
  expect(store.opened).toEqual([]);
});

// --- founding members ------------------------------------------------------------------------

it('a founding member sees their own price, what comes after it, and the badge', async () => {
  api.getPro.mockResolvedValue(FOUNDER);
  await openPro();
  expect(await find('Your 50% off the first year is in the prices below.')).toBeOnTheScreen();
  expect(screen.getByLabelText('Yearly, Rs 999 the first year, then Rs 1,999 a year, 14 days free')).toBeChecked();
  expect(screen.getByLabelText(/^Monthly, Rs 149 a month for 12 months/)).toBeOnTheScreen();
  expect(screen.getAllByText('Founding member').length).toBeGreaterThan(0);
  expect(screen.queryByText('Joined the waitlist?')).toBeNull();
});

it('once used, the badge stays and the offer is gone', async () => {
  api.getPro.mockResolvedValue({ ...FOUNDER, founding_offer: false });
  await openPro();
  expect(await find('Then Rs 1,999 a year')).toBeOnTheScreen();
  expect(screen.queryByText(/in the prices below/)).toBeNull();
  expect(screen.getAllByText('Founding member').length).toBeGreaterThan(0);
});

it('a guest claims it with Google, also before buying opens', async () => {
  api.getPro.mockResolvedValue(FREE);
  await openPro();
  expect(await find('Joined the waitlist?')).toBeOnTheScreen();
  api.getPro.mockResolvedValue({ ...FREE, founding_member: true, founding_offer: true });
  await tap(await find('Sign in with Google'));
  expect(await find('Your 50% off the first year is saved for the day buying opens.')).toBeOnTheScreen();
  expect(screen.queryByText('Joined the waitlist?')).toBeNull();
});

it('an email that isn’t on the waitlist: a way to write to us, with the account number', async () => {
  api.getMe.mockResolvedValue({ ...me(), is_guest: false });
  await openPro();
  await tap(await find('Sign in with Google'));
  expect(await find(/isn’t on the waitlist/)).toBeOnTheScreen();
  await tap('Write to us ›');
  expect(Linking.openURL).toHaveBeenCalledWith(expect.stringMatching(/^mailto:.*u1/));
});

it('no Google here: no claim card that can’t work', async () => {
  google.here = false;
  await openPro();
  await find(TRIAL_BUTTON);
  expect(screen.queryByText('Joined the waitlist?')).toBeNull();
});

// --- having it ------------------------------------------------------------------------------

it('Home warns before the first charge; a training reminder change keeps the trial’s', async () => {
  resetNotifications({ granted: true });
  api.getPro.mockResolvedValue(withPlan({ ends_at: inDays(2.9) }));
  api.getMe.mockResolvedValue({ ...me(), reminder: { at: '18:00', days: [0, 2] } });
  await renderRouter('./src/app');
  expect(await find(/^Free trial until /)).toBeOnTheScreen();
  await wait(200);
  expect(trialReminders()).toHaveLength(1);
  expect(scheduled).toHaveLength(3);
  await tap('Manage subscription ›');
  expect(Linking.openURL).toHaveBeenCalledWith(MANAGE_URL);
});

it('cancelled in Google Play: the reminder goes, and no card', async () => {
  api.getPro.mockResolvedValue(TRIAL);
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  await wait(200);
  expect(trialReminders()).toHaveLength(1);
  api.getPro.mockResolvedValue(withPlan({ ends_at: inDays(2), renews: false }));
  await renderRouter('./src/app');
  await find('Lock In: workout 1');
  await wait(200);
  expect(trialReminders()).toHaveLength(0);
  expect(screen.queryByText(/^Free trial until /)).toBeNull();
});

it('Settings: manage it, and deleting the account says Google keeps charging', async () => {
  api.getPro.mockResolvedValue({ ...withPlan({ source: 'store', ends_at: inDays(20) }), founding_member: true });
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  expect(await find(/^Pro · renews /)).toBeOnTheScreen();
  expect(screen.getByText('Founding member')).toBeOnTheScreen();
  await tap('Manage subscription');
  expect(Linking.openURL).toHaveBeenLastCalledWith(MANAGE_URL);

  await tap('Delete account');
  expect(await find(/doesn’t cancel Lock In Pro/)).toBeOnTheScreen();
  expect(screen.getByText('Cancel in Google Play first')).toBeOnTheScreen();
});

it('deleting without a subscription doesn’t mention one', async () => {
  await renderRouter('./src/app');
  await tap(await findLabel('Settings'));
  await tap(await find('Delete account'));
  await find('Delete your account?');
  expect(screen.queryByText(/doesn’t cancel/)).toBeNull();
  expect(screen.queryByText('Manage subscription')).toBeNull();
});
