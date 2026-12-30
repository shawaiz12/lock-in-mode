/**
 * The tour and the guide (ADR 0061): where things are and what they do. Pure.
 *
 * Short on purpose. People skip a long lesson before they've done anything, so Home shows
 * four things, and the rest is said where it's used, the first time it's there. Everything,
 * in one place, is the guide: Settings → "How the app works".
 */
export type TourName = 'home' | 'workout' | 'player';

/** A place on a screen the tour can point at (ui/tour.tsx `Spot`). */
export type SpotName =
  | 'week' | 'buddy' | 'settings' | 'start' // Home
  | 'change' // one workout, before it starts
  | 'sets' | 'swap' | 'more'; // the player

export type TourStep = { spot: SpotName; title: string; text: string };

export const TOURS: Record<TourName, readonly TourStep[]> = {
  home: [
    {
      spot: 'week',
      title: 'Your week',
      text: 'How many workouts you’ve done. Busy week, or more time? Tap it, and the app builds a week that fits.',
    },
    { spot: 'buddy', title: 'Your buddy', text: 'It gets stronger with every week you keep.' },
    {
      spot: 'settings',
      title: 'Everything else',
      text: 'Your goal, days, split, reminder and skill tracks. “How the app works” explains every feature.',
    },
    { spot: 'start', title: 'Start here', text: 'Your next workout is always this button. You see every exercise before you begin.' },
  ],
  workout: [
    {
      spot: 'change',
      title: 'Make it yours',
      text: 'Pick other exercises, add some, or change the sets, reps and rest. One workout a month is free, all of them with Pro.',
    },
  ],
  player: [
    { spot: 'sets', title: 'One tap per set', text: 'Done with a set? Tap here and the rest starts by itself. Did other numbers? Tap the numbers above first.' },
    { spot: 'swap', title: 'Machine taken? Something hurts?', text: 'Swap the exercise for one that trains the same muscle. You can add sets and exercises here too.' },
    { spot: 'more', title: 'More', text: 'How to do the exercise step by step, skip it, or finish the workout early.' },
  ],
};

export const TOUR_WORDS = {
  next: 'Next',
  done: 'Got it',
  skip: 'Skip the tour',
  count: (step: number, of: number) => `${step} of ${of}`,
} as const;

export type Guide = { title: string; topics: { name: string; where: string; what: string; pro?: string; to?: string }[] };

/** Every feature: its name as on the screen, where it is, what it does. `to`: "Show me". */
export const GUIDE: readonly Guide[] = [
  {
    title: 'Your workouts',
    topics: [
      { name: 'Next workout', where: 'The orange button on Home', what: 'Your plan is a queue, not fixed days. Train when you can: the next one waits for you.' },
      {
        name: 'Change this workout',
        where: 'Tap a workout on Home, then the button under its name',
        what: 'Pick another exercise for the same muscle, add, take out or move exercises, and set your own sets, reps and rest.',
        pro: 'One workout a month is free. Pro: every workout, and keep it that way every week.',
      },
      {
        name: 'Swap exercise',
        where: 'While you train, under the sets',
        what: '“This hurts” takes it out of your plan. “Show another” is for today only. Both are always free.',
        pro: '“Pick one myself” counts as changing the workout.',
      },
      {
        name: 'Add a set or an exercise',
        where: 'While you train, under the sets, and on the last screen',
        what: 'For when you have more in you. It goes in your history and your bests. It pays no XP.',
        pro: 'Part of your free workout a month, or Pro.',
      },
      { name: 'How to do it', where: 'While you train, under More', what: 'Every exercise step by step, with the most common mistake.' },
      { name: 'No signal', where: 'Nothing to switch on', what: 'Your next workout is saved on the phone. Train without internet; it syncs later.' },
    ],
  },
  {
    title: 'Your plan',
    topics: [
      { name: 'This week', where: 'The week tile on Home', what: 'Fewer or more days, just this week. Your normal plan is back after it.', to: '/this-week' },
      { name: 'Change my answers', where: 'Settings', what: 'Your goal, where you train, days, time and sore areas. The plan is built again right away.', to: '/change-my-answers' },
      { name: 'Your split', where: 'Settings', what: 'Full body, upper / lower, push pull legs and more.', pro: 'Building your own split is Pro.', to: '/my-split' },
      { name: 'Focus block', where: 'Settings', what: 'Extra weekly sets for one area, like arms or glutes.', pro: 'Pro', to: '/focus-block?from=settings' },
      { name: 'Skill tracks', where: 'Settings', what: 'Step by step to your first pull-up, push-up or handstand push-up.', pro: 'Pro', to: '/skill-tracks' },
      { name: 'Finishers', where: 'Settings', what: 'One last hard push at the end of a workout.', pro: 'Pro', to: '/my-finishers' },
    ],
  },
  {
    title: 'Your progress',
    topics: [
      { name: 'Every past workout', where: 'The “All time” row on Home, after your first workout', what: 'Each set, rep and kilo. Tap a set to correct a wrong number.', to: '/my-workouts' },
      { name: 'Your progress', where: 'The new bests tile on Home', what: 'Your best at every exercise, first and now.', pro: 'Graphs over time are Pro.', to: '/progress' },
      { name: 'Muscle map', where: 'Home', what: 'How many sets each muscle got this week. Tap it to see every part.' },
      { name: 'Streak and freezes', where: 'The flame on Home', what: 'Two workouts keep a week. Every four kept weeks earn a freeze, and it’s used by itself when you miss one.' },
      { name: 'Level and XP', where: 'The top of Home', what: 'You earn XP for finished workouts, kept weeks and new bests.' },
    ],
  },
  {
    title: 'The rest',
    topics: [
      { name: 'Your buddy', where: 'Home, and Settings', what: 'Grows as you keep weeks. Tap it to change its colours.', pro: 'Some colours are earned free, the others are Pro.' },
      { name: 'Reminder, beep and vibration', where: 'Settings', what: 'Pick the days and the time. Switch the rest beep or the buzz off.' },
      { name: 'Move to another phone', where: 'Settings', what: 'A one-time code brings everything to your new phone.', to: '/move-to-another-phone' },
    ],
  },
];
