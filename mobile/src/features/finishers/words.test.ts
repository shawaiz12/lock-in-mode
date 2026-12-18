import { appPickLine, coachLine, dayLabel, draftOf, intro, pick, sameDraft } from '@/features/finishers/words';

const DAY = {
  key: 'chest+triceps',
  title: 'Chest and triceps',
  weekdays: [3, 0],
  move: null,
  app_pick: 'push-up',
  choices: [
    { slug: 'knee-push-up', name: 'Knee push-up', hold: false },
    { slug: 'push-up', name: 'Push-up', hold: false },
  ],
};

it('the intro says what a finisher is and that it counts in their time', () => {
  expect(intro({ sets: 2, minutes: 4 })).toBe(
    'A last push for the day’s muscle: 2 sets of as many good reps as you can. About 4 min, counted in your workout time.',
  );
  expect(intro({ sets: 1, minutes: 2 })).toMatch(/^A last push for the day’s muscle: 1 set of/);
});

it('a day by its weekdays and what it trains, and the app’s pick', () => {
  expect(dayLabel(DAY)).toBe('Mon, Thu · Chest and triceps');
  expect(appPickLine(DAY)).toBe('The app’s pick: Push-up');
  expect(appPickLine({ ...DAY, app_pick: null })).toBe('');
});

it('the draft: saved picks, tap a move or none, and what changed', () => {
  const saved = draftOf({ days: [{ ...DAY, move: 'push-up' }, { ...DAY, key: 'legs', move: null }] });
  expect(saved).toEqual({ 'chest+triceps': 'push-up' });
  expect(pick(saved, 'legs', 'walking-lunge')).toEqual({ 'chest+triceps': 'push-up', legs: 'walking-lunge' });
  expect(pick(saved, 'chest+triceps', null)).toEqual({});
  expect(sameDraft(saved, { 'chest+triceps': 'push-up' })).toBe(true);
  expect(sameDraft(saved, {})).toBe(false);
});

it('the player’s line: reps left by level, holds as long as they can', () => {
  expect(coachLine(1, false)).toBe('Finisher: as many good reps as you can, stop with 1 rep left.');
  expect(coachLine(2, false)).toBe('Finisher: as many good reps as you can, stop with 2 reps left.');
  expect(coachLine(0, false)).toBe('Finisher: as many good reps as you can.');
  expect(coachLine(1, true)).toBe('Finisher: hold as long as you can with good form.');
});
