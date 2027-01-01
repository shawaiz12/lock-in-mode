/**
 * The buddy (ADR 0038): Mr. or Ms. Locked-In, drawn from the rig's exported data.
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
 * How it moves (ADR 0064): the drawing comes cut into parts. Each part is painted ONCE, and
 * the phone's own animation engine then moves the finished pictures: no painting and no
 * JavaScript while it plays. (As one drawing, Android painted all ~450 shapes again for every
 * frame, and the whole app lagged.) "Reduce motion" on the phone shows the still pose.
 * .NET/Unity: each part is a sprite on a bone, not a mesh rebuilt in every Update().
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { memo, type ReactNode, useEffect, useMemo } from 'react';
import { PixelRatio, Pressable, StyleSheet, Text, View } from 'react-native';
import { useReducedMotion } from 'react-native-reanimated';
import Svg, { Circle, Ellipse, G, Mask, Path, Rect } from 'react-native-svg';

import { type Buddy, type BuddyChoice, getBuddy, pickBuddy, type SessionResult } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { ART } from '@/features/buddy/art';
import { EFFECT_LAYER, type Look, swapFor } from '@/features/buddy/look';
import type { ArtNode, ArtProps, BuddyArt, Draw, Group, Part, Pose } from '@/features/buddy/types';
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
import { MovingPart, type Playing, usePlaying } from '@/ui/buddy-motion';
import { Body, Choice, Heading, Sheet, TextButton } from '@/ui/kit';
import { celebrate } from '@/ui/reveal';
import { font, makeStyles, usePalette } from '@/ui/theme';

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

/** What every part of one drawing needs. `scale`: phone units per drawing unit; `left`, `top`:
 * where the drawing starts. `paint`: draw this copy in one colour (the sticker border on
 * dark, bible Sheet 7). `swap`: the wardrobe's colours (ADR 0045), applied outside effect
 * layers (`effect`). `playing`: what moves the layers; null stands still. */
type Ctx = {
  art: BuddyArt;
  scale: number;
  left: number;
  top: number;
  width: number;
  height: number;
  playing: Playing | null;
  paint?: string;
  swap?: Record<string, string> | null;
  effect?: boolean;
};

/** The cream sticker border on dark screens: the ink outline vanishes on black (Sheet 7). */
const STICKER = '#FFF1D6';
const STICKER_WIDTH = 20; // the outline's 6 plus 7 on each side, in drawing units
const STICKER_ROOM = 8; // how much further out it reaches than the outline's box

const isDraw = (part: Part): part is Draw => 'draw' in part;

/** Is any of the ink outline in here? (The sticker border is the outline again, wider.) */
function hasOutline(part: Part): boolean {
  return isDraw(part) ? part.outline === true : part.parts.some(hasOutline);
}

const ELEMENTS = { g: G, path: Path, circle: Circle, ellipse: Ellipse, rect: Rect, mask: Mask } as const;

function Node({ node, ctx }: { node: ArtNode; ctx: Ctx }) {
  const [tag, props, children] = node;
  const svgProps: ArtProps = { ...props };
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
    if (svgProps.strokeWidth === 6) svgProps.strokeWidth = STICKER_WIDTH;
  }
  const Element = ELEMENTS[tag] as unknown as (p: Record<string, unknown>) => ReactNode;
  return (
    <Element {...svgProps}>
      {children?.map((child, i) => (
        <Node key={i} node={child} ctx={ctx} />
      ))}
    </Element>
  );
}

/** One small picture. Its edges sit on whole screen dots, or the phone would shift each
 * picture by its own fraction of a dot and the parts wouldn't meet. */
function Picture({ part, ctx }: { part: Draw; ctx: Ctx }) {
  const room = ctx.paint ? STICKER_ROOM : 0;
  const [x, y, w, h] = part.box;
  const dots = PixelRatio.get();
  const floor = (n: number) => Math.floor(n * dots) / dots;
  const ceil = (n: number) => Math.ceil(n * dots) / dots;
  const left = floor((x - room - ctx.left) * ctx.scale);
  const top = floor((y - room - ctx.top) * ctx.scale);
  const width = ceil((x + w + room - ctx.left) * ctx.scale) - left;
  const height = ceil((y + h + room - ctx.top) * ctx.scale) - top;
  const view = [left / ctx.scale + ctx.left, top / ctx.scale + ctx.top, width / ctx.scale, height / ctx.scale];
  return (
    <Svg
      width={width}
      height={height}
      viewBox={view.join(' ')}
      preserveAspectRatio="none"
      style={{ position: 'absolute', left, top }}
    >
      {part.draw.map((node, i) => (
        <Node key={i} node={node} ctx={ctx} />
      ))}
    </Svg>
  );
}

/** Parts that move together, around their pivot. */
function Moving({ group, ctx: given }: { group: Group; ctx: Ctx }) {
  const { layer, ox, oy } = group;
  // An effect layer (sparkle, confetti, the mug …) keeps its colours under any look.
  const ctx = layer && !given.effect && EFFECT_LAYER.test(layer) ? { ...given, effect: true } : given;
  const { art, scale, playing } = ctx;
  const frame = {
    position: 'absolute' as const,
    left: 0,
    top: 0,
    width: ctx.width,
    height: ctx.height,
    transformOrigin: `${(ox - ctx.left) * scale}px ${(oy - ctx.top) * scale}px`,
  };
  const inside = <Parts parts={group.parts} ctx={ctx} />;
  const track = layer ? art.layers[layer] : undefined;
  if (track && playing) {
    return (
      <MovingPart art={art} track={track} playing={playing} scale={scale} frame={frame}>
        {inside}
      </MovingPart>
    );
  }
  const [x, y, turn, sx, sy, opacity]: Pose = group.pose ?? (layer ? art.still[layer] : undefined) ?? [0, 0, 0, 1, 1, 1];
  const transform = [{ translateX: x * scale }, { translateY: y * scale }, { rotate: `${turn}deg` }, { scaleX: sx }, { scaleY: sy }];
  return <View style={[frame, { opacity, transform }]}>{inside}</View>;
}

function Parts({ parts, ctx }: { parts: Part[]; ctx: Ctx }) {
  return parts.map((part, i) => {
    if (ctx.paint && !hasOutline(part)) return null;
    return isDraw(part) ? <Picture key={i} part={part} ctx={ctx} /> : <Moving key={i} group={part} ctx={ctx} />;
  });
}

const drawingStyles = StyleSheet.create({
  // Nothing outside the drawing's frame shows (confetti on its way out, the nod's crop).
  frame: { overflow: 'hidden' },
});

/** One buddy drawing at `width` (height follows). `art`: an exported name, e.g.
 * "him-slim-ready". Unknown names draw nothing rather than crash. `sticker`: the cream
 * border round the outline, for dark screens. `skippable`: a tap jumps a one-shot to its
 * end pose (bible: tap anywhere skips; nothing waits on it). `paused`: nobody can see it
 * now (another screen is on top). */
export const BuddyFigure = memo(function BuddyFigure({
  art: name,
  width,
  label,
  sticker,
  skippable,
  paused = false,
  look,
}: {
  art: string;
  width: number;
  label?: string;
  sticker?: boolean;
  skippable?: boolean;
  paused?: boolean;
  /** The wardrobe's colours (ADR 0045); missing = the usual look. */
  look?: Look;
}) {
  const art = useMemo(() => ART[name]?.(), [name]);
  const reduce = useReducedMotion();
  const { playing, skip } = usePlaying(art, reduce, paused);
  const ctx = useMemo<Ctx | null>(() => {
    if (!art) return null;
    const [left = 0, top = 0, w = 280, h = 400] = art.viewBox.split(' ').map(Number);
    const scale = width / w;
    return { art, scale, left, top, width, height: h * scale, playing, swap: swapFor(look) };
  }, [art, width, look, playing]);
  // Built once per drawing: a parent that redraws (Home, each second of a rest) costs nothing.
  const drawing = useMemo(
    () =>
      ctx && art ? (
        <View style={[drawingStyles.frame, { width: ctx.width, height: ctx.height }]} pointerEvents="none">
          {sticker ? <Parts parts={art.parts} ctx={{ ...ctx, paint: STICKER }} /> : null}
          <Parts parts={art.parts} ctx={ctx} />
        </View>
      ) : null,
    [ctx, art, sticker],
  );
  if (!art) return null;
  if (skippable && art.once) {
    return (
      <Pressable
        accessibilityRole="image"
        accessibilityLabel={label}
        accessibilityHint="Tap to skip the animation"
        onPress={skip}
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
});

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
