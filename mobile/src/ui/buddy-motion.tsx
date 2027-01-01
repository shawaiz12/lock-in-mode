/**
 * What moves the buddy's parts on phones (ADR 0064): React Native's Animated with the native
 * driver. The phone's animation engine gets every curve once, up front, and then moves the
 * finished pictures by itself, without JavaScript. The web has its own (buddy-motion.web.tsx).
 * .NET/Unity: clips played by the engine's Animator, not by a script's Update().
 */
import { type ReactNode, useCallback, useEffect, useMemo } from 'react';
import { Animated, Easing, type ViewStyle } from 'react-native';

import { curve, lengthOf } from '@/features/buddy/motion';
import type { BuddyArt, Pose, Track } from '@/features/buddy/types';

/** One drawing being played: its clocks, one per loop length, or a single one for a one-shot. */
export type Playing = ReadonlyMap<number, Animated.Value>;

/** Starts a drawing. `null`: it stands still. `skip`: a one-shot jumps to its end. */
export function usePlaying(art: BuddyArt | undefined, still: boolean, paused: boolean) {
  const clocks = useMemo(() => {
    const made = new Map<number, Animated.Value>();
    if (!art || still) return made;
    for (const seconds of art.once ? [lengthOf(art)] : Object.values(art.layers).map(([dur]) => dur)) {
      if (!made.has(seconds)) made.set(seconds, new Animated.Value(0));
    }
    return made;
  }, [art, still]);
  const once = art?.once === true;
  useEffect(() => {
    if (paused) return;
    const plays = [...clocks].map(([seconds, clock]) => {
      const play = Animated.timing(clock, {
        toValue: 1,
        duration: seconds * 1000,
        easing: Easing.linear,
        useNativeDriver: true,
        isInteraction: false, // never "busy": other work doesn't wait for it
      });
      return once ? play : Animated.loop(play);
    });
    plays.forEach((play) => play.start());
    return () => plays.forEach((play) => play.stop());
  }, [clocks, once, paused]);
  const skip = useCallback(() => {
    clocks.forEach((clock) => {
      clock.stopAnimation();
      clock.setValue(1); // every layer's end: each holds its last frame
    });
  }, [clocks]);
  return { playing: still ? null : (clocks as Playing), skip };
}

type Value = number | ReturnType<Animated.Value['interpolate']>;

/** One layer: its children move together on its keyframes. `scale`: phone units per drawing
 * unit. `frame`: its size and the point it turns on. */
export function MovingPart({
  art,
  track,
  playing,
  scale,
  frame,
  children,
}: {
  art: BuddyArt;
  track: Track;
  playing: Playing;
  scale: number;
  frame: ViewStyle;
  children: ReactNode;
}) {
  const moving = useMemo(() => {
    const length = art.once ? lengthOf(art) : undefined;
    const { at, poses } = curve(track, length);
    const clock = playing.get(length ?? track[0]) as Animated.Value;
    /** One number of the pose over time. What never changes stays a plain number. */
    const along = (i: number, by = 1): Value => {
      const values = poses.map((pose) => (pose as Pose)[i] as number);
      if (values.every((v) => v === values[0])) return (values[0] as number) * by;
      return clock.interpolate({ inputRange: at, outputRange: values.map((v) => v * by) });
    };
    const turns = poses.map((pose) => `${pose[2]}deg`);
    const rotate = turns.every((t) => t === turns[0]) ? (turns[0] as string) : clock.interpolate({ inputRange: at, outputRange: turns });
    return {
      opacity: along(5),
      transform: [{ translateX: along(0, scale) }, { translateY: along(1, scale) }, { rotate }, { scaleX: along(3) }, { scaleY: along(4) }],
    };
  }, [art, track, playing, scale]);
  return (
    // A fading body fades as one picture, or its parts would show through each other.
    <Animated.View needsOffscreenAlphaCompositing={typeof moving.opacity !== 'number'} style={[frame, moving]}>
      {children}
    </Animated.View>
  );
}
