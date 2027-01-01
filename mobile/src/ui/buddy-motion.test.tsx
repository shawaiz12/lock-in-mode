/**
 * What moves the buddy (ADR 0064): the phone's own animation engine, never JavaScript frame
 * by frame, and nothing at all while another screen is on top.
 */
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import { Animated, StyleSheet, Text, type ViewStyle } from 'react-native';

import { ART } from '@/features/buddy/art';
import type { Track } from '@/features/buddy/types';
import { reducedMotion } from '@/test/reanimated';
import { BuddyFigure } from '@/ui/buddy';
import * as web from '@/ui/buddy-motion.web';

const READY = 'him-slim-ready';
const PUMP = 'him-athletic-pump';
let timing: jest.SpyInstance;
let loop: jest.SpyInstance;

beforeEach(() => {
  jest.useFakeTimers();
  timing = jest.spyOn(Animated, 'timing');
  loop = jest.spyOn(Animated, 'loop');
});
afterEach(() => {
  reducedMotion.on = false;
  jest.restoreAllMocks();
});

const seconds = () => timing.mock.calls.map(([, config]) => (config as { duration: number }).duration / 1000);

it('a Home loop: one clock per loop length, all in the phone’s animation engine', async () => {
  await render(<BuddyFigure art={READY} width={112} />);
  const lengths = new Set(Object.values(ART[READY]!().layers).map(([dur]) => dur));
  expect(new Set(seconds())).toEqual(lengths);
  expect(timing).toHaveBeenCalledTimes(lengths.size);
  for (const [, config] of timing.mock.calls) expect(config).toMatchObject({ useNativeDriver: true, toValue: 1 });
  expect(loop).toHaveBeenCalledTimes(lengths.size);
});

it('stands still behind another screen, and with “Reduce motion” on', async () => {
  const { rerender } = await render(<BuddyFigure art={READY} width={112} paused />);
  expect(timing).not.toHaveBeenCalled();
  await rerender(<BuddyFigure art={READY} width={112} />);
  expect(timing).toHaveBeenCalled();
  timing.mockClear();
  reducedMotion.on = true;
  await render(<BuddyFigure art={READY} width={112} />);
  expect(timing).not.toHaveBeenCalled();
});

it('a celebration plays once; a tap puts it at its end', async () => {
  const end = jest.spyOn(Animated.Value.prototype, 'setValue');
  await render(<BuddyFigure art={PUMP} width={150} label="Fist pump" skippable />);
  expect(loop).not.toHaveBeenCalled();
  expect(timing).toHaveBeenCalledTimes(1);
  end.mockClear();
  await fireEvent.press(screen.getByLabelText('Fist pump'));
  expect(end).toHaveBeenCalledWith(1);
});

it('a parent that redraws doesn’t start it again', async () => {
  const { rerender } = await render(<BuddyFigure art={READY} width={112} look={undefined} />);
  const started = timing.mock.calls.length;
  await rerender(<BuddyFigure art={READY} width={112} look={undefined} />);
  await act(async () => {});
  expect(timing).toHaveBeenCalledTimes(started);
});

describe('in the browser: the browser’s own animations', () => {
  type Css = ViewStyle & { animationKeyframes?: Record<string, object>; animationDuration?: string; animationIterationCount?: string | number };
  function Moved({ name, layer }: { name: string; layer: string }) {
    const art = ART[name]!();
    const { playing, skip } = web.usePlaying(art, false, false);
    return (
      <>
        <Text onPress={skip}>skip</Text>
        {playing ? (
          <web.MovingPart art={art} track={art.layers[layer] as Track} playing={playing} scale={0.5} frame={{}}>
            <Text>part</Text>
          </web.MovingPart>
        ) : null}
      </>
    );
  }
  const css = () => StyleSheet.flatten(screen.getByText('part').parent?.props.style as ViewStyle) as Css;

  it('a loop goes on, a celebration plays once and a tap ends it', async () => {
    await render(<Moved name={READY} layer="head" />);
    expect(css()).toMatchObject({ animationIterationCount: 'infinite', animationDuration: '2.8s' });
    expect(Object.keys(css().animationKeyframes ?? {})).toEqual(expect.arrayContaining(['0%', '100%']));
    expect(timing).not.toHaveBeenCalled();
    await render(<Moved name={PUMP} layer="armR" />);
    expect(css().animationIterationCount).toBe(1);
    await fireEvent.press(screen.getByText('skip'));
    expect(css().animationKeyframes).toBeUndefined();
    expect(css().transform).toContainEqual({ rotate: '30deg' }); // where the pump rests
  });
});
