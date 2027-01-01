/**
 * Playing the buddy's keyframes (ADR 0038, 0064). Pure maths, no React: the same rules as
 * the rig's `sample()` in art/character/chibi_anim.py, so the app moves exactly like the
 * canvas.
 *
 * The phone's own animation engine plays them, without asking JavaScript for every frame.
 * It only knows straight lines between points, so `curve()` turns a layer's eased keyframes
 * into enough points to look the same.
 * .NET/Unity: like baking an AnimationCurve into a clip.
 */
import type { BuddyArt, Frame, Pose, Track } from './types';

/** The layer's pose at `t` seconds: linear between keyframes, eased in and out. */
export function sample(track: Track, t: number): Pose {
  const [dur, delay, frames] = track;
  const into = (((t - delay) % dur) + dur) % dur; // JS % keeps the sign: wrap negatives
  return poseAt(frames, (into / dur) * 100);
}

function poseAt(frames: Frame[], pct: number): Pose {
  for (let i = 0; i < frames.length - 1; i += 1) {
    const a = frames[i] as Frame;
    const b = frames[i + 1] as Frame;
    if (a[0] <= pct && pct <= b[0]) {
      const k = b[0] === a[0] ? 0 : (pct - a[0]) / (b[0] - a[0]);
      const e = 0.5 - 0.5 * Math.cos(Math.PI * k);
      return [1, 2, 3, 4, 5, 6].map((j) => (a[j] as number) + ((b[j] as number) - (a[j] as number)) * e) as Pose;
    }
  }
  return (frames[frames.length - 1] as Frame).slice(1) as Pose;
}

/** Points between two keyframes: with 8, the easing is off by less than 1% of the move. */
const STEPS = 8;
/** Just before a loop starts over: the two ends needn't be the same pose. */
const EDGE = 1e-5;

/** `at`: moments of the clock, 0 to 1. `poses`: the pose at each. */
export type Curve = { at: number[]; poses: Pose[] };

/**
 * A layer's keyframes along a clock that runs from 0 to 1.
 * A loop's clock takes the layer's own `dur` seconds and starts over. A one-shot's takes
 * `length` seconds for the whole drawing: a layer waits on its first frame until its delay is
 * over, and stays on its last.
 */
export function curve(track: Track, length?: number): Curve {
  const [dur, delay, frames] = track;
  const once = length !== undefined;
  const clock = length ?? dur;
  const moments = new Set([0, 1]);
  const add = (pct: number) => {
    const at = (delay + (pct / 100) * dur) / clock;
    moments.add(once ? Math.min(at, 1) : at % 1);
  };
  frames.forEach((a, i) => {
    add(a[0]);
    const b = frames[i + 1];
    if (!b || a.every((v, j) => j === 0 || v === b[j])) return; // holds still: no points needed
    for (let s = 1; s < STEPS; s += 1) add(a[0] + ((b[0] - a[0]) * s) / STEPS);
  });
  const again = (delay / clock) % 1;
  if (!once && again > EDGE) moments.add(again - EDGE);
  const at = [...moments].sort((x, y) => x - y);
  return {
    at,
    poses: at.map((m) => {
      if (once) return poseAt(frames, Math.min(Math.max((m * clock - delay) / dur, 0), 1) * 100);
      // The clock's end is the moment before it starts over.
      return sample(track, m === 1 ? clock - EDGE : m * clock);
    }),
  };
}

/** How long a one-shot runs: its longest layer. */
export function lengthOf(art: BuddyArt): number {
  return Math.max(0, ...Object.values(art.layers).map(([dur, delay]) => dur + delay));
}
