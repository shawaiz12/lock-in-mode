import { lifetimeLine, totalsLabel, totalsParts } from './words';

it('all time: three real counts, with their own singulars', () => {
  expect(totalsParts({ workouts: 1, sets: 1, weeks_kept: 1 })).toEqual([
    ['1', 'workout'],
    ['1', 'set'],
    ['1', 'week kept'],
  ]);
  expect(totalsLabel({ workouts: 143, sets: 2310, weeks_kept: 0 })).toBe(
    'All time: 143 workouts, 2,310 sets, 0 weeks kept',
  );
});

it('the finish line: the first, any other, a round number', () => {
  expect(lifetimeLine({ workout_number: 1, milestone: false })).toBe('Your first workout is locked in.');
  expect(lifetimeLine({ workout_number: 23, milestone: false })).toBe('23 workouts locked in so far.');
  expect(lifetimeLine({ workout_number: 1000, milestone: true })).toBe('1,000 workouts locked in.');
});
