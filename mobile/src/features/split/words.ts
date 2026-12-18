/**
 * Words and small sums for picking a split (ADR 0047). Pure, tested without screens.
 *
 * Switching to a ready-made split is free; building your own is Lock In Pro. The plan
 * check's problems and tips come from the server in plain words; this file only names
 * things and edits the draft. No shame words, no missing-out words.
 */
import type { components } from '@/api/schema';
import type { SplitArea, SplitRead } from '@/api/endpoints';
import { routineLabel } from '@/features/plan/format';

type SessionKind = components['schemas']['SessionKind'];

/** Session order: big muscles first, arms last (ADR 0049: triceps and biceps apart). */
export const AREAS: readonly SplitArea[] = ['legs', 'chest', 'back', 'shoulders', 'triceps', 'biceps'];

export const AREA_NAMES: Record<SplitArea, string> = {
  legs: 'Legs',
  chest: 'Chest',
  back: 'Back',
  shoulders: 'Shoulders',
  triceps: 'Triceps',
  biceps: 'Biceps',
};

const SESSION_NAMES: Record<SessionKind, string> = {
  full_body: 'Full body',
  upper: 'Upper',
  lower: 'Lower',
  push: 'Push',
  pull: 'Pull',
  legs: 'Legs',
  bro_chest: 'Chest',
  bro_back: 'Back',
  bro_legs: 'Legs',
  bro_shoulders: 'Shoulders',
  bro_arms: 'Arms',
  circuit: 'Circuit',
  hiit: 'HIIT',
  steady_cardio: 'Cardio',
  long_cardio: 'Long cardio',
  easy_cardio: 'Walk',
  mobility: 'Mobility',
  custom: 'Your day',
};

const DAY_SHORT = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export const OURS_HINT = 'Picked from your goal, days and time';
export const BUILD_INTRO = 'Pick what each day trains. The app still picks the exercises, sets and progress.';
export const LOCKED_LINE = 'Building your own split is part of Lock In Pro. You can try it here for free.';
export const SWITCH_LINE =
  'Your plan starts a new block with this split, now. Your streak, XP, bests and buddy stay, and the weights you’ve earned carry over to the same exercises.';

/** "Upper · Lower · Full body · Upper · Lower". */
export function weekLine(sessions: readonly SessionKind[]): string {
  return sessions.map((s) => SESSION_NAMES[s]).join(' · ');
}

/** "Chest and triceps", or "Easy day". Same words as the server's day titles. */
export function dayLine(areas: readonly SplitArea[]): string {
  const names = AREAS.filter((a) => areas.includes(a)).map((a, i) => (i === 0 ? AREA_NAMES[a] : AREA_NAMES[a].toLowerCase()));
  if (names.length === 0) return 'Easy day';
  // Five or six areas, as on the server: fits the 40-character title.
  const missing = AREAS.filter((a) => !areas.includes(a));
  if (missing.length === 0) return 'Whole body';
  if (missing.length === 1) return missing[0] === 'legs' ? 'Upper body' : `Whole body, no ${AREA_NAMES[missing[0]!].toLowerCase()}`;
  if (names.length === 1) return names[0] ?? '';
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1] ?? ''}`;
}

/** "Mon · Chest and triceps", plus "· about 55 min" when the day's length is known. */
export function weekdayLine(weekday: number, title: string, minutes: number | null = null): string {
  const length = minutes === null ? '' : ` · about ${minutes} min`;
  return `${DAY_SHORT[weekday] ?? ''} · ${title}${length}`;
}

/** "60-minute workouts", or "no time limit" (ADR 0049). */
export function timeLabel(minutes: number | null): string {
  return minutes === null ? 'no time limit' : `${minutes}-minute workouts`;
}

/** Their time cuts some days: what happens, and what keeps every day whole. */
export function cutLine(theirs: number | null, fitsIn: number | null): string {
  const whole = fitsIn === null ? 'With no time limit' : `With ${fitsIn}-minute workouts`;
  return `Some days need more than your ${theirs ?? ''} minutes, so their last moves get cut. ${whole}, every day stays whole.`;
}

/** The sheet's buttons when their time cuts days: raise it (first), or keep it. */
export function timeButtons(verb: 'Save' | 'Switch', theirs: number | null, fitsIn: number | null): [string, string] {
  return [`${verb} with ${timeLabel(fitsIn)}`, `${verb} and keep ${theirs ?? ''} minutes`];
}

/** A ready-made option's hint: its week, and its longest day when that's longer than theirs. */
export function optionHint(
  option: { sessions: readonly SessionKind[]; longest_minutes: number | null; cut: boolean },
  theirs: number | null,
): string {
  const week = weekLine(option.sessions);
  if (!option.cut || option.longest_minutes === null) return week;
  return `${week} · days up to about ${option.longest_minutes} min (you picked ${theirs ?? ''})`;
}

/** Tap an area on a day: on, or off again. Easy day clears the day. Pure. */
export function toggleArea(days: SplitArea[][], day: number, area: SplitArea | 'easy'): SplitArea[][] {
  return days.map((areas, i) => {
    if (i !== day) return areas;
    if (area === 'easy') return [];
    const next = areas.includes(area) ? areas.filter((a) => a !== area) : [...areas, area];
    return AREAS.filter((a) => next.includes(a));
  });
}

export function sameDays(a: readonly SplitArea[][], b: readonly SplitArea[][] | null | undefined): boolean {
  if (!b || a.length !== b.length) return false;
  return a.every((day, i) => dayLine(day) === dayLine(b[i] ?? []));
}

/** Settings' row value: the routine of this block. */
export function settingsValue(read: Pick<SplitRead, 'current'> | undefined): string | undefined {
  return read?.current ? routineLabel(read.current) : undefined;
}

/** The line under "Build your own": saved or not, and Pro when free. */
export function ownHint(read: Pick<SplitRead, 'custom' | 'custom_fits' | 'pro' | 'days_per_week'>): string {
  const base = read.custom
    ? read.custom_fits
      ? `Saved · ${read.custom.filter((d) => d.length > 0).length} training days`
      : `Saved for ${read.custom.length} days · you train ${read.days_per_week} now`
    : 'Pick the areas for each day';
  return read.pro ? base : `${base} · Pro`;
}
