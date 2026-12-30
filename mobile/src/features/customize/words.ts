/**
 * Who may change a workout, in words (ADR 0061). Pure, tested without screens.
 *
 * Pro: always. Free: one workout a month, and in that workout anything. The ways out of an
 * exercise ("This hurts", "Show another") are free and said here too, so nobody standing at a
 * taken machine thinks the only way on is to pay.
 */
import type { Customizing } from '@/api/endpoints';

/** pro · mine: this workout is open for changes · left: the month's change is still to use ·
 * used: another workout had it · unknown: not loaded (first open without signal): the server decides. */
export type Right = 'pro' | 'mine' | 'left' | 'used' | 'unknown';

/** `today`: the phone's date, "2027-01-03". A copy saved last month doesn't count: the new
 * month's change is there, also without signal. */
export function rightTo(read: Customizing | undefined, workoutId: string, today: string): Right {
  if (!read) return 'unknown';
  if (read.pro) return 'pro';
  if (today >= read.next_on) return 'left';
  if (read.workout_ids.includes(workoutId)) return 'mine';
  // A copy saved by an app from before ADR 0062 has no `free_used`.
  return (read.free_used ?? read.workout_ids.length > 0) ? 'used' : 'left';
}

/** They just used the month's change on this workout: known on the phone at once, so another
 * workout doesn't offer it again before the server answers. */
export function afterUse(now: Customizing | undefined, workoutId: string): Customizing | undefined {
  if (!now || now.pro || now.workout_ids.includes(workoutId)) return now;
  return { ...now, free_used: true, workout_ids: [...now.workout_ids, workoutId] };
}

/** The phone's own date as the server writes dates. */
export function localDay(now: Date): string {
  const two = (n: number) => String(n).padStart(2, '0');
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

/** "1 February" */
export function dayName(iso: string): string {
  const [, month, day] = iso.split('-').map(Number);
  return `${day} ${MONTHS[(month ?? 1) - 1]}`;
}

/** The small tag on a button: nothing for who can just do it. */
export function tagFor(right: Right): string | undefined {
  if (right === 'left') return '1 free';
  return right === 'used' ? 'Pro' : undefined;
}

export const ASK = {
  title: 'Use this month’s free change?',
  line: 'Free includes one changed workout a month. Pick this one, and you can change anything in it, as often as you like.',
  yes: 'Change this workout',
  no: 'Not this one',
} as const;

export const USED = {
  title: 'You changed a workout this month',
  next: (nextOn: string) => `Your next free change is on ${dayName(nextOn)}. With Lock In Pro you can change every workout.`,
  free: '“Show another” and “This hurts: swap it” are always free: tap “Swap exercise” while you train.',
  pro: 'See Lock In Pro ›',
  no: 'Not now',
} as const;

/** On the edit screen, for a free account. */
export function editLine(right: Right): string | null {
  if (right === 'left') return 'This is your free change for this month. Undo it before you start and you get it back.';
  return right === 'mine' ? 'This workout is open for changes: change it as often as you like.' : null;
}
