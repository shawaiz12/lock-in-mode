/**
 * Words and the draft for build-your-own finishers (ADR 0050). Pure, tested without screens.
 *
 * A finisher is a last push for the day's muscle: as many good reps as they can. Plain and
 * optional: no "you should", no missing-out words on the free screen.
 */
import type { FinishersRead } from '@/api/endpoints';

type Day = FinishersRead['days'][number];
export type Draft = Record<string, string>; // day key -> move slug; a day left out gets none

const DAY_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export const LOCKED_LINE = 'Your own finishers are part of Lock In Pro. You can look at every move for free.';
export const NONE = 'None';

/** "A last push for the day’s muscle: 2 sets of as many good reps as you can. About 4 min, counted in your workout time." */
export function intro(read: Pick<FinishersRead, 'sets' | 'minutes'>): string {
  const sets = read.sets === 1 ? '1 set' : `${read.sets} sets`;
  return `A last push for the day’s muscle: ${sets} of as many good reps as you can. About ${read.minutes} min, counted in your workout time.`;
}

/** "Mon, Thu · Upper body A". */
export function dayLabel(day: Pick<Day, 'weekdays' | 'title'>): string {
  const when = [...day.weekdays].sort((a, b) => a - b).map((d) => DAY_SHORT[d] ?? '').join(', ');
  return `${when} · ${day.title}`;
}

/** "The app’s pick: Push-up", or '' when nothing fits. */
export function appPickLine(day: Pick<Day, 'app_pick' | 'choices'>): string {
  const pick = day.choices.find((c) => c.slug === day.app_pick);
  return pick ? `The app’s pick: ${pick.name}` : '';
}

/** Their saved picks, as a draft. */
export function draftOf(read: Pick<FinishersRead, 'days'>): Draft {
  const draft: Draft = {};
  for (const day of read.days) if (day.move) draft[day.key] = day.move;
  return draft;
}

/** Tap a move on a day (null: none). Pure. */
export function pick(draft: Draft, key: string, slug: string | null): Draft {
  const next = { ...draft };
  if (slug === null) delete next[key];
  else next[key] = slug;
  return next;
}

export function sameDraft(a: Draft, b: Draft): boolean {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...keys].every((k) => a[k] === b[k]);
}

/** The player's coaching line: "Finisher: as many good reps as you can, stop with 1 left." */
export function coachLine(reserve: number | null, hold: boolean): string {
  if (hold) return 'Finisher: hold as long as you can with good form.';
  if (!reserve) return 'Finisher: as many good reps as you can.';
  return `Finisher: as many good reps as you can, stop with ${reserve} ${reserve === 1 ? 'rep' : 'reps'} left.`;
}
