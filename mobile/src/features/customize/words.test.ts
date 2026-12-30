import type { Customizing } from '@/api/endpoints';

import { dayName, editLine, localDay, rightTo, tagFor, USED } from './words';

const free = (workout_ids: string[] = []): Customizing => ({ pro: false, workout_ids, next_on: '2027-02-01' });

it('who may change this workout', () => {
  expect(rightTo(undefined, 'w1', '2027-01-10')).toBe('unknown');
  expect(rightTo({ ...free(['w9']), pro: true }, 'w1', '2027-01-10')).toBe('pro');
  expect(rightTo(free(), 'w1', '2027-01-10')).toBe('left');
  expect(rightTo(free(['w1']), 'w1', '2027-01-31')).toBe('mine');
  expect(rightTo(free(['w9']), 'w1', '2027-01-31')).toBe('used');
});

it('a new month begins on the phone too, without signal', () => {
  expect(rightTo(free(['w9']), 'w1', '2027-02-01')).toBe('left');
  expect(rightTo(free(['w9']), 'w1', '2027-10-01')).toBe('left');
});

it('says the day like people do, from the phone’s own calendar', () => {
  expect(dayName('2027-02-01')).toBe('1 February');
  expect(dayName('2027-12-01')).toBe('1 December');
  expect(localDay(new Date(2027, 0, 3, 23, 59))).toBe('2027-01-03');
  expect(USED.next('2027-02-01')).toMatch(/^Your next free change is on 1 February\./);
});

it('a tag only where there is something to know', () => {
  expect((['pro', 'mine', 'unknown', 'left', 'used'] as const).map(tagFor)).toEqual([undefined, undefined, undefined, '1 free', 'Pro']);
  expect(editLine('pro')).toBeNull();
  expect(editLine('left')).toMatch(/Undo it before you start/);
  expect(editLine('mine')).toMatch(/as often as you like/);
});
