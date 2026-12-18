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
import type { Buddy, BuddyChoice, SessionResult, Week } from '@/api/endpoints';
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

/** The exported drawing's name: "her-athletic-kept" (a Home mood, or the player's nod). */
export function artKey(who: BuddyChoice, buddy: Pick<Buddy, 'stage' | 'path'>, mood: Mood | 'nod'): string {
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

// --- celebrations (ADR 0039) ---------------------------------------------------------------

export type Moment = NonNullable<SessionResult['buddy']>;
export type Celebration = 'back' | 'stage' | 'level' | 'pump' | 'ready';

/**
 * The one moment the finish screen plays: only the biggest (bible §8, the ladder):
 * comeback > new stage (incl. the win-back) > level-up > new best > a calm, proud stand.
 * Confetti lives in the comeback, new stage and level-up drawings only.
 */
export function celebration(
  moment: Moment,
  levelUp: boolean,
  newBests: number,
  track: 'step' | 'done' | null = null,
): Celebration {
  if (moment.comeback) return 'back';
  if (moment.stage_after > moment.stage_before) return 'stage';
  // A skill track finished is as big as a level (ADR 0048); a step earned, a fist pump.
  if (levelUp || track === 'done') return 'level';
  if (track === 'step' || newBests > 0) return 'pump';
  return 'ready';
}

/** The drawing for it. A new stage is drawn FROM the body before (its flash swaps them). */
export function celebrationArt(who: BuddyChoice, moment: Moment, kind: Celebration): string {
  const stage = kind === 'stage' ? moment.stage_before : moment.stage_after;
  return `${who}-${bodyFor({ stage, path: moment.path })}-${kind}`;
}

const STAGE_LINE: Record<number, string> = {
  2: 'Athletic · 4 kept weeks. That’s consistency.',
  3: 'Buff · 12 kept weeks. That’s consistency.',
};
const BACK_AGAIN: Record<number, string> = {
  2: 'Athletic again. That’s muscle memory.',
  3: 'Buff again. That’s muscle memory.',
};

/** The line under the big moments. Never names a gap, a drop or a body (bible §2, §9). */
export function celebrationLines(moment: Moment, kind: Celebration): string[] {
  if (kind === 'back') {
    return ['Welcome back. That’s the hardest one done.', 'Your next workouts start a little easier and build back up.'];
  }
  if (kind === 'stage') {
    const line = (moment.won_back ? BACK_AGAIN : STAGE_LINE)[moment.stage_after];
    return line ? [line] : [];
  }
  return [];
}

/** The set-tick nod plays on the last set of each exercise only (his pick: the player stays
 * calm). Warm-ups, cool-downs and practice sets don't nod. */
export function nodsAfter(item: { set: number; sets: number; kind: string; part: string }): boolean {
  return item.kind !== 'practice' && item.set === item.sets && (item.part === 'main' || item.part === 'finisher');
}

/** What a screen reader hears for the finish screen's moment. */
export function celebrationLabel(who: BuddyChoice, kind: Celebration): string {
  const doing: Record<Celebration, string> = {
    back: 'getting back up, lacing up and cheering',
    stage: 'a new stage: jumping and cheering',
    level: 'jumping and cheering',
    pump: 'a fist pump',
    ready: 'standing proud',
  };
  return `${buddyName(who)}, ${doing[kind]}`;
}
