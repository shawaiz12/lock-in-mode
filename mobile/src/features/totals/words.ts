/**
 * Lifetime totals (ADR 0053): numbers that only go up. Pure, tested without screens.
 * Real counts, said plainly. Nothing here can be lost, so nothing here warns.
 */
import type { components } from '@/api/schema';
import { thousands } from '@/features/xp/words';

type Totals = components['schemas']['TotalsRead'];
type Lifetime = components['schemas']['LifetimeMoment'];

/** ["23", "workouts"], ["1,412", "sets"], ["9", "weeks kept"]. */
export function totalsParts(t: Totals): [value: string, word: string][] {
  return [
    [thousands(t.workouts), t.workouts === 1 ? 'workout' : 'workouts'],
    [thousands(t.sets), t.sets === 1 ? 'set' : 'sets'],
    [thousands(t.weeks_kept), t.weeks_kept === 1 ? 'week kept' : 'weeks kept'],
  ];
}

export function totalsLabel(t: Totals): string {
  return `All time: ${totalsParts(t).map((part) => part.join(' ')).join(', ')}`;
}

/** The finish screen. "so far": the label above it already says which workout of the block. */
export function lifetimeLine({ workout_number: n, milestone }: Lifetime): string {
  if (n === 1) return 'Your first workout is locked in.';
  return milestone ? `${thousands(n)} workouts locked in.` : `${thousands(n)} workouts locked in so far.`;
}

export const MILESTONE_LINE = 'Nobody can take that back. It only goes up from here.';
