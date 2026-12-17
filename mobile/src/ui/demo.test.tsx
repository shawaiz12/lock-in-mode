/**
 * The demo card (ADR 0044) with time faked: it steps through the loop's own timings,
 * pauses on a tap, holds still for a plank and with Reduce Motion, says "coming soon"
 * for exercises without a demo, and says "switch sides" on demos drawn on one side.
 */
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { StyleSheet } from 'react-native';

import { DEMOS } from '@/features/demos/frames';
import { COMING_SOON, SWITCH_SIDES } from '@/features/demos/play';
import { reducedMotion } from '@/test/reanimated';
import { DemoCard } from '@/ui/demo';

beforeEach(() => {
  jest.useFakeTimers();
  reducedMotion.on = false;
});
afterEach(() => {
  jest.restoreAllMocks();
  jest.useRealTimers();
  reducedMotion.on = false;
});

/** Which frame is visible (exactly one must be). */
function shown(): number {
  const visible = screen
    .getAllByTestId(/^demo-frame-/, { includeHiddenElements: true })
    .filter((node) => StyleSheet.flatten(node.props.style).opacity === 1)
    .map((node) => Number(String(node.props.testID).replace('demo-frame-', '')));
  expect(visible).toHaveLength(1);
  return visible[0] ?? -1;
}

/** How many timers the card started for these hold times (React's own timers don't count). */
function loopTimers(spy: jest.SpyInstance, ms: number[]): number {
  return spy.mock.calls.filter(([, delay]) => ms.includes(delay as number)).length;
}

async function wait(ms: number) {
  await act(async () => {
    jest.advanceTimersByTime(ms);
  });
}

test('the push-up steps through its loop at its own timings and starts over', async () => {
  // top 600 ms → middle 300 → bottom 600 → middle 300 (frames.ts)
  expect(DEMOS['push-up']?.loop).toEqual([
    { frame: 0, ms: 600 },
    { frame: 1, ms: 300 },
    { frame: 2, ms: 600 },
    { frame: 1, ms: 300 },
  ]);
  await render(<DemoCard slug="push-up" name="Push-up" />);
  expect(screen.getAllByTestId(/^demo-frame-/, { includeHiddenElements: true })).toHaveLength(3);
  expect(shown()).toBe(0);
  await wait(599);
  expect(shown()).toBe(0);
  await wait(1);
  expect(shown()).toBe(1);
  await wait(300);
  expect(shown()).toBe(2);
  await wait(600);
  expect(shown()).toBe(1);
  await wait(300);
  expect(shown()).toBe(0);
  await wait(600);
  expect(shown()).toBe(1);
});

test('a tap pauses it where it is; another tap plays on', async () => {
  await render(<DemoCard slug="push-up" name="Push-up" />);
  await wait(600);
  expect(shown()).toBe(1);
  await fireEvent.press(screen.getByTestId('demo-push-up'));
  expect(screen.getByText('Paused · tap to play')).toBeTruthy();
  await wait(5000);
  expect(shown()).toBe(1);
  await fireEvent.press(screen.getByTestId('demo-push-up'));
  expect(screen.queryByText('Paused · tap to play')).toBeNull();
  await wait(300);
  expect(shown()).toBe(2);
});

test('a plank is a held pose: one still, nothing ticking, nothing to pause', async () => {
  const timers = jest.spyOn(globalThis, 'setTimeout');
  await render(<DemoCard slug="plank" name="Plank" />);
  expect(shown()).toBe(0);
  expect(loopTimers(timers, [1000])).toBe(0);
  expect(screen.getByTestId('demo-plank').props.accessibilityRole).toBe('image');
});

test('Reduce Motion: the first pose, still', async () => {
  reducedMotion.on = true;
  const timers = jest.spyOn(globalThis, 'setTimeout');
  await render(<DemoCard slug="push-up" name="Push-up" />);
  expect(shown()).toBe(0);
  expect(loopTimers(timers, [600, 300])).toBe(0);
  await wait(10_000);
  expect(shown()).toBe(0);
});

test('no demo yet: a "coming soon" card that opens the steps', async () => {
  const onSteps = jest.fn();
  // every seed exercise has a demo now; this is the card an exercise added later without one would get
  await render(<DemoCard slug="a-new-exercise-without-a-demo" name="New exercise" onSteps={onSteps} />);
  expect(screen.getByText(COMING_SOON)).toBeTruthy();
  expect(screen.getByText('Tap for the steps')).toBeTruthy();
  expect(screen.queryAllByTestId(/^demo-frame-/, { includeHiddenElements: true })).toHaveLength(0);
  await fireEvent.press(screen.getByTestId('demo-coming-soon'));
  expect(onSteps).toHaveBeenCalledTimes(1);
});

test('one-side demos say to switch sides; the push-up does not', async () => {
  await render(<DemoCard slug="archer-push-up" name="Archer push-up" />);
  expect(screen.getByText(SWITCH_SIDES)).toBeTruthy();
  await screen.unmount();
  await render(<DemoCard slug="quad-stretch" name="Quad stretch" />);
  expect(screen.getByText(SWITCH_SIDES)).toBeTruthy();
  await screen.unmount();
  await render(<DemoCard slug="push-up" name="Push-up" />);
  expect(screen.queryByText(SWITCH_SIDES)).toBeNull();
});

test('nothing keeps ticking once the card is gone', async () => {
  const timers = jest.spyOn(globalThis, 'setTimeout');
  await render(<DemoCard slug="push-up" name="Push-up" />);
  expect(loopTimers(timers, [600, 300])).toBe(1);
  await screen.unmount();
  timers.mockClear();
  await wait(10_000);
  expect(loopTimers(timers, [600, 300])).toBe(0);
});
