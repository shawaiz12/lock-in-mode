/**
 * Words for deeper progress (ADR 0041): a lift's numbers, its bests, each block. Pure,
 * tested without screens. Numbers are the user's real ones, never rounded up.
 */
import type { BlockTrend, ExerciseHistory, ExerciseProgress } from '@/api/endpoints';
import { formatSeconds } from '@/features/plan/format';
import { thousands } from '@/features/xp/words';

export type Measure = ExerciseProgress['measure'];
type Best = ExerciseHistory['bests'][number];

/** 42.5 → "42.5", 40 → "40". */
function number(value: number): string {
  return Number.isInteger(value) ? String(value) : String(Math.round(value * 10) / 10);
}

/** "42.5 kg", "14 reps", "1 rep", "45 s", "1 min 30 s". */
export function valueText(value: number, measure: Measure): string {
  if (measure === 'weight') return `${number(value)} kg`;
  if (measure === 'seconds') return formatSeconds(Math.round(value));
  return `${number(value)} ${value === 1 ? 'rep' : 'reps'}`;
}

/** "40 → 45 kg" when it grew, "Best 14 reps" when it hasn't yet. */
export function changeLine(e: Pick<ExerciseProgress, 'first' | 'best' | 'measure'>): string {
  if (e.best <= e.first) return `Best ${valueText(e.best, e.measure)}`;
  const unit = valueText(e.best, e.measure);
  // Same unit on both sides, said once: "8 → 14 reps". Holds can change unit (45 s → 1 min).
  if (e.measure === 'seconds') return `${valueText(e.first, e.measure)} → ${unit}`;
  return `${number(e.first)} → ${unit}`;
}

/** How much it grew, as a share of where it started: to pick the proudest line. */
export function gainOf(e: Pick<ExerciseProgress, 'first' | 'best'>): number {
  return e.first > 0 ? (e.best - e.first) / e.first : e.best;
}

export function workoutsLine(count: number): string {
  return count === 1 ? '1 workout' : `${count} workouts`;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "12 Nov", on the phone's calendar. */
export function dayLabel(iso: string): string {
  const at = new Date(iso);
  return `${at.getDate()} ${MONTHS[at.getMonth()]}`;
}

/** A best as the finish screen said it: "14 reps (was 12 reps)". */
export function bestLine(best: Best): string {
  return `${valueText(best.value, best.kind)} (was ${valueText(best.previous, best.kind)})`;
}

/** "Since your first workout: +6 reps" — or null when there's only one workout. */
export function sinceFirstLine(history: Pick<ExerciseHistory, 'points' | 'measure'>): string | null {
  const [first] = history.points;
  if (!first || history.points.length < 2) return null;
  const top = Math.max(...history.points.map((p) => p.value));
  if (top <= first.value) return null;
  const gain = top - first.value;
  return `Since your first workout: +${valueText(gain, history.measure)}`;
}

/** "4 of 12 workouts · 31 sets · 2 new bests" */
export function blockLine(block: BlockTrend): string {
  const parts = [`${block.workouts} of ${block.workouts_planned} workouts`, `${thousands(block.sets)} sets`];
  if (block.volume_kg > 0) parts.push(`${thousands(block.volume_kg)} kg moved`);
  if (block.bests > 0) parts.push(block.bests === 1 ? '1 new best' : `${block.bests} new bests`);
  return parts.join(' · ');
}

export function blockTitle(block: BlockTrend): string {
  return block.current ? `Block ${block.block} · now` : `Block ${block.block}`;
}
