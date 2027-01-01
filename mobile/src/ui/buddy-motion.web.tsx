/**
 * What moves the buddy's parts in the web app (ADR 0064): the browser's own CSS animations.
 * Same curves as on phones (buddy-motion.tsx), but there Animated has an engine under it;
 * in a browser it would run in JavaScript for every frame.
 */
import { type ReactNode, useCallback, useMemo, useState } from 'react';
import { StyleSheet, View, type ViewStyle } from 'react-native';

import { curve, lengthOf } from '@/features/buddy/motion';
import type { BuddyArt, Pose, Track } from '@/features/buddy/types';

export type Playing = { skipped: boolean };

const ON: Playing = { skipped: false };
const SKIPPED: Playing = { skipped: true };

/** `paused` is for phones: a browser doesn't play what's behind another screen anyway. */
export function usePlaying(art: BuddyArt | undefined, still: boolean, _paused: boolean) {
  const [skipped, setSkipped] = useState<BuddyArt | null>(null);
  const skip = useCallback(() => setSkipped(art ?? null), [art]);
  return { playing: still ? null : art !== undefined && skipped === art ? SKIPPED : ON, skip };
}

const look = (pose: Pose, scale: number) => ({
  opacity: pose[5],
  transform: [
    { translateX: pose[0] * scale },
    { translateY: pose[1] * scale },
    { rotate: `${pose[2]}deg` },
    { scaleX: pose[3] },
    { scaleY: pose[4] },
  ],
});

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
    const end = look(poses[poses.length - 1] as Pose, scale);
    if (playing.skipped) return end;
    const css = {
      animationKeyframes: Object.fromEntries(at.map((m, i) => [`${+(m * 100).toFixed(4)}%`, look(poses[i] as Pose, scale)])),
      animationDuration: `${length ?? track[0]}s`,
      animationTimingFunction: 'linear',
      animationIterationCount: length === undefined ? 'infinite' : 1,
      animationFillMode: 'both',
    };
    // react-native-web's own styles; React Native's types don't know them.
    return StyleSheet.create({ css: css as unknown as ViewStyle }).css;
  }, [art, track, playing, scale]);
  return <View style={[frame, moving]}>{children}</View>;
}
