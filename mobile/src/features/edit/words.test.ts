import { row, timed, workout } from '@/test/fixtures';

import { draftOf } from './draft';
import { canChangeFormat, choiceNote, everyDay, lineText, numbersLine, undoAsk, undoTitle } from './words';

const line = (r: ReturnType<typeof row>) => draftOf(workout({ main: [r] }))[0]!;

it('says the numbers the way people do', () => {
  const bench = line(row('a', 'Bench', { sets: 3, reps_min: 8, reps_max: 12, rest_seconds: 90 }));
  expect(lineText(bench, false)).toBe('3 sets · 8–12 reps · rest 1 min 30 s');
  expect(numbersLine({ ...bench, sets: 1, repsMin: 5, repsMax: 5 }, false)).toBe('1 set · 5 reps');
  expect(numbersLine({ ...bench, repsMin: 1, repsMax: 1 }, true)).toBe('3 rounds · 1 rep');
  expect(numbersLine(line(timed('b', 'Plank', { sets: 2, seconds: 40 })), false)).toBe('2 sets · 40 s');
  expect(numbersLine({ ...bench, repsMin: null, repsMax: null }, false)).toBe('3 sets');
  expect(lineText(line(row('t', 'Pull-up', { is_test: true })), false)).toMatch(/^Your strength test/);
});

it('warns about sore areas first, then the level', () => {
  expect(choiceNote({ cautions: [], hard: false })).toBeNull();
  expect(choiceNote({ cautions: ['knees'], hard: true })).toBe('Can bother sore knees · Hard for your level');
});

it('names the day and the way back', () => {
  const day = { day: 'Upper body A' };
  expect(everyDay(day)).toBe('Every Upper body A day');
  expect(undoTitle({ ...day, edited: true, kept: true })).toBe('Undo my changes');
  expect(undoTitle({ ...day, edited: false, kept: true })).toBe('Back to the app’s Upper body A day');
  expect(undoTitle({ ...day, edited: false, kept: false })).toBeNull();
  expect(undoAsk({ ...day, edited: true })).toMatch(/^This workout/);
  expect(undoAsk({ ...day, edited: false })).toMatch(/in every week\.$/);
});

it('knows what runs on a timer', () => {
  expect(['straight_sets', 'supersets', 'circuit'].every(canChangeFormat)).toBe(true);
  expect(['intervals', 'continuous', 'flow'].some(canChangeFormat)).toBe(false);
});
