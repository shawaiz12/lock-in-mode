/**
 * The tour's spotlight (ADR 0061): the screen goes dark except one thing, with a line about
 * what it does.
 *
 *   <TourStage name="home" when={isNew}>     around a screen
 *     … <Spot name="week">…</Spot> …         what it can point at
 *   </TourStage>
 *
 * A stage scrolls to each spot and measures where it is, so nothing here knows a position.
 * A spot that isn't on the screen today is left out. Drawn over the screen, not in a new
 * window: phones count window positions differently, and then the hole would be off.
 * Unity: a tutorial mask with a cut-out that follows a RectTransform.
 */
import { type ReactNode, useEffect, useRef, useState } from 'react';
import { type LayoutRectangle, StyleSheet, Text, useWindowDimensions, View } from 'react-native';

import { type SpotName, TOUR_WORDS, type TourName, TOURS, type TourStep } from '@/features/tour/words';
import { tourSeen } from '@/state/tours';
import { Body, LockInButton, TextButton, Title } from '@/ui/kit';
import { measure } from '@/ui/measure';
import { type SpotView, Stage, StageContext } from '@/ui/stage';
import { chunky, font, makeStyles, space } from '@/ui/theme';

const soon = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

/** Space around the thing in the light. */
const PAD = 6;
/** Room the bubble needs under or above it. */
const BUBBLE = 230;

export function TourStage({ name, when, children }: { name: TourName; when: boolean; children: ReactNode }) {
  const [stage] = useState(() => new Stage());
  return (
    <StageContext.Provider value={stage}>
      <View style={layout.grow}>
        {children}
        {when ? <Tour name={name} stage={stage} /> : null}
      </View>
    </StageContext.Provider>
  );
}

function Tour({ name, stage }: { name: TourName; stage: Stage }) {
  const styles = useStyles();
  const root = useRef<SpotView>(null);
  const { height } = useWindowDimensions();
  const [steps, setSteps] = useState<readonly TourStep[] | null>(null);
  const [at, setAt] = useState(0);
  const [hole, setHole] = useState<LayoutRectangle | null>(null);
  const step = steps?.[at];

  // The screen first, then what's on it: some of it is still loading.
  useEffect(() => {
    const timer = setTimeout(() => setSteps(TOURS[name].filter((s) => stage.spot(s.spot) !== undefined)), 400);
    return () => clearTimeout(timer);
  }, [name, stage]);

  useEffect(() => {
    if (!step) return;
    let live = true;
    async function look(spot: SpotName) {
      const view = stage.spot(spot);
      if (!view || !root.current) return;
      const screen = await measure(root.current);
      let found = await measure(view);
      const top = found.y - screen.y;
      if (top < 80 || top + found.height > screen.height - 100) {
        // Under the fold: bring it to a third from the top. (What doesn't scroll stays.)
        stage.scrollBy(top - screen.height / 3);
        await soon(60);
        found = await measure(view);
      }
      if (live) setHole({ ...found, x: found.x - screen.x, y: found.y - screen.y });
    }
    void look(step.spot);
    return () => {
      live = false;
    };
  }, [step, stage]);

  if (steps?.length === 0) return null; // nothing to show yet: it stays due for another day
  const end = () => tourSeen(name);
  const last = steps !== null && at === steps.length - 1;
  const box = hole && { left: hole.x - PAD, top: hole.y - PAD, width: hole.width + 2 * PAD, height: hole.height + 2 * PAD };
  const under = box !== null && box.top + box.height + BUBBLE < height;
  return (
    <View ref={root} collapsable={false} style={StyleSheet.absoluteFill} pointerEvents={box && step ? 'auto' : 'none'}>
      {box && step ? (
        <>
          <View style={[styles.dark, { left: 0, right: 0, top: 0, height: Math.max(0, box.top) }]} />
          <View style={[styles.dark, { left: 0, right: 0, top: box.top + box.height, bottom: 0 }]} />
          <View style={[styles.dark, { left: 0, width: Math.max(0, box.left), top: box.top, height: box.height }]} />
          <View style={[styles.dark, { left: box.left + box.width, right: 0, top: box.top, height: box.height }]} />
          <View testID="tour-ring" style={[styles.ring, box]} />
          <View
            accessibilityViewIsModal
            style={[styles.bubble, under ? { top: box.top + box.height + 14 } : { bottom: Math.max(12, height - box.top + 14) }]}
          >
            {steps && steps.length > 1 ? <Text style={styles.count}>{TOUR_WORDS.count(at + 1, steps.length)}</Text> : null}
            <Title>{step.title}</Title>
            <Body>{step.text}</Body>
            <LockInButton title={last ? TOUR_WORDS.done : TOUR_WORDS.next} onPress={() => (last ? end() : setAt(at + 1))} />
            {last ? null : <TextButton title={TOUR_WORDS.skip} onPress={end} />}
          </View>
        </>
      ) : null}
    </View>
  );
}

const layout = StyleSheet.create({ grow: { flex: 1 } });

const useStyles = makeStyles((p) => ({
  dark: { position: 'absolute', backgroundColor: 'rgba(0, 0, 0, 0.72)' },
  ring: { position: 'absolute', borderRadius: 22, borderWidth: 4, borderColor: p.brand },
  bubble: {
    ...chunky,
    position: 'absolute',
    left: space.m,
    right: space.m,
    backgroundColor: p.card,
    borderColor: p.brand,
    borderRadius: 22,
    padding: space.m,
    gap: 10,
  },
  count: { fontFamily: font.bold, color: p.muted, fontSize: 13 },
}));
