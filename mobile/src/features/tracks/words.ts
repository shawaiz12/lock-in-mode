/**
 * Words for skill tracks (ADR 0048). Pure, tested without screens.
 *
 * Real progress first: the step they're on, the target, and how close they are ("1 of 2
 * workouts at 12 reps"). Never a countdown, never "you're behind". Done is said once, big.
 */
import type { SkillTrack, TrackMoment, TracksRead } from '@/api/endpoints';

type Track = TracksRead['tracks'][number];
type Step = Track['steps'][number];

export const TRACK_NAMES: Record<SkillTrack, string> = {
  pull_up: 'First pull-up',
  push_up: 'First push-up',
  handstand_push_up: 'Handstand push-up',
};

const SHORT: Record<SkillTrack, string> = {
  pull_up: 'Pull-up track',
  push_up: 'Push-up track',
  handstand_push_up: 'Handstand track',
};

export const TRACKS_INTRO =
  'Steps to one move. Your current step starts the workouts that train it: 2 sets. Hit the target in 2 workouts and the next step opens.';
export const LOCKED_LINE = 'Skill tracks are part of Lock In Pro. You can look at every track for free.';
export const TWO_RUNNING = 'Two tracks are running. Stop one to start this one.';

/** "12 reps" or "30 s". */
export function target(step: Pick<Step, 'reps' | 'seconds'>): string {
  return step.seconds !== null ? `${step.seconds} s` : `${step.reps ?? 0} reps`;
}

/** "2 × 12 reps". */
export function targetLine(step: Pick<Step, 'reps' | 'seconds' | 'sets'>): string {
  return `${step.sets} × ${target(step)}`;
}

export function currentStep(track: Track): Step | undefined {
  return track.steps.find((s) => s.slug === track.step);
}

/** Where they are: "Step 2 of 4 · Incline push-up · 1 of 2 workouts at 12 reps". */
export function progressLine(track: Track): string {
  if (track.done_at) return `Done · ${track.steps[track.steps.length - 1]?.name ?? ''}`;
  const step = currentStep(track);
  if (!step || track.step_number === null) return `${track.steps.length} steps`;
  const head = `Step ${track.step_number} of ${track.steps.length} · ${step.name}`;
  return track.active ? `${head} · ${track.hits} of ${track.hits_needed} workouts at ${target(step)}` : `${head} · stopped`;
}

/** The pill on a track's sets in the player: "Push-up track · aim for 12 reps". */
export function playerPill(track: SkillTrack, row: { reps_max: number | null; seconds: number | null }): string {
  const aim = row.seconds !== null ? `${row.seconds} s` : `${row.reps_max ?? 0} reps`;
  return `${SHORT[track]} · aim for ${aim} on both sets`;
}

/** The finish screen: a step earned, or the track done. */
export function momentLines(moment: TrackMoment): { title: string; line: string } {
  if (moment.done) {
    return {
      title: `${TRACK_NAMES[moment.track]}: done`,
      line: `${moment.step_from.name}, ${target(moment.step_from)} twice. That’s the move. It’s yours.`,
    };
  }
  return {
    title: `Step ${moment.step_number} of ${moment.steps} unlocked`,
    line: `${moment.step_to?.name ?? ''} is next: ${moment.step_to ? targetLine(moment.step_to) : ''}.`,
  };
}

/** Settings' row value. */
export function settingsValue(read: TracksRead | undefined): string | undefined {
  if (!read) return undefined;
  const running = read.tracks.filter((t) => t.active);
  if (running.length === 0) return 'None running';
  return running.map((t) => `${SHORT[t.track].replace(' track', '')} · step ${t.step_number ?? 1}`).join(', ');
}

/** How many are running (for "Two tracks are running"). */
export function running(read: TracksRead): number {
  return read.tracks.filter((t) => t.active).length;
}
