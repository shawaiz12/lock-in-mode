/**
 * Playing the buddy's keyframes (ADR 0038). Pure maths, no React: the same rules as the
 * rig's `sample()` in art/character/chibi_anim.py, so the app moves exactly like the canvas.
 *
 * These run as worklets on the UI thread (Reanimated), so they only use plain numbers and
 * arrays. .NET: like an AnimationCurve.Evaluate(t) plus a Matrix3x2 builder.
 */
import type { Frame, Pose, Track } from './types';

/** The layer's pose at `t` seconds: linear between keyframes, eased in and out. */
export function sample(track: Track, t: number): Pose {
  'worklet';
  const [dur, delay, frames] = track;
  const into = (((t - delay) % dur) + dur) % dur; // JS % keeps the sign: wrap negatives
  const pct = (into / dur) * 100;
  for (let i = 0; i < frames.length - 1; i += 1) {
    const a = frames[i] as Frame;
    const b = frames[i + 1] as Frame;
    if (a[0] <= pct && pct <= b[0]) {
      const k = b[0] === a[0] ? 0 : (pct - a[0]) / (b[0] - a[0]);
      const e = 0.5 - 0.5 * Math.cos(Math.PI * k);
      return [
        a[1] + (b[1] - a[1]) * e,
        a[2] + (b[2] - a[2]) * e,
        a[3] + (b[3] - a[3]) * e,
        a[4] + (b[4] - a[4]) * e,
        a[5] + (b[5] - a[5]) * e,
        a[6] + (b[6] - a[6]) * e,
      ];
    }
  }
  const last = frames[frames.length - 1] as Frame;
  return [last[1], last[2], last[3], last[4], last[5], last[6]];
}

/**
 * The pose as an SVG matrix [a, b, c, d, e, f], turning on the pivot (ox, oy):
 * translate(ox + tx, oy + ty) · rotate(r) · scale(sx, sy) · translate(-ox, -oy),
 * the same as CSS `transform-origin: ox oy; transform: translate rotate scale`.
 */
/** An SVG matrix [a, b, c, d, e, f]. */
export type Matrix = [number, number, number, number, number, number];

export function matrix(pose: Pose, ox: number, oy: number): Matrix {
  'worklet';
  const [tx, ty, r, sx, sy] = pose;
  const rad = (r * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const a = cos * sx;
  const b = sin * sx;
  const c = -sin * sy;
  const d = cos * sy;
  return [a, b, c, d, ox + tx - (a * ox + c * oy), oy + ty - (b * ox + d * oy)];
}
