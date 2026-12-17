import { DEMOS } from './frames';
import { demoView, frameAt, isHold, nextStep, sideLine, SWITCH_SIDES } from './play';

const PUSH_UP = [
  { frame: 0, ms: 600 },
  { frame: 1, ms: 300 },
  { frame: 2, ms: 600 },
  { frame: 1, ms: 300 },
];

test('the loop goes step by step and starts over after the last', () => {
  expect([0, 1, 2, 3].map((i) => nextStep(PUSH_UP, i))).toEqual([1, 2, 3, 0]);
  expect([0, 1, 2, 3].map((i) => frameAt(PUSH_UP, i))).toEqual([0, 1, 2, 1]);
  expect(nextStep([], 0)).toBe(0);
  expect(frameAt([], 3)).toBe(0);
});

test('a demo loops, holds (one pose) or is coming soon', () => {
  expect(demoView('push-up')).toEqual({ kind: 'loop', demo: DEMOS['push-up'] });
  expect(demoView('plank')).toEqual({ kind: 'hold', demo: DEMOS.plank });
  expect(demoView('knee-plank').kind).toBe('hold');
  // every seed exercise has a demo now; an exercise added later without one still gets the coming-soon card
  expect(demoView('a-new-exercise-without-a-demo')).toEqual({ kind: 'coming_soon' });
});

test('a hold is one frame, or a loop that never leaves one frame', () => {
  expect(isHold({ frames: [1], loop: [{ frame: 0, ms: 1000 }] })).toBe(true);
  expect(isHold({ frames: [1, 2], loop: [{ frame: 0, ms: 500 }, { frame: 0, ms: 500 }] })).toBe(true);
  expect(isHold({ frames: [1, 2], loop: [{ frame: 0, ms: 500 }, { frame: 1, ms: 500 }] })).toBe(false);
});

test('one-side demos say to switch sides; moves drawn on both sides do not', () => {
  expect(sideLine('archer-push-up')).toBe(SWITCH_SIDES);
  expect(sideLine('side-plank')).toBe(SWITCH_SIDES);
  expect(sideLine('single-leg-romanian-deadlift')).toBe(SWITCH_SIDES);
  expect(sideLine('quad-stretch')).toBe(SWITCH_SIDES);
  expect(sideLine('barbell-bench-press')).toBeNull();
  expect(sideLine('side-lunge')).toBeNull();
  expect(sideLine('plank-shoulder-taps')).toBeNull();
  expect(sideLine('push-up')).toBeNull();
});
