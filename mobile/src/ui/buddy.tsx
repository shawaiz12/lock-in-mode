/**
 * The buddy (ADR 0038): Mr. or Ms. Locked-In, drawn from the rig's exported data and moved
 * with Reanimated.
 *
 *   BuddyFigure   one drawing (e.g. "her-athletic-kept"), every layer on its keyframes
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
import { memo, type ReactNode } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import Animated, {
  type SharedValue,
  useAnimatedProps,
  useFrameCallback,
  useReducedMotion,
  useSharedValue,
} from 'react-native-reanimated';
import Svg, { Circle, Ellipse, G, type GProps, Mask, Path, Rect } from 'react-native-svg';

import { type Buddy, type BuddyChoice, getBuddy, pickBuddy } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { ART } from '@/features/buddy/art';
import { matrix, sample } from '@/features/buddy/motion';
import type { ArtNode, ArtProps, BuddyArt, Pose, Track } from '@/features/buddy/types';
import { artKey, buddyName } from '@/features/buddy/words';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { Body, Choice, Heading, Sheet, TextButton } from '@/ui/kit';
import { font, makeStyles, usePalette } from '@/ui/theme';

/** The drawings are 280 × 400 (the rig's box). */
export const ART_RATIO = 400 / 280;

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

/** `paint`: draw this copy in one colour (the sticker border on dark, bible Sheet 7). */
type Ctx = { art: BuddyArt; clock: SharedValue<number>; still: boolean; paint?: string };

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
  const { clock, still } = ctx;
  const animatedProps = useAnimatedProps<GMatrixProps>(() => {
    const pose = still ? rest : sample(track, clock.value);
    const m = matrix(pose, ox, oy);
    // react-native-svg's native group takes `matrix`; the web version reads `transform`.
    return ON_WEB
      ? { transform: `matrix(${m.join(' ')})`, opacity: pose[5] }
      : { matrix: m, opacity: pose[5] };
  });
  return <AnimatedG animatedProps={animatedProps}>{children}</AnimatedG>;
}

const ELEMENTS = { g: G, path: Path, circle: Circle, ellipse: Ellipse, rect: Rect, mask: Mask } as const;

const Node = memo(function Node({ node, ctx }: { node: ArtNode; ctx: Ctx }) {
  const [tag, props, children] = node;
  const { layer, ox, oy, ...svgProps } = props as ArtProps & { layer?: string; ox?: number; oy?: number };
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
 * border round the outline, for dark screens. */
export function BuddyFigure({
  art: name,
  width,
  label,
  sticker,
}: {
  art: string;
  width: number;
  label?: string;
  sticker?: boolean;
}) {
  const art = ART[name];
  const reduce = useReducedMotion();
  const clock = useSharedValue(0);
  useFrameCallback((frame) => {
    clock.value = (frame.timeSinceFirstFrame ?? 0) / 1000;
  }, !reduce);
  if (!art) return null;
  const ctx: Ctx = { art, clock, still: reduce };
  return (
    <View accessible={!!label} accessibilityRole={label ? 'image' : undefined} accessibilityLabel={label}>
      <Svg width={width} height={width * ART_RATIO} viewBox={art.viewBox}>
        {sticker
          ? art.tree
              .filter(isOutline)
              .map((node, i) => <Node key={`${name}-s${i}`} node={node} ctx={{ ...ctx, paint: STICKER }} />)
          : null}
        {art.tree.map((node, i) => (
          <Node key={`${name}-${i}`} node={node} ctx={ctx} />
        ))}
      </Svg>
    </View>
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
}));
