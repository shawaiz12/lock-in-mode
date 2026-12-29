import type { BlockTrend } from '@/api/endpoints';

import { barHeights, dots, linePath } from './chart';
import { bestLine, blockLine, blockTitle, changeLine, gainOf, isBetter, sinceFirstLine, valueText, workoutsLine } from './words';

it('values in their own unit', () => {
  expect(valueText(42.5, 'weight')).toBe('42.5 kg');
  expect(valueText(40, 'weight')).toBe('40 kg');
  expect(valueText(1, 'reps')).toBe('1 rep');
  expect(valueText(14, 'reps')).toBe('14 reps');
  expect(valueText(45, 'seconds')).toBe('45 s');
  expect(valueText(90, 'seconds')).toBe('1 min 30 s');
});

it('first → best, or just the best while it hasn’t grown yet', () => {
  expect(changeLine({ first: 8, best: 14, measure: 'reps' })).toBe('8 → 14 reps');
  expect(changeLine({ first: 40, best: 42.5, measure: 'weight' })).toBe('40 → 42.5 kg');
  expect(changeLine({ first: 45, best: 75, measure: 'seconds' })).toBe('45 s → 1 min 15 s');
  expect(changeLine({ first: 12, best: 12, measure: 'reps' })).toBe('Best 12 reps');
  expect(workoutsLine(1)).toBe('1 workout');
  expect(workoutsLine(4)).toBe('4 workouts');
});

it('a best as the finish screen said it, and the gain since the first workout', () => {
  expect(bestLine({ at: '2026-12-01T10:00:00Z', kind: 'reps', value: 14, previous: 12 })).toBe('14 reps (was 12 reps)');
  expect(bestLine({ at: '2026-12-01T10:00:00Z', kind: 'weight', value: 45, previous: 42.5 })).toBe('45 kg (was 42.5 kg)');
  const point = (value: number) => ({ finished_at: '2026-12-01T10:00:00Z', value, sets: 3, volume: 0 });
  expect(sinceFirstLine({ measure: 'reps', points: [point(8), point(12), point(11)] })).toBe('Since your first workout: +4 reps');
  expect(sinceFirstLine({ measure: 'reps', points: [point(8)] })).toBeNull();
  expect(sinceFirstLine({ measure: 'reps', points: [point(8), point(7)] })).toBeNull();
});

it('help on an assisted machine: less of it is better (ADR 0058)', () => {
  expect(isBetter(35, 40, 'help')).toBe(true);
  expect(isBetter(40, 40, 'help')).toBe(false);
  expect(isBetter(45, 40, 'weight')).toBe(true);
  expect(valueText(37.5, 'help')).toBe('37.5 kg help');
  expect(valueText(0, 'help')).toBe('no help');
  expect(changeLine({ first: 40, best: 25, measure: 'help' })).toBe('40 → 25 kg help');
  expect(changeLine({ first: 40, best: 40, measure: 'help' })).toBe('Best 40 kg help');
  expect(gainOf({ first: 40, best: 30, measure: 'help' })).toBe(0.25);
  expect(gainOf({ first: 40, best: 50, measure: 'weight' })).toBe(0.25);
  const point = (value: number) => ({ finished_at: '2026-12-01T10:00:00Z', value, sets: 3, volume: 0 });
  expect(sinceFirstLine({ measure: 'help', points: [point(40), point(25), point(30)] })).toBe('Since your first workout: 15 kg less help');
  expect(sinceFirstLine({ measure: 'help', points: [point(40), point(45)] })).toBeNull();
});

it('a block in one line', () => {
  const block: BlockTrend = {
    block: 2,
    started_at: '2026-11-01T10:00:00Z',
    current: true,
    workouts_planned: 12,
    workouts: 4,
    sets: 31,
    reps: 300,
    volume_kg: 2080,
    hold_seconds: 0,
    bests: 2,
  };
  expect(blockTitle(block)).toBe('Block 2 · now');
  expect(blockLine(block)).toBe('4 of 12 workouts · 31 sets · 2,080 kg moved · 2 new bests');
  expect(blockLine({ ...block, volume_kg: 0, bests: 1 })).toBe('4 of 12 workouts · 31 sets · 1 new best');
  expect(blockTitle({ ...block, current: false })).toBe('Block 2');
});

it('the graph: oldest left, best at the top, a flat line in the middle', () => {
  const box = { width: 220, height: 120, pad: 10 };
  expect(dots([8, 11, 14], box)).toEqual([
    { x: 10, y: 110, value: 8 },
    { x: 110, y: 60, value: 11 },
    { x: 210, y: 10, value: 14 },
  ]);
  expect(dots([40, 30], box, true).map((d) => d.y)).toEqual([110, 10]); // less help climbs
  expect(dots([12, 12], box).map((d) => d.y)).toEqual([60, 60]);
  expect(dots([12], box)).toEqual([{ x: 110, y: 60, value: 12 }]);
  expect(dots([], box)).toEqual([]);
  expect(linePath(dots([8, 14], box))).toBe('M10 110 L210 10');
});

it('bars: the biggest block fills the height', () => {
  expect(barHeights([10, 20, 5], 100)).toEqual([50, 100, 25]);
  expect(barHeights([0, 0], 100)).toEqual([0, 0]);
});
