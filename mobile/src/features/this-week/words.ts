/**
 * Words and small choices for "This week" (ADR 0055): one week changed to the workouts that
 * fit, then the normal plan again. Pure, tested without screens.
 *
 * Tone: a busy week is normal. Nothing is "missed", nothing is lost, no excuses asked for.
 */
import type { components } from '@/api/schema';
import type { ThisWeek } from '@/api/endpoints';

type FitSplit = components['schemas']['FitSplit'];
type FittedWeek = components['schemas']['FittedWeekRead'];
type Option = components['schemas']['WeekOption'];

const SPLITS: Record<FitSplit, string> = {
  whats_left: 'What’s left this week',
  full_body: 'Full body',
  upper_lower: 'Upper / lower',
  push_pull_legs: 'Push pull legs',
  upper_lower_ppl: 'Upper / lower + push pull legs',
  bro_split: 'Bro split',
  strength_and_cardio: 'Strength + cardio',
  circuits_and_cardio: 'Circuits + cardio',
};

export const INTRO = 'A trip, exams, a wedding? Pick what fits. Your normal plan is back after it.';
export const WAITS = 'Anything you don’t get to waits for you. Nothing counts as missed.';

export const workoutsWord = (n: number): string => (n === 1 ? '1 workout' : `${n} workouts`);

/** The week tile on Home. */
export function tileLink(fitted: FittedWeek | null | undefined): string {
  return fitted ? 'Changed ›' : 'Change it ›';
}

/** Above a week's workouts on Home. */
export function weekLabel(week: number, fitted: FittedWeek | null | undefined): string {
  return fitted?.week === week ? `Week ${week} · changed for this week` : `Week ${week}`;
}

export function question(week: Pick<ThisWeek, 'next_week' | 'done'>): string {
  if (week.next_week) return 'How many workouts next week?';
  return week.done > 0 ? 'How many more this week?' : 'How many workouts this week?';
}

/** "2 done so far this week." Only when it changes the question. */
export function soFar(week: Pick<ThisWeek, 'next_week' | 'done'>): string | null {
  if (week.next_week) return 'This week is full, so this is about the next one.';
  return week.done > 0 ? `${workoutsWord(week.done)} done so far.` : null;
}

/** The number to show first: what they changed it to. An unchanged week starts empty, so
 * nobody "changes" their week to what it already was. */
export function startWith(week: Pick<ThisWeek, 'split' | 'planned' | 'done' | 'choices'>): number | null {
  if (week.split === null) return null;
  const left = week.planned - week.done;
  return week.choices.some((c) => c.workouts === left) ? left : null;
}

export function splitName(split: FitSplit): string {
  return SPLITS[split];
}

/** "Push · Pull · Legs · about 55 min each". */
export function optionHint(option: Option): string {
  const minutes = option.sessions.map((s) => s.minutes);
  const [least, most] = [Math.min(...minutes), Math.max(...minutes)];
  const time = option.sessions.length === 1 ? `about ${most} min` : most - least <= 5 ? `about ${most} min each` : `${least}–${most} min`;
  return `${option.sessions.map((s) => s.title).join(' · ')} · ${time}`;
}

/** What to know about the days, when it matters: a trip often means days in a row. */
export function spacingLine(option: Option): string | null {
  if (option.sessions.length < 2) return null;
  if (option.split === 'full_body') return 'Full body needs a rest day between workouts.';
  if (option.split === 'push_pull_legs' && option.sessions.length > 3) return null;
  if (option.split === 'push_pull_legs' || option.split === 'whats_left' || (option.split === 'upper_lower' && option.sessions.length === 2)) {
    return 'These can be done on days in a row.';
  }
  return null;
}

/** One workout alone doesn't keep the streak: say so before, kindly. */
export function streakNote(week: Pick<ThisWeek, 'done' | 'next_week'>, workouts: number, keepAt = 2): string | null {
  return week.done + workouts < keepAt ? 'One workout still moves you forward. A week counts for your streak from 2.' : null;
}
