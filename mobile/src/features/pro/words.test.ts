import type { ExerciseProgress, Pro } from '@/api/endpoints';

import {
  FEATURES,
  launchDetail,
  money,
  outcomeLine,
  passLine,
  perMonthLine,
  placementFrom,
  priceLine,
  saveLine,
  trialSteps,
} from './words';

const YEARLY = { plan: 'yearly', price_usd: 29.99, trial_days: 14 } as const;
const MONTHLY = { plan: 'monthly', price_usd: 4.99, trial_days: 0 } as const;

function lift(name: string, first: number, best: number, measure: ExerciseProgress['measure'] = 'reps'): ExerciseProgress {
  return {
    exercise: { id: name, slug: name, name, difficulty: 2 },
    measure,
    first,
    best,
    workouts: 3,
    last_trained_at: '2026-12-01T10:00:00Z',
  };
}

it('prices: per period, the yearly per month, a saving that never says more than it is', () => {
  expect(money(29.99)).toBe('$29.99');
  expect(money(5)).toBe('$5.00');
  expect(priceLine(YEARLY)).toBe('$29.99 a year');
  expect(priceLine(MONTHLY)).toBe('$4.99 a month');
  expect(perMonthLine(YEARLY)).toBe('$2.50 a month');
  expect(perMonthLine(MONTHLY)).toBeNull();
  // 29.99 against 12 × 4.99 = 59.88 is 49.9% off: said as 49, never rounded up to 50.
  expect(saveLine([YEARLY, MONTHLY])).toBe('Save 49%');
  expect(saveLine([YEARLY])).toBeNull();
});

it('the trial, step by step: today, the day it charges, how to pay nothing', () => {
  expect(trialSteps(YEARLY)).toEqual([
    ['Today', 'Pro unlocks, free for 14 days.'],
    ['Day 14', 'Your yearly plan starts: $29.99.'],
    ['Before then', 'Cancel any time before day 14 and pay nothing.'],
  ]);
  expect(trialSteps(MONTHLY)[0]).toEqual(['Today', 'Pro unlocks. $4.99 a month.']);
  // No reminder is promised: nothing sends one yet.
  expect(JSON.stringify(trialSteps(YEARLY))).not.toMatch(/remind/i);
});

it('the outcome in their own numbers: the lift that grew most, or nothing yet', () => {
  expect(outcomeLine([])).toBeNull();
  expect(outcomeLine([lift('Plank', 30, 30, 'seconds')])).toBeNull();
  expect(outcomeLine([lift('Goblet squat', 20, 24, 'weight'), lift('Push-up', 8, 14)])).toBe('Push-up: 8 → 14 reps');
});

it('Settings: free, Pro, or Pro until a day', () => {
  expect(passLine({ pro: false, ends_at: null })).toBe('Free');
  expect(passLine({ pro: true, ends_at: null })).toBe('Pro');
  expect(passLine({ pro: true, ends_at: '2027-01-03T12:00:00Z' })).toBe('Pro · until 3 Jan');
});

it('the button’s second line: the founding offer, or when buying opens', () => {
  expect(launchDetail({ founding_discount_percent: 50 } as Pro)).toBe('Founding members get 50% off');
  expect(launchDetail({ founding_discount_percent: 0 } as Pro)).toBe('Buying opens when the app launches');
});

it('what isn’t built yet says so; what is: deeper progress, the wardrobe, focus blocks, freezes', () => {
  expect(FEATURES.filter((f) => f.ready).map((f) => f.title)).toEqual([
    'Every lift over time',
    'Block trends',
    'Buddy wardrobe',
    'Focus blocks',
    'A bigger freeze bank',
    'Your own split',
    'Skill tracks',
    'Your own finishers',
  ]);
  expect(FEATURES.filter((f) => !f.ready).map((f) => f.title)).toEqual([]);
  // No fear or loss in the words (the extra-freezes flag, ADR 0041).
  expect(FEATURES.map((f) => `${f.title} ${f.line}`).join(' ')).not.toMatch(/lose|lost|protect|don’t|never miss/i);
});

it('where the Pro screen was opened from', () => {
  expect(placementFrom('settings')).toBe('settings');
  expect(placementFrom(['first_workout'])).toBe('first_workout');
  expect(placementFrom('somewhere')).toBe('pro_feature');
  expect(placementFrom(undefined)).toBe('pro_feature');
});
