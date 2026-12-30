import type { EditChoice, EditTrains } from '@/api/endpoints';
import { row, timed, workout } from '@/test/fixtures';

import {
  add,
  canChangeSets,
  canMove,
  canRemove,
  type Draft,
  draftOf,
  found,
  MOST_EXERCISES,
  MOST_SETS,
  move,
  musclesOf,
  remove,
  replace,
  same,
  step,
  toItems,
} from './draft';

const choice = (id: string, over: Partial<EditChoice> = {}): EditChoice => ({
  exercise: { id, slug: id, name: id, difficulty: 2 },
  muscle: 'chest',
  heads: [],
  movement: 'chest_fly',
  is_timed: false,
  hard: false,
  cautions: [],
  sets: 2,
  reps_min: 10,
  reps_max: 15,
  seconds: null,
  rest_seconds: 60,
  ...over,
});
const three = draftOf(
  workout({ main: [row('a', 'Bench', { sets: 3, reps_min: 8, reps_max: 12, rest_seconds: 90 }), row('b', 'Row'), timed('c', 'Plank', { seconds: 30 })] }),
);
const full = draftOf(
  workout({ main: [row('t', 'Track', { skill_track: 'pull_up' }), row('x', 'Test', { is_test: true }), row('a', 'Bench'), row('f', 'Last', { is_burnout: true })] }),
);
const order = (draft: Draft) => draft.map((l) => l.key).join(' ');
const line = (draft: Draft, key: string) => draft.find((l) => l.key === key)!;

it('starts as the workout and goes back to the API the same way', () => {
  expect(toItems(three)[0]).toEqual({
    planned_exercise_id: 'a',
    exercise_id: line(three, 'a').exerciseId,
    sets: 3,
    reps_min: 8,
    reps_max: 12,
    seconds: null,
    rest_seconds: 90,
  });
  expect(three.map((l) => l.isTimed)).toEqual([false, false, true]);
  expect(full.map((l) => l.locked)).toEqual(['track', 'test', null, 'finisher']);
});

it('moves one place at a time, never past a skill track or a finisher', () => {
  expect(order(move(three, 'a', 1))).toBe('b a c');
  expect(order(move(three, 'c', -1))).toBe('a c b');
  expect(move(three, 'a', -1)).toBe(three);
  expect(move(three, 'c', 1)).toBe(three);
  expect(order(move(full, 'x', 1))).toBe('t a x f');
  for (const [key, by] of [['x', -1], ['a', 1], ['t', 1], ['f', -1]] as const) expect(canMove(full, key, by)).toBe(false);
  expect(canMove(full, 'nope', 1)).toBe(false);
});

it('takes one out, but not a locked one and not the last', () => {
  expect(order(remove(three, 'b'))).toBe('a c');
  expect(order(remove(full, 'x'))).toBe('t x a f');
  const last = remove(remove(three, 'a'), 'b');
  expect(canRemove(last, last[0]!)).toBe(false);
  expect(order(remove(last, 'c'))).toBe('c');
});

it('adds before the finisher, up to the most a workout holds', () => {
  const more = add(full, choice('fly'), false);
  expect(order(more)).toBe('t x a new-fly f');
  expect(line(more, 'new-fly')).toMatchObject({ rowId: null, sets: 2, repsMin: 10, repsMax: 15, rest: 60, locked: null });
  expect(order(add(three, choice('fly'), false))).toBe('a b c new-fly');
  let many: Draft = three;
  for (let i = 0; i < 20; i++) many = add(many, choice(`x${i}`), false);
  expect(many).toHaveLength(MOST_EXERCISES);
});

it('another exercise takes the place with the plan’s numbers; the rest stays', () => {
  const fly = line(replace(three, 'a', choice('fly'), false), 'a');
  expect(fly).toMatchObject({ key: 'a', rowId: 'a', exerciseId: 'fly', sets: 2, repsMin: 10, repsMax: 15, rest: 90 });
  const plank = choice('hold', { is_timed: true, reps_min: null, reps_max: null, seconds: 40 });
  expect(line(replace(three, 'a', plank, false), 'a')).toMatchObject({ isTimed: true, repsMin: null, seconds: 40 });
  expect(same(replace(full, 'x', choice('fly'), false), full)).toBe(true);
});

it('steps the numbers inside their limits', () => {
  expect(line(step(three, 'a', 'sets', 1, false), 'a').sets).toBe(4);
  let low = three;
  for (let i = 0; i < 12; i++) low = step(low, 'a', 'sets', -1, false);
  expect(line(low, 'a').sets).toBe(1);
  let high = three;
  for (let i = 0; i < 12; i++) high = step(high, 'a', 'sets', 1, false);
  expect(line(high, 'a').sets).toBe(MOST_SETS);
  expect(line(step(three, 'a', 'rest', 1, false), 'a').rest).toBe(105);
  expect(line(step(three, 'c', 'seconds', -1, false), 'c').seconds).toBe(25);
  let none = three;
  for (let i = 0; i < 9; i++) none = step(step(none, 'a', 'rest', -1, false), 'c', 'seconds', -1, false);
  expect([line(none, 'a').rest, line(none, 'c').seconds]).toEqual([0, 5]);
  expect(step(full, 'x', 'sets', 1, false)).toBe(full);
  expect(line(step(three, 'a', 'sets', 1, false), 'b')).toBe(line(three, 'b'));
});

it('one end of the reps takes the other with it', () => {
  let up = three;
  for (let i = 0; i < 6; i++) up = step(up, 'a', 'repsMin', 1, false);
  expect(line(up, 'a')).toMatchObject({ repsMin: 14, repsMax: 14 });
  let down = three;
  for (let i = 0; i < 6; i++) down = step(down, 'a', 'repsMax', -1, false);
  expect(line(down, 'a')).toMatchObject({ repsMin: 6, repsMax: 6 });
  for (let i = 0; i < 9; i++) down = step(down, 'a', 'repsMin', -1, false);
  expect(line(down, 'a').repsMin).toBe(1);
});

it('a circuit has one number of rounds', () => {
  const more = step(three, 'b', 'sets', 1, true);
  expect(new Set(more.map((l) => l.sets)).size).toBe(1);
  expect(line(add(three, choice('fly', { sets: 9 }), true), 'new-fly').sets).toBe(3);
  expect(line(replace(three, 'a', choice('fly', { sets: 9 }), true), 'a').sets).toBe(3);
  // With a locked exercise in it the rounds are the plan's.
  expect(step(full, 'a', 'sets', 1, true)).toBe(full);
  expect([canChangeSets(full, true), canChangeSets(full, false), canChangeSets(three, true)]).toEqual([false, true, true]);
});

describe('the picker', () => {
  const named = (id: string, name: string, over: Partial<EditChoice> = {}) =>
    choice(id, { exercise: { id, slug: id, name, difficulty: 1 }, ...over });
  const bench: EditTrains = { exercise_id: 'bench', muscle: 'chest', heads: ['chest_mid', 'triceps_long'], movement: 'horizontal_push' };
  const curls: EditTrains = { exercise_id: 'curls', muscle: 'biceps', heads: ['biceps_long'], movement: 'biceps' };
  // Best first, as the server sends them.
  const choices = [
    named('squat', 'Barbell squat', { muscle: 'quads', movement: 'squat' }),
    named('curl', 'Dumbbell curl', { muscle: 'biceps', movement: 'biceps', heads: ['biceps_long'] }),
    named('bench', 'Bench press', { movement: 'horizontal_push', heads: ['chest_mid', 'triceps_long'] }),
    named('fly', 'Cable fly', { heads: ['chest_mid'] }),
    named('incline', 'Incline press', { movement: 'horizontal_push', heads: ['chest_upper'] }),
    named('many', 'Push-up plus', { movement: 'horizontal_push', heads: ['chest_mid', 'triceps_long', 'delt_front'] }),
    named('press', 'Dumbbell press', { movement: 'horizontal_push', heads: ['chest_mid', 'triceps_long'] }),
    named('dip', 'Chest dip', { movement: 'horizontal_push', heads: ['chest_mid', 'triceps_long'], cautions: ['shoulders'] }),
    named('hard', 'Archer push-up', { movement: 'horizontal_push', heads: ['chest_mid', 'triceps_long'], hard: true }),
    named('odd', 'Odd press', { muscle: null }),
  ];
  const used = new Set(['bench']);
  const ids = (want: Partial<Parameters<typeof found>[2]>) =>
    found(choices, used, { muscle: null, search: '', instead: null, today: ['chest', 'biceps'], ...want }).map((c) => c.exercise.id);

  it('has this workout’s muscles first, and says which are today’s', () => {
    expect(musclesOf(choices, [curls, bench])).toEqual({ today: ['biceps', 'chest'], others: ['quads'] });
    expect(musclesOf(choices, [])).toEqual({ today: [], others: ['quads', 'biceps', 'chest'] });
    // Nothing to offer for it (their kit): not a dead end at the start of the row.
    expect(musclesOf([choices[0]!], [bench]).today).toEqual([]);
  });

  it('in a place: the same movement and muscle parts first, sore or hard ones after', () => {
    expect(ids({ muscle: 'chest', instead: bench })).toEqual(['press', 'many', 'incline', 'fly', 'hard', 'dip']);
  });

  it('adding: one muscle, as the server ordered it', () => {
    expect(ids({ muscle: 'chest' })).toEqual(['fly', 'incline', 'many', 'press', 'hard', 'dip']);
    expect(ids({ muscle: 'quads' })).toEqual(['squat']);
  });

  it('a search looks everywhere, the same muscle still first, never what is in it', () => {
    expect(ids({ muscle: 'quads', search: 'BELL ' })).toEqual(['curl', 'press', 'squat']);
    expect(ids({ muscle: 'chest', search: 'dumb', instead: bench })).toEqual(['press', 'curl']);
    expect(ids({ search: 'press' })).not.toContain('bench');
    expect(ids({ search: 'press odd' })).toEqual(['odd']);
    expect(ids({ muscle: 'quads', search: '  ' })).toEqual(['squat']);
  });
});
