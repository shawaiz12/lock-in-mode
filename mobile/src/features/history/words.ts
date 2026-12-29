/**
 * Words for deeper progress (ADR 0041): a lift's numbers, its bests, each block. Pure,
 * tested without screens. Numbers are the user's real ones, never rounded up.
 */
import type { BlockTrend, ExerciseHistory, ExerciseProgress } from '@/api/endpoints';
import { formatSeconds, kgText } from '@/features/plan/format';
import { thousands } from '@/features/xp/words';

export type Measure = ExerciseProgress['measure'];
type Best = ExerciseHistory['bests'][number];

/** 42.5 → "42.5", 40 → "40". */
function number(value: number): string {
  return Number.isInteger(value) ? String(value) : String(Math.round(value * 10) / 10);
}

/** Assisted machines (ADR 0058): the kg is help, so less is better. Everything else: more. */
export function isBetter(value: number, than: number, measure: Measure): boolean {
  return measure === 'help' ? value < than : value > than;
}

/** "42.5 kg", "20 kg help", "14 reps", "1 rep", "45 s", "1 min 30 s". */
export function valueText(value: number, measure: Measure): string {
  if (measure === 'weight') return `${number(value)} kg`;
  if (measure === 'help') return kgText(Math.round(value * 10) / 10, true);
  if (measure === 'seconds') return formatSeconds(Math.round(value));
  return `${number(value)} ${value === 1 ? 'rep' : 'reps'}`;
}

/** "40 → 45 kg" ("40 → 25 kg help") when it got better, "Best 14 reps" when it hasn't yet. */
export function changeLine(e: Pick<ExerciseProgress, 'first' | 'best' | 'measure'>): string {
  if (!isBetter(e.best, e.first, e.measure)) return `Best ${valueText(e.best, e.measure)}`;
  const unit = valueText(e.best, e.measure);
  // Same unit on both sides, said once: "8 → 14 reps". Holds can change unit (45 s → 1 min).
  if (e.measure === 'seconds') return `${valueText(e.first, e.measure)} → ${unit}`;
  return `${number(e.first)} → ${unit}`;
}

/** How much it grew, as a share of where it started: to pick the proudest line. */
export function gainOf(e: Pick<ExerciseProgress, 'first' | 'best' | 'measure'>): number {
  if (e.measure === 'help') return e.first > 0 ? (e.first - e.best) / e.first : 0;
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
  const values = history.points.map((p) => p.value);
  const top = history.measure === 'help' ? Math.min(...values) : Math.max(...values);
  if (!isBetter(top, first.value, history.measure)) return null;
  const gain = Math.abs(top - first.value);
  if (history.measure === 'help') return `Since your first workout: ${number(gain)} kg less help`;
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
