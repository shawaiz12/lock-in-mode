/**
 * The buddy (ADR 0038): Mr. or Ms. Locked-In, drawn from the rig's exported data and moved
 * with Reanimated.
 *
 *   BuddyFigure   one drawing (e.g. "her-athletic-kept"), every layer on its keyframes;
 *                 one-shots (ADR 0039: nod, fist pump, level-up, new stage, comeback) play
 *                 once and hold their end pose, and a tap skips to it
 *   FinishBuddy   the top of the finish screen (ADR 0039): the biggest moment, once
 *   NodBuddy      the player's top bar: a nod after the last set of each exercise
 *   BuddyPick     the world card's first-visit pick: both buddies, one tap
 *   BuddySheet    Settings: switch buddy (the stage stays: the progress is the user's)
 *   useBuddy      GET /me/buddy;  usePickBuddy  PUT /me/buddy
 *
 * How it moves: one clock (seconds since the figure appeared) runs on the UI thread; each
 * layer reads it and works out its own pose (features/buddy/motion.ts), so React never
 * re-renders the drawing while it plays. "Reduce motion" on the phone shows the still pose.
 * .NET/Unity: the drawing is the prefab, each layer an Animator bone with its own curve.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { memo, type ReactNode, useEffect, useMemo } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import Animated, {
  type SharedValue,
  useAnimatedProps,
  useFrameCallback,
  useReducedMotion,
  useSharedValue,
} from 'react-native-reanimated';
import Svg, { Circle, Ellipse, G, type GProps, Mask, Path, Rect } from 'react-native-svg';

import { type Buddy, type BuddyChoice, getBuddy, pickBuddy, type SessionResult } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { ART } from '@/features/buddy/art';
import { EFFECT_LAYER, type Look, swapFor } from '@/features/buddy/look';
import { matrix, sample } from '@/features/buddy/motion';
import type { ArtNode, ArtProps, BuddyArt, Pose, Track } from '@/features/buddy/types';
import {
  artKey,
  buddyName,
  celebration,
  celebrationArt,
  celebrationLabel,
  celebrationLines,
} from '@/features/buddy/words';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { Body, Choice, Heading, Sheet, TextButton } from '@/ui/kit';
import { celebrate } from '@/ui/reveal';
import { font, makeStyles, usePalette } from '@/ui/theme';

/** Height ÷ width of a drawing, from its viewBox (full figures 280 × 400, the nod's crop square). */
function ratioOf(viewBox: string): number {
  const [, , w, h] = viewBox.split(' ').map(Number);
  return w && h ? h / w : 400 / 280;
}

/** How long a one-shot runs: its longest layer. */
function lengthOf(art: BuddyArt): number {
  return Math.max(0, ...Object.values(art.layers).map(([dur, delay]) => dur + delay));
}

// --- data -------------------------------------------------------------------------------

export function useBuddy() {
  return useQuery({ queryKey: keys.buddy, queryFn: getBuddy });
}

export function usePickBuddy() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (who: BuddyChoice) => pickBuddy(who),
    onSuccess: (buddy) => queryClient.setQueryData(keys.buddy, buddy),
  });
}

// --- the drawing ------------------------------------------------------------------------

type GMatrixProps = GProps & { matrix?: number[]; transform?: string };
const AnimatedG = Animated.createAnimatedComponent(G);
const ON_WEB = Platform.OS === 'web';

/** `paint`: draw this copy in one colour (the sticker border on dark, bible Sheet 7).
 * `once`: a one-shot, so each layer stops on its last frame instead of looping.
 * `swap`: the wardrobe's colours (ADR 0045), applied outside effect layers (`effect`). */
type Ctx = {
  art: BuddyArt;
  clock: SharedValue<number>;
  still: boolean;
  once: boolean;
  paint?: string;
  swap?: Record<string, string> | null;
  effect?: boolean;
};

/** The cream sticker border on dark screens: the ink outline vanishes on black (Sheet 7). */
const STICKER = '#FFF1D6';
const STICKER_WIDTH = 20; // the outline's 6 plus 7 on each side, in drawing units
const INK = '#3A2A20';

/** The outline pass: the top-level group that strokes every part in ink. */
function isOutline(node: ArtNode): boolean {
  return node[0] === 'g' && node[1].stroke === INK && node[1].strokeWidth === 6;
}

/** One layer: its children turn and move on its keyframes, around its pivot. */
function Layer({
  track,
  rest,
  ox,
  oy,
  ctx,
  children,
}: {
  track: Track;
  rest: Pose;
  ox: number;
  oy: number;
  ctx: Ctx;
  children: ReactNode;
}) {
  const { clock, still, once } = ctx;
  const animatedProps = useAnimatedProps<GMatrixProps>(() => {
    // A one-shot holds its last frame: just before the end, where the loop would wrap.
    const t = once ? Math.min(clock.value, track[1] + track[0] - 0.0005) : clock.value;
    const pose = still ? rest : sample(track, t);
    const m = matrix(pose, ox, oy);
    // react-native-svg's native group takes `matrix`; the web version reads `transform`.
    return ON_WEB
      ? { transform: `matrix(${m.join(' ')})`, opacity: pose[5] }
      : { matrix: m, opacity: pose[5] };
  });
  return <AnimatedG animatedProps={animatedProps}>{children}</AnimatedG>;
}

const ELEMENTS = { g: G, path: Path, circle: Circle, ellipse: Ellipse, rect: Rect, mask: Mask } as const;

const Node = memo(function Node({ node, ctx: given }: { node: ArtNode; ctx: Ctx }) {
  let ctx = given;
  const [tag, props, children] = node;
  const { layer, ox, oy, ...svgProps } = props as ArtProps & { layer?: string; ox?: number; oy?: number };
  // An effect layer (sparkle, confetti, the mug …) keeps its colours under any look.
  if (layer && !ctx.effect && EFFECT_LAYER.test(layer)) ctx = { ...ctx, effect: true };
  if (ctx.swap && !ctx.effect && !ctx.paint) {
    for (const key of ['fill', 'stroke'] as const) {
      const colour = svgProps[key];
      const swapped = typeof colour === 'string' ? ctx.swap[colour.toUpperCase()] : undefined;
      if (swapped) svgProps[key] = swapped;
    }
  }
  if (ctx.paint) {
    if (tag === 'mask') return null;
    for (const key of ['fill', 'stroke'] as const) {
      if (svgProps[key] !== undefined && svgProps[key] !== 'none') svgProps[key] = ctx.paint;
    }
    delete svgProps.mask;
    if (isOutline(node)) svgProps.strokeWidth = STICKER_WIDTH;
  }
  const Element = ELEMENTS[tag] as unknown as (p: Record<string, unknown>) => ReactNode;
  const inner = (
    <Element {...svgProps}>
      {children?.map((child, i) => (
        <Node key={i} node={child} ctx={ctx} />
      ))}
    </Element>
  );
  const track = layer ? ctx.art.layers[layer] : undefined;
  const pose = layer ? ctx.art.still[layer] : undefined;
  if (track && pose) {
    return (
      <Layer track={track} rest={pose} ox={Number(ox)} oy={Number(oy)} ctx={ctx}>
        {inner}
      </Layer>
    );
  }
  return inner;
});

/** One buddy drawing at `width` (height follows). `art`: an exported name, e.g.
 * "him-slim-ready". Unknown names draw nothing rather than crash. `sticker`: the cream
 * border round the outline, for dark screens. `skippable`: a tap jumps a one-shot to its
 * end pose (bible: tap anywhere skips; nothing waits on it). */
export function BuddyFigure({
  art: name,
  width,
  label,
  sticker,
  skippable,
  look,
}: {
  art: string;
  width: number;
  label?: string;
  sticker?: boolean;
  skippable?: boolean;
  /** The wardrobe's colours (ADR 0045); missing = the usual look. */
  look?: Look;
}) {
  const art = useMemo(() => ART[name]?.(), [name]);
  const swap = useMemo(() => swapFor(look), [look]);
  const reduce = useReducedMotion();
  const clock = useSharedValue(0);
  const skipped = useSharedValue(0);
  const ticking = useFrameCallback((frame) => {
    clock.value = (frame.timeSinceFirstFrame ?? 0) / 1000 + skipped.value;
  }, !reduce);
  const once = art?.once === true;
  // A one-shot stops its clock once it's over: nothing keeps working on a still picture.
  const length = art ? lengthOf(art) : 0;
  useEffect(() => {
    if (!once || reduce) return;
    const timer = setTimeout(() => ticking.setActive(false), length * 1000 + 100);
    return () => clearTimeout(timer);
  }, [once, reduce, length, ticking]);
  if (!art) return null;
  const ctx: Ctx = { art, clock, still: reduce, once, swap };
  const drawing = (
    <Svg width={width} height={width * ratioOf(art.viewBox)} viewBox={art.viewBox}>
      {sticker
        ? art.tree
            .filter(isOutline)
            .map((node, i) => <Node key={`${name}-s${i}`} node={node} ctx={{ ...ctx, paint: STICKER }} />)
        : null}
      {art.tree.map((node, i) => (
        <Node key={`${name}-${i}`} node={node} ctx={ctx} />
      ))}
    </Svg>
  );
  if (skippable && once) {
    return (
      <Pressable
        accessibilityRole="image"
        accessibilityLabel={label}
        accessibilityHint="Tap to skip the animation"
        onPress={() => {
          // Past every layer's end: each holds its last frame. (.set(): the React Compiler's
          // way to write a shared value outside a worklet.)
          skipped.set(1e6);
          clock.set(1e6);
        }}
      >
        {drawing}
      </Pressable>
    );
  }
  return (
    <View accessible={!!label} accessibilityRole={label ? 'image' : undefined} accessibilityLabel={label}>
      {drawing}
    </View>
  );
}

// --- celebrations (ADR 0039) --------------------------------------------------------------

/** How wide each moment is drawn: bigger wins, bigger moments (the bible's ladder). */
const HERO_WIDTH = { back: 200, stage: 200, level: 190, pump: 150, ready: 112 } as const;

/**
 * The top of the finish screen: only the biggest moment plays, once (comeback > new stage >
 * level-up > new best > a calm stand). It never holds anything up: the cards reveal
 * underneath at their own pace and "Lock In: done" works at once. A tap skips to the end.
 * Nothing when the buddy is off, not picked yet, or the workout was finished offline.
 */
export function FinishBuddy({ result }: { result: SessionResult }) {
  const styles = useStyles();
  const palette = usePalette();
  const moment = result.buddy;
  const who = moment?.buddy ?? null;
  const look = useBuddy().data?.look;
  const xp = result.xp ?? null;
  const tracks = result.tracks ?? [];
  const track = tracks.some((t) => t.done) ? 'done' : tracks.length > 0 ? 'step' : null;
  const kind = moment
    ? celebration(moment, !!xp && xp.after.level > xp.before.level, result.new_bests?.length ?? 0, track)
    : null;
  // The firm buzz for a new stage and the comeback (level-up already buzzes in its card).
  useEffect(() => {
    if (kind === 'stage' || kind === 'back') celebrate();
  }, [kind]);
  if (!moment || !who || !kind) return null;
  return (
    <View style={styles.hero}>
      <BuddyFigure
        art={celebrationArt(who, moment, kind)}
        width={HERO_WIDTH[kind]}
        label={celebrationLabel(who, kind)}
        sticker={palette.dark}
        look={look}
        skippable
      />
      {celebrationLines(moment, kind).map((line, i) => (
        <Text key={line} style={i === 0 ? styles.heroLine : styles.heroMuted}>
          {line}
        </Text>
      ))}
    </View>
  );
}

/** The nod in the player's top bar (40 px, head and shoulders). A new `key` plays it again. */
export function NodBuddy({ buddy }: { buddy: Buddy }) {
  const palette = usePalette();
  if (!buddy.enabled || !buddy.buddy) return null;
  return (
    <BuddyFigure
      art={artKey(buddy.buddy, buddy, 'nod')}
      width={40}
      label={`${buddyName(buddy.buddy)} nods`}
      sticker={palette.dark}
      look={buddy.look}
    />
  );
}

// --- picking ----------------------------------------------------------------------------

const BOTH: BuddyChoice[] = ['him', 'her'];

/** The world card on a first visit: both buddies at the user's stage, one tap each. */
export function BuddyPick({ buddy, width }: { buddy: Buddy; width: number }) {
  const styles = useStyles();
  const palette = usePalette();
  const pick = usePickBuddy();
  const online = useOnline();
  return (
    <View style={styles.pick}>
      <View style={styles.pickRow}>
        {BOTH.map((who) => (
          <Pressable
            key={who}
            accessibilityRole="button"
            accessibilityLabel={`Train with ${buddyName(who)}`}
            accessibilityState={{ disabled: !online || pick.isPending }}
            disabled={!online || pick.isPending}
            onPress={() => pick.mutate(who)}
            style={({ pressed }) => [styles.pickOne, pressed && styles.pressed]}
          >
            <BuddyFigure art={artKey(who, buddy, 'ready')} width={width} sticker={palette.dark} />
            <View style={styles.pill}>
              <Text style={styles.pillText}>{buddyName(who)}</Text>
            </View>
          </Pressable>
        ))}
      </View>
      {pick.isError ? <Text style={styles.pickError}>{describeError(pick.error)}</Text> : null}
    </View>
  );
}

/** Settings: switch buddy. Only kept weeks set the stage, so nothing is lost by switching. */
export function BuddySheet({ buddy, onClose }: { buddy: Buddy; onClose: () => void }) {
  const pick = usePickBuddy();
  const current = pick.isPending ? pick.variables : buddy.buddy;
  return (
    <Sheet visible onClose={onClose}>
      <Heading>Who you train with</Heading>
      <Body muted>Your progress stays the same: it comes from the weeks you keep.</Body>
      {BOTH.map((who) => (
        <Choice key={who} label={buddyName(who)} selected={current === who} onPress={() => pick.mutate(who)} />
      ))}
      {pick.isError ? <Body>{describeError(pick.error)}</Body> : null}
      <TextButton title="Done" onPress={onClose} />
    </Sheet>
  );
}

const useStyles = makeStyles((p) => ({
  pick: { position: 'absolute', left: 0, right: 0, bottom: 8, alignItems: 'center' },
  pickRow: { flexDirection: 'row', justifyContent: 'center', gap: 28 },
  pickOne: { alignItems: 'center' },
  pressed: { transform: [{ translateY: 2 }] },
  pill: {
    marginTop: -6,
    backgroundColor: p.button,
    borderBottomWidth: 3,
    borderBottomColor: p.buttonLip,
    borderRadius: 999,
    paddingVertical: 6,
    paddingHorizontal: 12,
  },
  pillText: { fontFamily: font.bold, color: p.onButton, fontSize: 13 },
  pickError: { fontFamily: font.bold, color: '#2B2118', fontSize: 12, marginTop: 4 },
  hero: { alignItems: 'center', gap: 6 },
  heroLine: { fontFamily: font.heavy, color: p.text, fontSize: 18, textAlign: 'center' },
  heroMuted: { fontFamily: font.bold, color: p.muted, fontSize: 14, textAlign: 'center' },
}));
