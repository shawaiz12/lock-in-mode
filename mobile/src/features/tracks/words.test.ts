import type { TracksRead } from '@/api/endpoints';
import { celebration } from '@/features/buddy/words';
import { momentLines, playerPill, progressLine, running, settingsValue, target, targetLine } from '@/features/tracks/words';

type Track = TracksRead['tracks'][number];

const STEPS = [
  { slug: 'wall-push-up', name: 'Wall push-up', reps: 15, seconds: null, sets: 2 },
  { slug: 'incline-push-up', name: 'Incline push-up', reps: 12, seconds: null, sets: 2 },
  { slug: 'knee-push-up', name: 'Knee push-up', reps: 12, seconds: null, sets: 2 },
  { slug: 'push-up', name: 'Push-up', reps: 8, seconds: null, sets: 2 },
];
const PUSH: Track = {
  track: 'push_up',
  steps: STEPS,
  why_not: null,
  active: true,
  step: 'incline-push-up',
  step_number: 2,
  hits: 1,
  hits_needed: 2,
  done_at: null,
};

it('targets in plain words', () => {
  expect(target({ reps: 12, seconds: null })).toBe('12 reps');
  expect(target({ reps: null, seconds: 30 })).toBe('30 s');
  expect(targetLine({ reps: 12, seconds: null, sets: 2 })).toBe('2 × 12 reps');
});

it('where they are, how close, and done', () => {
  expect(progressLine(PUSH)).toBe('Step 2 of 4 · Incline push-up · 1 of 2 workouts at 12 reps');
  expect(progressLine({ ...PUSH, active: false })).toBe('Step 2 of 4 · Incline push-up · stopped');
  expect(progressLine({ ...PUSH, step: null, step_number: null, active: false })).toBe('4 steps');
  expect(progressLine({ ...PUSH, step: 'push-up', done_at: '2026-12-18T10:00:00Z', active: false })).toBe('Done · Push-up');
});

it('the player pill says the aim', () => {
  expect(playerPill('push_up', { reps_max: 12, seconds: null })).toBe('Push-up track · aim for 12 reps on both sets');
  expect(playerPill('pull_up', { reps_max: null, seconds: 30 })).toBe('Pull-up track · aim for 30 s on both sets');
});

it('the finish screen: a step earned, or the track done', () => {
  const step = { track: 'push_up' as const, step_from: STEPS[1]!, step_to: STEPS[2]!, step_number: 3, steps: 4, done: false };
  expect(momentLines(step)).toEqual({ title: 'Step 3 of 4 unlocked', line: 'Knee push-up is next: 2 × 12 reps.' });
  const done = { ...step, step_from: STEPS[3]!, step_to: null, step_number: 4, done: true };
  expect(momentLines(done)).toEqual({ title: 'First push-up: done', line: 'Push-up, 8 reps twice. That’s the move. It’s yours.' });
});

it('Settings and the count of running tracks', () => {
  const read: TracksRead = { tracks: [PUSH, { ...PUSH, track: 'pull_up', active: false }], pro: true, max_active: 2 };
  expect(settingsValue(read)).toBe('Push-up · step 2');
  expect(running(read)).toBe(1);
  expect(settingsValue({ ...read, tracks: [] })).toBe('None running');
});

it('the buddy: a step is a fist pump, a finished track as big as a level', () => {
  const moment = { buddy: 'him' as const, path: 'lean' as const, stage_before: 1, stage_after: 1, won_back: false, comeback: false };
  expect(celebration(moment, false, 0, 'step')).toBe('pump');
  expect(celebration(moment, false, 0, 'done')).toBe('level');
  expect(celebration(moment, false, 0)).toBe('ready');
  expect(celebration({ ...moment, stage_after: 2 }, false, 0, 'done')).toBe('stage'); // a new stage still wins
});
