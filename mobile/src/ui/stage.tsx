/**
 * What a screen tells the tour (ui/tour.tsx, ADR 0061): where its things are and how to
 * scroll to them. Apart from the tour itself, because ui/kit.tsx `Screen` uses it too.
 */
import { type ComponentRef, createContext, type ReactNode, useContext } from 'react';
import { ScrollView, View } from 'react-native';

import type { SpotName } from '@/features/tour/words';

export type SpotView = ComponentRef<typeof View>;
type Scroller = ComponentRef<typeof ScrollView>;

/** One screen's spots and its scroll view. A plain object the tour reads when it needs it:
 * nothing redraws when it changes. */
export class Stage {
  private readonly spots = new Map<SpotName, SpotView>();
  private scroller: Scroller | null = null;
  private scrolled = 0;

  put(name: SpotName, view: SpotView | null) {
    if (view) this.spots.set(name, view);
    else this.spots.delete(name);
  }

  spot(name: SpotName): SpotView | undefined {
    return this.spots.get(name);
  }

  readonly setScroller = (view: Scroller | null) => {
    this.scroller = view;
  };

  readonly onScroll = (event: { nativeEvent: { contentOffset: { y: number } } }) => {
    this.scrolled = event.nativeEvent.contentOffset.y;
  };

  /** Move the body by this much (down: more than 0). */
  scrollBy(by: number) {
    this.scroller?.scrollTo({ y: Math.max(0, this.scrolled + by), animated: false });
  }
}

export const StageContext = createContext<Stage | null>(null);

/** Something a tour can point at. Outside a stage it's a plain wrapper. `grow`: its share of
 * a row, like `flex`. */
export function Spot({ name, children, grow }: { name: SpotName; children: ReactNode; grow?: number }) {
  const stage = useContext(StageContext);
  return (
    <View
      collapsable={false} // Android would leave a plain wrapper out, and there'd be nothing to measure
      style={grow === undefined ? null : { flex: grow }}
      ref={(view) => stage?.put(name, view)}
    >
      {children}
    </View>
  );
}

/** For the screen's own scroll view (ui/kit.tsx `Screen`), so a tour can scroll to a spot. */
export function useStageScroll() {
  const stage = useContext(StageContext);
  return stage ? { ref: stage.setScroller, onScroll: stage.onScroll, scrollEventThrottle: 32 } : null;
}
