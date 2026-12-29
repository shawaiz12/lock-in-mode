/**
 * The geometry of a lift's graph (ADR 0041): values → points inside a box. Pure, so the
 * maths is tested without drawing. The screen hands the result to react-native-svg.
 * Unity: like filling a LineRenderer's positions from data before it draws.
 */

export type Box = { width: number; height: number; pad: number };
export type Dot = { x: number; y: number; value: number };

/** Each value as a dot, oldest on the left, the best at the top. A flat line (or one
 * workout) sits in the middle rather than on an edge. The y range starts a little below
 * the lowest value, so small gains still look like gains without faking a zero.
 * `lowIsBest`: help on an assisted machine, where the line climbs as the kg goes down. */
export function dots(values: number[], box: Box, lowIsBest = false): Dot[] {
  if (values.length === 0) return [];
  const inner = { w: box.width - box.pad * 2, h: box.height - box.pad * 2 };
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = high - low;
  return values.map((value, i) => {
    const x = values.length === 1 ? box.width / 2 : box.pad + (inner.w * i) / (values.length - 1);
    const y = span === 0 ? box.height / 2 : box.pad + inner.h * (lowIsBest ? value - low : high - value) / span;
    return { x: round(x), y: round(y), value };
  });
}

/** An SVG path through the dots: "M x y L x y ...". */
export function linePath(points: Dot[]): string {
  return points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x} ${p.y}`).join(' ');
}

/** Bars for the block trends: each value's height in a box, the tallest filling it. */
export function barHeights(values: number[], height: number): number[] {
  const top = Math.max(0, ...values);
  return values.map((v) => (top === 0 ? 0 : round((v / top) * height)));
}

function round(n: number): number {
  return Math.round(n * 10) / 10;
}
