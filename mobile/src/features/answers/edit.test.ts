import type { Profile } from '@/api/endpoints';
import { EMPTY_ANSWERS } from '@/features/onboarding/flow';

import { changedSteps, EDIT_STEPS, fromProfile, rowValue, summary, toChanges } from './edit';

const PROFILE = {
  goal: 'build_muscle',
  level: 'some_experience',
  location: 'home',
  equipment: ['pull_up_bar', 'dumbbells'],
  limits: ['knees'],
  days_per_week: 3,
  minutes_per_session: null,
  women_home_track: true,
  prefers_bro_split: true,
  shoulder_day: 'legs',
  obstacles: [],
} as unknown as Profile;

describe('fromProfile / toChanges', () => {
  it('turns the profile into onboarding answers and back, without the level', () => {
    const answers = fromProfile(PROFILE);
    expect(answers).toEqual({
      goal: 'build_muscle',
      location: 'home',
      equipment: ['pull_up_bar', 'dumbbells'],
      quiet: true,
      days: 3,
      minutes: null,
      limits: ['knees'],
    });
    const changes = toChanges(answers);
    expect(changes).not.toHaveProperty('level');
    expect(changes).not.toHaveProperty('prefers_bro_split'); // kept from the server's copy
    expect(changes).toEqual({
      goal: 'build_muscle',
      location: 'home',
      equipment: ['pull_up_bar', 'dumbbells'],
      women_home_track: true,
      days_per_week: 3,
      minutes_per_session: null,
      limits: ['knees'],
    });
  });

  it('a gym user never sends home kit or quiet workouts', () => {
    const gym = { ...fromProfile(PROFILE), location: 'gym' as const };
    expect(toChanges(gym)).toMatchObject({ location: 'gym', equipment: [], women_home_track: false });
  });
});

describe('changedSteps', () => {
  const saved = fromProfile(PROFILE);

  it('nothing changed', () => {
    expect(changedSteps(saved, { ...saved })).toEqual([]);
  });

  it('lists the rows that differ, in the list’s order; list order doesn’t count', () => {
    const after = {
      ...saved,
      limits: [],
      days: 4,
      equipment: ['dumbbells', 'pull_up_bar'] as typeof saved.equipment, // same kit, new order
    };
    expect(changedSteps(saved, after)).toEqual(['days', 'limits']);
    expect(changedSteps(saved, { ...saved, quiet: false })).toEqual(['where']);
    expect(changedSteps(saved, { ...saved, minutes: 30, goal: 'stamina' })).toEqual(['goal', 'time']);
  });
});

describe('rowValue', () => {
  const answers = fromProfile(PROFILE);

  it('says each answer plainly', () => {
    expect(EDIT_STEPS.map((step) => rowValue(step, answers))).toEqual([
      'Build muscle',
      'Home · Dumbbells, Pull-up bar and Quiet',
      '3 days',
      'No limit',
      'Knees',
    ]);
  });

  it('home with nothing, the gym, timed workouts, several sore areas', () => {
    expect(rowValue('where', { ...EMPTY_ANSWERS, location: 'home' })).toBe('Home · No equipment');
    expect(rowValue('where', { ...answers, location: 'gym' })).toBe('Gym');
    expect(rowValue('time', { ...answers, minutes: 45 })).toBe('45 min');
    expect(rowValue('limits', { ...answers, limits: ['shoulders', 'knees'] })).toBe('Knees and Shoulders');
    expect(rowValue('limits', { ...answers, limits: [] })).toBe('Nothing');
  });

  it('the Settings row: goal and days', () => {
    expect(summary(PROFILE)).toBe('Build muscle · 3 days');
  });
});
