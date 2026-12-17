import type { FocusPicker } from '@/api/endpoints';
import {
  choiceHint,
  FOCUS_INTRO,
  focusName,
  LOCKED_LINE,
  musclesLine,
  nextBlockLink,
  planFocusLine,
  saveTitle,
  settingsValue,
} from '@/features/focus/words';

type Choice = FocusPicker['choices'][number];

const ARMS: Choice = { focus: 'arms', muscles: ['biceps', 'triceps'], extra_sets: 6, fits: true };
const LEGS: Choice = { focus: 'legs', muscles: ['quads', 'hamstrings'], extra_sets: 4, fits: true };
const CHEST: Choice = { focus: 'chest', muscles: ['chest'], extra_sets: 1, fits: false };

it('names, balanced when there is none', () => {
  expect(focusName('glutes')).toBe('Glutes');
  expect(focusName(null)).toBe('Balanced');
  expect(focusName(undefined)).toBe('Balanced');
});

it('the muscles in plain words', () => {
  expect(musclesLine(ARMS)).toBe('Biceps and triceps');
  expect(musclesLine(LEGS)).toBe('Quads and hamstrings');
  expect(musclesLine(CHEST)).toBe('Chest');
});

it('each choice says what it adds to their own plan, and Pro when free', () => {
  expect(choiceHint(ARMS, true)).toBe('+6 sets a week · Biceps and triceps');
  expect(choiceHint(ARMS, false)).toBe('+6 sets a week · Biceps and triceps · Pro');
  expect(choiceHint(CHEST, true)).toBe('+1 set a week · Chest');
});

it('Settings shows the next blocks’ focus, balanced without Pro', () => {
  expect(settingsValue(undefined)).toBeUndefined();
  expect(settingsValue({ focus: 'arms', pro: true })).toBe('Arms');
  expect(settingsValue({ focus: null, pro: true })).toBe('Balanced');
  // Pro ended: the pick is kept, blocks are built balanced, and Settings says so.
  expect(settingsValue({ focus: 'arms', pro: false })).toBe('Balanced');
});

it('Home’s label and the block-complete link', () => {
  expect(planFocusLine('arms')).toBe(' · Arms focus');
  expect(planFocusLine(null)).toBe('');
  expect(nextBlockLink(3, { focus: 'legs', pro: true })).toBe('Block 3’s focus: Legs ›');
  expect(nextBlockLink(3, { focus: 'legs', pro: false })).toBe('Pick a focus for block 3 ›');
  expect(nextBlockLink(2, undefined)).toBe('Pick a focus for block 2 ›');
  expect(saveTitle(4)).toBe('Use it for block 4');
  expect(saveTitle(null)).toBe('Use it for my next block');
});

it('no fear, loss or missing-out words', () => {
  const words = [FOCUS_INTRO, LOCKED_LINE].join(' ');
  expect(words).not.toMatch(/lose|lost|miss|don’t|only today|hurry|left behind/i);
});
