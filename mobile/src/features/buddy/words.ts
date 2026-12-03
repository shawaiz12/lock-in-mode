/**
 * What the buddy shows and says on Home (ADR 0038, character bible §2 and §9).
 *
 * The mood comes from the week the Home ring already shows (offline workouts included), so
 * the buddy and the ring always agree:
 *   kept    this week has 2+ workouts: the mug, his earned reward (bible rule 2)
 *   asleep  last week wasn't kept and nothing's trained yet this week: resting, never sad
 *   ready   everything else
 *
 * Name rules (bible §9): the name only in celebrations and calm rest copy; never "misses
 * you", "is sad", "is waiting"; no body or weight words, ever.
 */
import type { Buddy, BuddyChoice, Week } from '@/api/endpoints';
import { bubbleLine } from '@/features/week/words';

export type Mood = 'ready' | 'kept' | 'asleep';
export type Body = 'slim' | 'chubby' | 'athletic' | 'buff';

export function moodFor(week: Pick<Week, 'done' | 'keep_at' | 'last_week'>): Mood {
  if (week.done >= week.keep_at) return 'kept';
  if (week.done === 0 && (week.last_week === 'missed' || week.last_week === 'frozen')) return 'asleep';
  return 'ready';
}

export function bodyFor(buddy: Pick<Buddy, 'stage' | 'path'>): Body {
  if (buddy.stage >= 3) return 'buff';
  if (buddy.stage === 2) return 'athletic';
  return buddy.path === 'chubby' ? 'chubby' : 'slim';
}

/** The exported drawing's name: "her-athletic-kept". */
export function artKey(who: BuddyChoice, buddy: Pick<Buddy, 'stage' | 'path'>, mood: Mood): string {
  return `${who}-${bodyFor(buddy)}-${mood}`;
}

export function buddyName(who: BuddyChoice): string {
  return who === 'her' ? 'Ms. Locked-In' : 'Mr. Locked-In';
}

/** The speech bubble. Asleep is the one calm line that uses the name (bible §9). */
export function moodLine(mood: Mood, week: Pick<Week, 'done' | 'keep_at' | 'kept'>): string {
  return mood === 'asleep' ? 'Locked-In’s resting. Ready when you are.' : bubbleLine(week);
}

/** What a screen reader hears for the picture. */
export function figureLabel(who: BuddyChoice, mood: Mood): string {
  const doing = mood === 'kept' ? 'enjoying a hot drink' : mood === 'asleep' ? 'resting' : 'ready to train';
  return `${buddyName(who)}, ${doing}`;
}
