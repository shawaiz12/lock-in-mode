import {
  cutLine,
  dayLine,
  optionHint,
  ownHint,
  sameDays,
  settingsValue,
  timeButtons,
  timeLabel,
  toggleArea,
  weekdayLine,
  weekLine,
} from '@/features/split/words';

it('a week in short words', () => {
  expect(weekLine(['upper', 'lower', 'full_body', 'upper', 'lower'])).toBe('Upper · Lower · Full body · Upper · Lower');
  expect(weekLine(['full_body', 'full_body', 'easy_cardio', 'full_body'])).toBe('Full body · Full body · Walk · Full body');
});

it('a day in the server’s words, in session order', () => {
  expect(dayLine(['triceps', 'chest', 'shoulders'])).toBe('Chest, shoulders and triceps');
  expect(dayLine(['biceps', 'back'])).toBe('Back and biceps');
  expect(dayLine(['biceps', 'triceps'])).toBe('Triceps and biceps');
  expect(dayLine(['chest', 'back', 'shoulders', 'triceps'])).toBe('Chest, back, shoulders and triceps');
  expect(dayLine(['legs', 'chest', 'back', 'shoulders', 'biceps'])).toBe('Whole body, no triceps');
  expect(dayLine(['chest', 'back', 'shoulders', 'triceps', 'biceps'])).toBe('Upper body');
  expect(dayLine(['legs', 'chest', 'back', 'shoulders', 'triceps', 'biceps'])).toBe('Whole body');
  expect(dayLine(['legs'])).toBe('Legs');
  expect(dayLine([])).toBe('Easy day');
  expect(weekdayLine(0, 'Back and biceps')).toBe('Mon · Back and biceps');
});

it('tapping areas on, off, and an easy day', () => {
  const days = [['chest'], ['legs']] as const;
  const start = days.map((d) => [...d]);
  expect(toggleArea(start, 0, 'triceps')).toEqual([['chest', 'triceps'], ['legs']]);
  expect(toggleArea(start, 0, 'chest')).toEqual([[], ['legs']]);
  expect(toggleArea(start, 1, 'easy')).toEqual([['chest'], []]);
  expect(start).toEqual([['chest'], ['legs']]); // the draft is copied, never changed
  expect(toggleArea([['biceps']], 0, 'legs')).toEqual([['legs', 'biceps']]); // session order
});

it('same days, whatever order the areas were tapped in', () => {
  expect(sameDays([['chest', 'triceps']], [['triceps', 'chest']])).toBe(true);
  expect(sameDays([['chest']], [['chest'], []])).toBe(false);
  expect(sameDays([['chest']], null)).toBe(false);
});

it('Settings names this block’s routine', () => {
  expect(settingsValue({ current: 'upper_lower' })).toBe('Upper / lower');
  expect(settingsValue({ current: 'custom' })).toBe('Your own split');
  expect(settingsValue(undefined)).toBeUndefined();
});

it('the own-split line: saved or not, the days, and Pro when free', () => {
  const saved = { custom: [['chest'], ['legs'], []] as ('chest' | 'legs')[][], custom_fits: true, days_per_week: 3 };
  expect(ownHint({ ...saved, pro: true })).toBe('Saved · 2 training days');
  expect(ownHint({ ...saved, custom_fits: false, days_per_week: 4, pro: true })).toBe('Saved for 3 days · you train 4 now');
  expect(ownHint({ custom: null, custom_fits: false, days_per_week: 4, pro: false })).toBe('Pick the areas for each day · Pro');
});

test('day lengths and the time choice (ADR 0049)', () => {
  expect(weekdayLine(2, 'Legs', 48)).toBe('Wed · Legs · about 48 min');
  expect(weekdayLine(2, 'Legs')).toBe('Wed · Legs');
  expect(timeLabel(75)).toBe('75-minute workouts');
  expect(timeLabel(null)).toBe('no time limit');
  expect(cutLine(45, 75)).toBe(
    'Some days need more than your 45 minutes, so their last moves get cut. With 75-minute workouts, every day stays whole.',
  );
  expect(cutLine(90, null)).toMatch(/With no time limit, every day stays whole\.$/);
  expect(timeButtons('Save', 45, 75)).toEqual(['Save with 75-minute workouts', 'Save and keep 45 minutes']);
  expect(timeButtons('Switch', 60, null)).toEqual(['Switch with no time limit', 'Switch and keep 60 minutes']);
  const option = { sessions: ['push', 'pull', 'legs'] as const, longest_minutes: 78, cut: true };
  expect(optionHint(option, 60)).toBe('Push · Pull · Legs · days up to about 78 min (you picked 60)');
  expect(optionHint({ ...option, cut: false }, 60)).toBe('Push · Pull · Legs');
});
