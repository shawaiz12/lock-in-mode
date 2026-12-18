import { dayLine, ownHint, sameDays, settingsValue, toggleArea, weekdayLine, weekLine } from '@/features/split/words';

it('a week in short words', () => {
  expect(weekLine(['upper', 'lower', 'full_body', 'upper', 'lower'])).toBe('Upper · Lower · Full body · Upper · Lower');
  expect(weekLine(['full_body', 'full_body', 'easy_cardio', 'full_body'])).toBe('Full body · Full body · Walk · Full body');
});

it('a day in the server’s words, in session order', () => {
  expect(dayLine(['arms', 'chest', 'shoulders'])).toBe('Chest, shoulders and arms');
  expect(dayLine(['back', 'arms'])).toBe('Back and arms');
  expect(dayLine(['legs'])).toBe('Legs');
  expect(dayLine([])).toBe('Easy day');
  expect(weekdayLine(0, 'Back and arms')).toBe('Mon · Back and arms');
});

it('tapping areas on, off, and an easy day', () => {
  const days = [['chest'], ['legs']] as const;
  const start = days.map((d) => [...d]);
  expect(toggleArea(start, 0, 'arms')).toEqual([['chest', 'arms'], ['legs']]);
  expect(toggleArea(start, 0, 'chest')).toEqual([[], ['legs']]);
  expect(toggleArea(start, 1, 'easy')).toEqual([['chest'], []]);
  expect(start).toEqual([['chest'], ['legs']]); // the draft is copied, never changed
  expect(toggleArea([['arms']], 0, 'legs')).toEqual([['legs', 'arms']]); // session order
});

it('same days, whatever order the areas were tapped in', () => {
  expect(sameDays([['chest', 'arms']], [['arms', 'chest']])).toBe(true);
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
