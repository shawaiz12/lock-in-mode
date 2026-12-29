/** Words for past workouts (ADR 0056). Pure, tested without screens. Real numbers only. */
import type { PastExercise, PastSet, PastWorkout, PastWorkoutDetail } from '@/api/endpoints';
import { valueText } from '@/features/history/words';
import { formatSeconds, kgText } from '@/features/plan/format';
import { thousands } from '@/features/xp/words';

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "Mon 28 Dec", on the phone's calendar. Another year is said: "Mon 28 Dec 2026". */
export function pastDay(iso: string, now: Date = new Date()): string {
  const at = new Date(iso);
  const day = `${DAYS[at.getDay()]} ${at.getDate()} ${MONTHS[at.getMonth()]}`;
  return at.getFullYear() === now.getFullYear() ? day : `${day} ${at.getFullYear()}`;
}

/** The numbers of a workout: ["48", "min"], ["16", "sets"], ["4,250", "kg lifted"]. No
 * time when it was left open for hours; no kg when nothing had a weight. */
export function pastNumbers(w: Pick<PastWorkout, 'minutes' | 'sets' | 'volume_kg'>): [value: string, word: string][] {
  const numbers: [string, string][] = [];
  if (w.minutes !== null) numbers.push([thousands(w.minutes), 'min']);
  numbers.push([thousands(w.sets), w.sets === 1 ? 'set' : 'sets']);
  if (w.volume_kg > 0) numbers.push([thousands(Math.round(w.volume_kg)), 'kg lifted']);
  return numbers;
}

/** "48 min · 16 sets · 4,250 kg lifted" */
export function pastLine(w: Pick<PastWorkout, 'minutes' | 'sets' | 'volume_kg'>): string {
  return pastNumbers(w).map((part) => part.join(' ')).join(' · ');
}

/** "40 kg × 8", "40 kg help × 8" (assisted), "12 reps", "45 s", "10 kg × 45 s". */
export function setText(s: Pick<PastSet, 'reps' | 'weight_kg' | 'seconds'>, assisted?: boolean): string {
  const parts: string[] = [];
  if (s.reps !== null) parts.push(s.weight_kg !== null ? String(s.reps) : `${s.reps} ${s.reps === 1 ? 'rep' : 'reps'}`);
  if (s.seconds !== null) parts.push(formatSeconds(s.seconds));
  const done = parts.join(' · ');
  return s.weight_kg !== null ? `${kgText(s.weight_kg, assisted)} × ${done}` : done;
}

/** "Bench press: 42.5 kg (was 40 kg)", under the label "New best". */
export function bestText(best: PastWorkoutDetail['new_bests'][number]): string {
  return `${best.exercise.name}: ${valueText(best.value, best.kind)} (was ${valueText(best.previous, best.kind)})`;
}

/** Which numbers to offer when fixing a set: what it has, and kg for weighted moves. */
export function fieldsOf(exercise: Pick<PastExercise, 'weighted'>, set: PastSet) {
  return {
    reps: set.reps !== null,
    weight: exercise.weighted || set.weight_kg !== null,
    seconds: set.seconds !== null,
  };
}

/** Said where a number is fixed, so nobody wonders what else changes. */
export const FIX_LINE = 'Your bests, graphs and next weight follow. XP and your streak stay as you earned them.';
