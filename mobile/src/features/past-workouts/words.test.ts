import { bestText, fieldsOf, pastDay, pastLine, pastNumbers, setText } from './words';

const NOW = new Date(2026, 11, 28, 12);

it('says the day on the phone’s calendar, and the year only when it’s another one', () => {
  expect(pastDay(new Date(2026, 11, 7, 18).toISOString(), NOW)).toBe('Mon 7 Dec');
  expect(pastDay(new Date(2025, 11, 7, 18).toISOString(), NOW)).toBe('Sun 7 Dec 2025');
});

it('gives the workout’s numbers, leaving out what means nothing', () => {
  expect(pastLine({ minutes: 48, sets: 16, volume_kg: 4250.5 })).toBe('48 min · 16 sets · 4,251 kg lifted');
  expect(pastNumbers({ minutes: null, sets: 1, volume_kg: 0 })).toEqual([['1', 'set']]);
});

it('writes a set the way people do', () => {
  expect(setText({ reps: 8, weight_kg: 42.5, seconds: null })).toBe('42.5 kg × 8');
  expect(setText({ reps: 12, weight_kg: null, seconds: null })).toBe('12 reps');
  expect(setText({ reps: 1, weight_kg: null, seconds: null })).toBe('1 rep');
  expect(setText({ reps: null, weight_kg: null, seconds: 45 })).toBe('45 s');
  expect(setText({ reps: null, weight_kg: 10, seconds: 45 })).toBe('10 kg × 45 s');
});

it('says what a best was, and what it was before', () => {
  const exercise = { id: 'x', slug: 'x', name: 'Push-up', difficulty: 2 };
  expect(bestText({ exercise, kind: 'reps', value: 14, previous: 12 })).toBe('Push-up: 14 reps (was 12 reps)');
});

it('offers the numbers a set has, and kg for a move done with weights', () => {
  const set = { set_number: 1, reps: 8, weight_kg: null, seconds: null };
  expect(fieldsOf({ weighted: true }, set)).toEqual({ reps: true, weight: true, seconds: false });
  expect(fieldsOf({ weighted: false }, set)).toEqual({ reps: true, weight: false, seconds: false });
  expect(fieldsOf({ weighted: false }, { ...set, reps: null, weight_kg: 5, seconds: 30 })).toEqual({
    reps: false,
    weight: true,
    seconds: true,
  });
});
