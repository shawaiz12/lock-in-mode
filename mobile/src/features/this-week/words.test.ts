import type { ThisWeek } from '@/api/endpoints';

import { optionHint, question, soFar, spacingLine, startWith, streakNote, tileLink, weekLabel } from './words';

type Option = ThisWeek['choices'][number]['options'][number];

const option = (split: Option['split'], ...sessions: [string, number][]): Option => ({
  split,
  sessions: sessions.map(([title, minutes]) => ({ title, minutes })),
});
const PPL = option('push_pull_legs', ['Push', 57], ['Pull', 58], ['Legs', 60]);

const WEEK: ThisWeek = {
  week_start: '2026-12-28',
  next_week: false,
  done: 0,
  planned: 5,
  usual: 5,
  split: null,
  can_undo: false,
  choices: [1, 2, 3].map((workouts) => ({ workouts, options: [PPL] })),
};

test('Home says when a week was changed, and only on that week', () => {
  const fitted = { week: 2, workouts: 3, split: 'push_pull_legs' as const };
  expect(tileLink(null)).toBe('Change it ›');
  expect(tileLink(undefined)).toBe('Change it ›'); // a plan saved by an older app
  expect(tileLink(fitted)).toBe('Changed ›');
  expect(weekLabel(1, fitted)).toBe('Week 1');
  expect(weekLabel(2, fitted)).toBe('Week 2 · changed for this week');
  expect(weekLabel(2, undefined)).toBe('Week 2');
});

test('the question fits where they are in the week', () => {
  expect([question(WEEK), soFar(WEEK)]).toEqual(['How many workouts this week?', null]);
  const two = { ...WEEK, done: 2 };
  expect([question(two), soFar(two)]).toEqual(['How many more this week?', '2 workouts done so far.']);
  const full = { ...WEEK, next_week: true };
  expect(question(full)).toBe('How many workouts next week?');
  expect(soFar(full)).toMatch(/next one/);
});

test('an unchanged week starts empty; a changed one shows what is left of it', () => {
  expect(startWith(WEEK)).toBeNull();
  expect(startWith({ ...WEEK, split: 'push_pull_legs', planned: 3, done: 1 })).toBe(2);
  // All done, or fewer days left than planned: nothing to show first.
  expect(startWith({ ...WEEK, split: 'push_pull_legs', planned: 3, done: 3 })).toBeNull();
  expect(startWith({ ...WEEK, split: 'full_body', planned: 6, done: 1 })).toBeNull();
});

test('an option in one line, with its time', () => {
  expect(optionHint(PPL)).toBe('Push · Pull · Legs · about 60 min each');
  expect(optionHint(option('full_body', ['Full body A', 41]))).toBe('Full body A · about 41 min');
  expect(optionHint(option('strength_and_cardio', ['Full body A', 45], ['Easy walk', 20]))).toBe(
    'Full body A · Easy walk · 20–45 min',
  );
});

test('days in a row: only where it is safe', () => {
  const day = (title: string): [string, number] => [title, 50];
  expect(spacingLine(PPL)).toMatch(/days in a row/);
  expect(spacingLine(option('upper_lower', day('Upper'), day('Lower')))).toMatch(/days in a row/);
  expect(spacingLine(option('whats_left', day('Legs'), day('Back and biceps')))).toMatch(/days in a row/);
  expect(spacingLine(option('full_body', day('A'), day('B')))).toMatch(/rest day/);
  expect(spacingLine(option('full_body', day('A')))).toBeNull();
  // Upper/lower four times, push pull legs twice: the plan's usual spacing, nothing to add.
  expect(spacingLine(option('upper_lower', day('U'), day('L'), day('U'), day('L')))).toBeNull();
});

test('one workout alone says what it means for the streak', () => {
  expect(streakNote(WEEK, 1)).toMatch(/from 2/);
  expect(streakNote(WEEK, 2)).toBeNull();
  expect(streakNote({ ...WEEK, done: 1 }, 1)).toBeNull();
});
