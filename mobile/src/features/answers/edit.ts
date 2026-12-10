/**
 * "Change my answers" (ADR 0043): which onboarding answers can change later, how each one
 * reads in the list, and what changed. Plain functions, no React.
 *
 * Everything the onboarding asked, except training history: that set the level, and after
 * onboarding only moving up changes the level (ADR 0022). The level, the split choices
 * on Home and anything else not asked here are sent back as they are.
 * .NET: a view model with a mapper to the request DTO and an IsDirty check.
 */
import type { Profile, ProfileWrite } from '@/api/endpoints';
import {
  type Answers,
  type BodyLimit,
  EQUIPMENT,
  GOALS,
  type HomeEquipment,
  LIMITS,
  type SessionMinutes,
  type StepId,
} from '@/features/onboarding/flow';

/** The questions that can be changed, in the onboarding's order. */
export type EditStep = Exclude<StepId, 'history'>;
export const EDIT_STEPS: readonly EditStep[] = ['goal', 'where', 'days', 'time', 'limits'];

/** The row titles in the list (the questions themselves are the onboarding's). */
export const ROW_TITLES: Record<EditStep, string> = {
  goal: 'Goal',
  where: 'Where you train',
  days: 'Days a week',
  time: 'Time per workout',
  limits: 'Train around',
};

/** The profile as onboarding answers, so the same question screens can edit them. */
export function fromProfile(profile: Profile): Answers {
  const home = profile.location === 'home';
  return {
    goal: profile.goal,
    location: profile.location,
    equipment: home ? (profile.equipment.filter((e) => e !== 'gym') as HomeEquipment[]) : [],
    quiet: home && profile.women_home_track,
    days: profile.days_per_week,
    minutes: (profile.minutes_per_session ?? null) as SessionMinutes | null,
    limits: [...profile.limits] as BodyLimit[],
  };
}

/** What to send: only the answers asked here. Everything else is kept from the profile
 * the server has now (`saveProfileChanges` reads it fresh). */
export function toChanges(answers: Answers): Omit<Partial<ProfileWrite>, 'level'> {
  const home = answers.location === 'home';
  return {
    goal: answers.goal,
    location: answers.location,
    equipment: home ? answers.equipment : [],
    women_home_track: home && answers.quiet,
    days_per_week: answers.days,
    minutes_per_session: answers.minutes,
    limits: answers.limits,
  };
}

const sorted = <T>(values: readonly T[]) => [...values].map(String).sort().join(',');

/** Which rows differ from what's saved. Order doesn't matter in the lists. */
export function changedSteps(before: Answers, after: Answers): EditStep[] {
  const differs: Record<EditStep, boolean> = {
    goal: before.goal !== after.goal,
    where:
      before.location !== after.location ||
      sorted(before.equipment) !== sorted(after.equipment) ||
      before.quiet !== after.quiet,
    days: before.days !== after.days,
    time: before.minutes !== after.minutes,
    limits: sorted(before.limits) !== sorted(after.limits),
  };
  return EDIT_STEPS.filter((step) => differs[step]);
}

/** "Knees", "Knees and Back", "Knees, Back and Shoulders". */
function list(labels: string[]): string {
  if (labels.length <= 1) return labels.join('');
  return `${labels.slice(0, -1).join(', ')} and ${labels[labels.length - 1]}`;
}

/** The value shown on each row, e.g. "Home · Dumbbells and Bands". */
export function rowValue(step: EditStep, answers: Answers): string {
  switch (step) {
    case 'goal':
      return GOALS.find((g) => g.value === answers.goal)?.label ?? 'Not set';
    case 'where': {
      if (answers.location !== 'home') return 'Gym';
      const kit = EQUIPMENT.filter((e) => answers.equipment.includes(e.value)).map((e) => e.label);
      if (answers.quiet) kit.push('Quiet');
      return kit.length > 0 ? `Home · ${list(kit)}` : 'Home · No equipment';
    }
    case 'days':
      return answers.days === undefined ? 'Not set' : `${answers.days} days`;
    case 'time':
      return answers.minutes === undefined ? 'Not set' : answers.minutes === null ? 'No limit' : `${answers.minutes} min`;
    default: {
      const areas = LIMITS.filter((l) => answers.limits.includes(l.value)).map((l) => l.label);
      return areas.length > 0 ? list(areas) : 'Nothing';
    }
  }
}

/** The Settings row's value: what the plan is built around, at a glance. */
export function summary(profile: Profile): string {
  const answers = fromProfile(profile);
  return `${rowValue('goal', answers)} · ${rowValue('days', answers)}`;
}

/** The one line before saving. True for both kinds of rebuild: a touched plan ends and a
 * fresh block starts; an untouched one is rebuilt in place (ADR 0017). Saved weights and
 * reps belong to the exercise, so they carry over (ADR 0019). */
export const REBUILD_LINE =
  'Your plan is rebuilt for these answers, starting now. Your streak, XP, bests and buddy stay, and the weights and reps you’ve earned carry over to the same exercises.';
