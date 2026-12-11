/**
 * The exercise demo card on the player step (ADR 0044): the exercise's key poses looping
 * on a cream card, or a cream "Demonstration coming soon" card of the same size.
 *
 * Every frame is drawn at once, stacked, and only the current one is visible: swapping
 * which picture is shown would make the phone decode it on the swap and flash. Like
 * enabling one child of a sprite group in Unity instead of loading a new texture.
 *
 * Cream in both modes: the frames have a cream background. Reduce Motion: the first pose,
 * still. Tap: pause / play. The parent gives it `key={slug}` so a new exercise starts over.
 */
import { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import Svg, { Circle, Path } from 'react-native-svg';

import { DEMO_ASPECT, DEMO_BACKGROUND, type ExerciseDemo } from '@/features/demos/frames';
import { COMING_SOON, COMING_SOON_HINT, demoView, frameAt, nextStep, sideLine } from '@/features/demos/play';
import { chunky, font, makeStyles, PAPER, space } from '@/ui/theme';

export function DemoCard({ slug, name, onSteps }: { slug: string; name: string; onSteps?: () => void }) {
  const view = demoView(slug);
  if (view.kind === 'coming_soon') return <ComingSoon onSteps={onSteps} />;
  return <Playing slug={slug} name={name} demo={view.demo} hold={view.kind === 'hold'} />;
}

function Playing({ slug, name, demo, hold }: { slug: string; name: string; demo: ExerciseDemo; hold: boolean }) {
  const styles = useStyles();
  const reduce = useReducedMotion();
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const moving = !hold && !reduce;
  const ms = demo.loop[index]?.ms ?? 0;

  useEffect(() => {
    if (!moving || paused) return;
    const timer = setTimeout(() => setIndex((i) => nextStep(demo.loop, i)), ms);
    return () => clearTimeout(timer);
  }, [moving, paused, index, ms, demo.loop]);

  const shown = moving ? frameAt(demo.loop, index) : frameAt(demo.loop, 0);
  const side = sideLine(slug);
  const pictures = (
    <>
      {demo.frames.map((source, i) => (
        <Image
          key={i}
          testID={`demo-frame-${i}`}
          source={source}
          resizeMode="contain"
          style={[styles.frame, { opacity: i === shown ? 1 : 0 }]}
        />
      ))}
      {side ? (
        <View style={[styles.pill, styles.pillTop]}>
          <Text style={styles.pillText}>{side}</Text>
        </View>
      ) : null}
      {moving && paused ? (
        <View style={[styles.pill, styles.pillBottom]}>
          <Text style={styles.pillText}>Paused · tap to play</Text>
        </View>
      ) : null}
    </>
  );

  if (!moving) {
    return (
      <View testID={`demo-${slug}`} style={styles.card} accessible accessibilityRole="image" accessibilityLabel={`${name}, how it's done`}>
        {pictures}
      </View>
    );
  }
  return (
    <Pressable
      testID={`demo-${slug}`}
      style={styles.card}
      onPress={() => setPaused((p) => !p)}
      accessibilityRole="button"
      accessibilityLabel={`${name}, how it's done`}
      accessibilityHint={paused ? 'Plays the demo' : 'Pauses the demo'}
    >
      {pictures}
    </Pressable>
  );
}

function ComingSoon({ onSteps }: { onSteps?: () => void }) {
  const styles = useStyles();
  const inside = (
    <>
      <Svg width={44} height={44} viewBox="0 0 44 44">
        <Circle cx={22} cy={22} r={19} stroke={PAPER.rule} strokeWidth={3} fill="none" />
        <Path d="M18 14 L31 22 L18 30 Z" fill={PAPER.rule} />
      </Svg>
      <Text style={styles.soon}>{COMING_SOON}</Text>
      {onSteps ? <Text style={styles.hint}>{COMING_SOON_HINT}</Text> : null}
    </>
  );
  if (!onSteps) {
    return (
      <View testID="demo-coming-soon" style={[styles.card, styles.center]}>
        {inside}
      </View>
    );
  }
  return (
    <Pressable
      testID="demo-coming-soon"
      style={[styles.card, styles.center]}
      onPress={onSteps}
      accessibilityRole="button"
      accessibilityLabel={COMING_SOON}
      accessibilityHint="Shows how to do it"
    >
      {inside}
    </Pressable>
  );
}

const useStyles = makeStyles((p) => ({
  card: {
    ...chunky,
    width: '100%',
    aspectRatio: DEMO_ASPECT,
    backgroundColor: DEMO_BACKGROUND,
    borderColor: p.edge,
    borderRadius: 20,
    overflow: 'hidden',
  },
  center: { alignItems: 'center', justifyContent: 'center', gap: space.s, padding: space.m },
  frame: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' },
  pill: {
    position: 'absolute',
    left: 10,
    backgroundColor: PAPER.paper,
    borderColor: PAPER.rule,
    borderWidth: 1.5,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
  },
  pillTop: { top: 10 },
  pillBottom: { bottom: 10 },
  pillText: { fontFamily: font.semibold, fontSize: 13, color: PAPER.ink },
  soon: { fontFamily: font.bold, fontSize: 18, color: PAPER.ink, textAlign: 'center' },
  hint: { fontFamily: font.regular, fontSize: 14, color: PAPER.faint, textAlign: 'center' },
}));
