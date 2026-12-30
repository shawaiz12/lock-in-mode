import { notTimed, row, timed, workout } from '@/test/fixtures';

import {
  addedWord,
  buildStations,
  canAddExercise,
  canAddSet,
  canPick,
  CIRCUIT_ROUND_REST,
  extraSets,
  isDone,
  loggedKeys,
  MAX_EXTRA,
  nextPosition,
  progress,
  runsByItself,
} from './steps';

/** "<name> s<set> r<rest>" per item: the whole order of a station in one readable line. */
const plan = (items: { exercise: { exercise: { name: string } }; set: number; restAfter: number; kind: string }[]) =>
  items.map((it) => `${it.exercise.exercise.name}${it.kind === 'practice' ? ' p' : ' s'}${it.set} r${it.restAfter}`);

describe('buildStations', () => {
  it('puts warm-up, each exercise, and cool-down on their own screens, in order', () => {
    const w = workout({
      warm_up: [timed('wu1', 'March'), timed('wu2', 'Arm circles')],
      main: [row('a', 'Leg press', { group: 0 }), row('b', 'Chest press', { group: 1 })],
      cool_down: [timed('cd1', 'Child pose')],
    });

    const stations = buildStations(w, notTimed);

    expect(stations.map((s) => [s.part, s.layout, s.title])).toEqual([
      ['warm_up', 'sequence', 'Warm-up'],
      ['main', 'single', 'Leg press'],
      ['main', 'single', 'Chest press'],
      ['cool_down', 'sequence', 'Cool-down'],
    ]);
  });

  it('straight sets: rest after every set, also before the next exercise, never before the cool-down', () => {
    const w = workout({
      main: [row('a', 'Squat', { sets: 2, rest_seconds: 150, group: 0 }), row('b', 'Row', { sets: 2, rest_seconds: 90, group: 1 })],
      cool_down: [timed('cd', 'Stretch')],
    });

    const [squat, rowing] = buildStations(w, notTimed);

    expect(plan(squat!.items)).toEqual(['Squat s1 r150', 'Squat s2 r150']);
    expect(plan(rowing!.items)).toEqual(['Row s1 r90', 'Row s2 r0']);
  });

  it('practice sets come first, are never sent, and rest nothing', () => {
    const w = workout({ main: [row('a', 'Bench', { sets: 2, practice_sets: 2, rest_seconds: 120 })] });

    const [bench] = buildStations(w, notTimed);

    expect(plan(bench!.items)).toEqual(['Bench p1 r0', 'Bench p2 r0', 'Bench s1 r120', 'Bench s2 r0']);
    expect(bench!.items[0]!.key).toBe('a/p1');
    expect(bench!.items[2]!.key).toBe('a/1');
  });

  it('a superset goes A, B, rest; uneven sets drop out; the rest is the longest of the round', () => {
    // A real 30-minute session: row 4 × 3–6 (rest 150) paired with shoulder press 2 × 8–12 (rest 75).
    const w = workout({
      format: 'first_straight_then_supersets',
      main: [
        row('a', 'Bench', { group: 0, sets: 4, rest_seconds: 150 }),
        row('b', 'Row', { group: 1, sets: 4, rest_seconds: 150 }),
        row('c', 'Press', { group: 1, sets: 2, rest_seconds: 75 }),
      ],
    });

    const [first, pair] = buildStations(w, notTimed);

    expect(first!.layout).toBe('single');
    expect(pair!.layout).toBe('superset');
    expect(pair!.title).toBe('Superset');
    expect(plan(pair!.items)).toEqual([
      'Row s1 r0',
      'Press s1 r150',
      'Row s2 r0',
      'Press s2 r150',
      'Row s3 r150',
      'Row s4 r0',
    ]);
  });

  it('a circuit goes round by round, rests between moves, and at least a minute between rounds', () => {
    const w = workout({
      format: 'circuit',
      main: [
        row('a', 'Squat', { sets: 2, rest_seconds: 30 }),
        row('b', 'Push-up', { sets: 2, rest_seconds: 30 }),
      ],
      cool_down: [timed('cd', 'Stretch')],
    });

    const [circuit] = buildStations(w, notTimed);

    expect(circuit!.layout).toBe('circuit');
    expect(plan(circuit!.items)).toEqual([
      'Squat s1 r30',
      `Push-up s1 r${CIRCUIT_ROUND_REST}`,
      'Squat s2 r30',
      'Push-up s2 r0',
    ]);
    expect(circuit!.items.map((it) => it.round)).toEqual([1, 1, 2, 2]);
  });

  it('10-minute circuits (no rest between moves) still rest between rounds', () => {
    const w = workout({
      format: 'circuit',
      main: [row('a', 'Squat', { sets: 2, rest_seconds: 0 }), row('b', 'Push-up', { sets: 2, rest_seconds: 0 })],
    });

    const [circuit] = buildStations(w, notTimed);

    expect(plan(circuit!.items)).toEqual(['Squat s1 r0', `Push-up s1 r${CIRCUIT_ROUND_REST}`, 'Squat s2 r0', 'Push-up s2 r0']);
  });

  it('HIIT runs by itself: work, rest, next move, round after round, no rest at the very end', () => {
    const w = workout({
      format: 'intervals',
      kind: 'hiit',
      main: [
        timed('a', 'Squat jump', { sets: 2, seconds: 30, rest_seconds: 30 }),
        timed('b', 'High knees', { sets: 2, seconds: 30, rest_seconds: 30 }),
      ],
    });

    const [hiit] = buildStations(w, notTimed);

    expect(hiit!.title).toBe('HIIT');
    expect(hiit!.items.every((it) => it.kind === 'timed' && it.autoNext)).toBe(true);
    expect(plan(hiit!.items)).toEqual(['Squat jump s1 r30', 'High knees s1 r30', 'Squat jump s2 r30', 'High knees s2 r0']);
  });

  it('a finisher after strength work is its own HIIT-style screen, rested into', () => {
    const w = workout({
      format: 'supersets',
      main: [row('a', 'Squat', { sets: 1, rest_seconds: 60 })],
      finisher: [timed('f1', 'Inchworm', { sets: 2, seconds: 20, rest_seconds: 40 })],
      cool_down: [timed('cd', 'Stretch')],
    });

    const stations = buildStations(w, notTimed);

    expect(stations.map((s) => s.title)).toEqual(['Squat', 'Finisher', 'Cool-down']);
    expect(plan(stations[0]!.items)).toEqual(['Squat s1 r60']); // rest before the finisher
    expect(plan(stations[1]!.items)).toEqual(['Inchworm s1 r40', 'Inchworm s2 r0']);
  });

  it('steady cardio is one long timer, started by hand', () => {
    const w = workout({ format: 'continuous', main: [timed('a', 'Brisk walk', { seconds: 1380, effort: 5 })] });

    const [walk] = buildStations(w, notTimed);

    expect(walk!.layout).toBe('single');
    expect(walk!.items).toHaveLength(1);
    expect(walk!.items[0]).toMatchObject({ kind: 'timed', autoNext: false });
  });

  it('warm-up moves chain by themselves; a warm-up move with reps waits for a tap', () => {
    const w = workout({
      warm_up: [timed('a', 'March', { seconds: 90 }), row('b', 'Glute bridge', { sets: 1, rest_seconds: 0 })],
    });

    const [warmUp] = buildStations(w, notTimed);

    expect(warmUp!.items.map((it) => [it.kind, it.autoNext])).toEqual([
      ['timed', true],
      ['reps', false],
    ]);
  });

  it('open strength-test sets: a hold uses the library to know it is timed', () => {
    const w = workout({
      format: 'circuit',
      main: [
        row('a', 'Push-up', { sets: 1, reps_min: null, reps_max: null, is_test: true }),
        row('b', 'Plank', { sets: 1, reps_min: null, reps_max: null, is_test: true }),
      ],
    });

    const [circuit] = buildStations(w, (id) => id === 'x-b');

    expect(circuit!.items.map((it) => it.kind)).toEqual(['open_reps', 'open_hold']);
  });

  it('leaves out rows swapped out mid-workout (their sets are already history)', () => {
    const w = workout({
      main: [
        row('old', 'Lunge', { sets: 1, swapped_out: true, group: 0 }),
        row('new', 'Split squat', { sets: 2, group: 0 }),
      ],
    });

    const stations = buildStations(w, notTimed);

    expect(stations).toHaveLength(1);
    expect(stations[0]!.title).toBe('Split squat');
  });

  it('a workout with nothing in it has no stations', () => {
    expect(buildStations(workout(), notTimed)).toEqual([]);
  });
});

describe('where you are', () => {
  const w = workout({
    warm_up: [timed('wu', 'March')],
    main: [row('a', 'Bench', { sets: 2, practice_sets: 1, group: 0 }), row('b', 'Row', { sets: 2, group: 1 })],
  });
  const stations = buildStations(w, notTimed);
  const none = new Set<string>();

  it('starts at the very first item', () => {
    expect(nextPosition(stations, none, none, none)).toEqual({ station: 0, item: 0 });
  });

  it('continues at the first set not logged (coming back to an open workout)', () => {
    const logged = loggedKeys([
      { planned_exercise_id: 'wu', set_number: 1 },
      { planned_exercise_id: 'a', set_number: 1 },
    ]);

    // Bench practice set counts as done: its first real set is logged.
    expect(nextPosition(stations, logged, none, none)).toEqual({ station: 1, item: 2 });
  });

  it('a practice set ticked on this phone is done', () => {
    const logged = loggedKeys([{ planned_exercise_id: 'wu', set_number: 1 }]);
    const local = new Set(['a/p1']);

    expect(nextPosition(stations, logged, local, none)).toEqual({ station: 1, item: 1 });
    expect(isDone(stations[1]!.items[0]!, logged, local)).toBe(true);
  });

  it('a skipped exercise is passed over; a passed-over move counts as done here only', () => {
    const logged = loggedKeys([{ planned_exercise_id: 'wu', set_number: 1 }]);

    expect(nextPosition(stations, logged, none, new Set([stations[1]!.key]))).toEqual({ station: 2, item: 0 });
    expect(nextPosition(stations, none, new Set(['wu/1']), none)).toEqual({ station: 1, item: 0 });
  });

  it('nothing left: null (time for the finish screen)', () => {
    const all = new Set(stations.flatMap((s) => s.items.map((it) => it.key)));

    expect(nextPosition(stations, all, none, none)).toBeNull();
    expect(nextPosition(stations, none, none, new Set(stations.map((s) => s.key)))).toBeNull();
  });

  it('progress counts real sets only', () => {
    const logged = loggedKeys([
      { planned_exercise_id: 'wu', set_number: 1 },
      { planned_exercise_id: 'a', set_number: 1 },
    ]);

    expect(progress(stations, logged)).toEqual({ done: 2, total: 5 });
  });
});

describe('extra sets (ADR 0056)', () => {
  const none = new Set<string>();
  const extra = (counts: Record<string, number>) => new Map(Object.entries(counts));

  it('adds a set at the end; the planned ones keep their numbers, and rest comes before it', () => {
    const w = workout({ main: [row('a', 'Bench', { sets: 2, rest_seconds: 120 })] });
    const [bench] = buildStations(w, notTimed, extra({ a: 1 }));
    expect(plan(bench!.items)).toEqual(['Bench s1 r120', 'Bench s2 r120', 'Bench s3 r0']);
    expect(bench!.items.map((it) => [it.key, it.sets, it.extra])).toEqual([
      ['a/1', 2, false],
      ['a/2', 2, false],
      ['a/3', 2, true],
    ]);
  });

  it('a pair and a circuit get a whole round', () => {
    const pair = workout({
      main: [row('a', 'Row', { sets: 1, rest_seconds: 90 }), row('b', 'Press', { sets: 1, rest_seconds: 90 })],
    });
    const [superset] = buildStations(pair, notTimed, extra({ a: 1, b: 1 }));
    expect(plan(superset!.items)).toEqual(['Row s1 r0', 'Press s1 r90', 'Row s2 r0', 'Press s2 r0']);
    expect(superset!.items[3]).toMatchObject({ extra: true, round: 2, rounds: 1 });

    const [circuit] = buildStations({ ...pair, format: 'circuit' }, notTimed, extra({ a: 1, b: 1 }));
    expect(circuit!.items.map((it) => [it.key, it.rounds, it.extra])).toEqual([
      ['a/1', 1, false],
      ['b/1', 1, false],
      ['a/2', 1, true],
      ['b/2', 1, true],
    ]);
    expect(circuit!.items[1]!.restAfter).toBe(90); // a minute at least between the rounds
  });

  it('adding to an exercise done earlier goes back to it, then on from there', () => {
    const w = workout({ main: [row('a', 'Bench', { sets: 1, group: 0 }), row('b', 'Row', { sets: 1, group: 1 })] });
    const stations = buildStations(w, notTimed, extra({ a: 1 }));
    expect(nextPosition(stations, new Set(['a/1']), none, none)).toEqual({ station: 0, item: 1 });
    expect(nextPosition(stations, new Set(['a/1', 'a/2']), none, none)).toEqual({ station: 1, item: 0 });
  });

  it('one added and left never makes a finished workout look half done', () => {
    const w = workout({ main: [row('a', 'Bench', { sets: 1 })] });
    const stations = buildStations(w, notTimed, extra({ a: 1 }));
    expect(progress(stations, new Set(['a/1']))).toEqual({ done: 1, total: 1 });
    expect(progress(stations, new Set(['a/1', 'a/2']))).toEqual({ done: 2, total: 2 });
  });

  it('ticked extra sets come back from what is logged: tomorrow, or on another phone', () => {
    const w = workout({ main: [row('a', 'Bench', { sets: 2 }), row('b', 'Row', { sets: 2, swapped_out: true })] });
    expect(extraSets(w, new Set(['a/1', 'a/2', 'a/4', 'b/3']), new Map())).toEqual(extra({ a: 2 }));
    expect(extraSets(w, new Set(['a/3']), extra({ a: 2 }))).toEqual(extra({ a: 2 }));
    expect(extraSets(w, new Set(['a/1']), extra({ a: 0 }))).toEqual(new Map());
  });

  it('only strength work: not warm-ups, cardio, HIIT, the strength test or a finisher', () => {
    const may = (parts: Parameters<typeof workout>[0], had = new Map<string, number>()) => {
      const w = workout(parts);
      return buildStations(w, notTimed, had).map((s) => canAddSet(w, s, had));
    };
    const a = row('a', 'Bench');
    expect(may({ warm_up: [timed('w', 'March')], main: [a], finisher: [timed('f', 'Burpee')], cool_down: [timed('c', 'Stretch')] })).toEqual([false, true, false, false]);
    expect(may({ main: [timed('p', 'Plank', { reps_in_reserve: 2 })] })).toEqual([true]);
    expect(may({ format: 'circuit', main: [a, row('b', 'Row')] })).toEqual([true]);
    expect(may({ format: 'continuous', main: [timed('r', 'Run')] })).toEqual([false]);
    expect(may({ format: 'flow', main: [timed('m', 'Cat cow')] })).toEqual([false]);
    expect(may({ format: 'intervals', main: [timed('h', 'High knees')] })).toEqual([false]);
    expect(may({ main: [row('a', 'Push-up', { is_test: true })] })).toEqual([false]);
    expect(may({ main: [row('a', 'Push-up', { is_burnout: true })] })).toEqual([false]);
    // Never without end, and never past the API's 20.
    expect(may({ main: [a] }, extra({ a: MAX_EXTRA - 1 }))).toEqual([true]);
    expect(may({ main: [a] }, extra({ a: MAX_EXTRA }))).toEqual([false]);
    expect(may({ main: [row('a', 'Bench', { sets: 18 })] }, extra({ a: 2 }))).toEqual([false]);
  });

  it('says "set" for one exercise and "round" for several', () => {
    expect(addedWord({ exercises: [row('a', 'Bench')] })).toBe('set');
    expect(addedWord({ exercises: [row('a', 'Bench'), row('b', 'Row')] })).toBe('round');
  });
});

describe('their own changes while they train (ADR 0061)', () => {
  const w = workout({
    warm_up: [timed('wu', 'March')],
    main: [row('a', 'Bench', { sets: 2, group: 0 }), row('n', 'Fly', { sets: 2, group: 1, added: true })],
    cool_down: [timed('cd', 'Stretch')],
  });
  const stations = buildStations(w, notTimed);

  it('an exercise they added counts once a set of it is done', () => {
    expect(progress(stations, new Set())).toEqual({ done: 0, total: 4 });
    expect(progress(stations, new Set(['a/1', 'n/1']))).toEqual({ done: 2, total: 5 });
  });

  it('a warm-up ended early stays behind once the workout has begun, also after coming back', () => {
    const none = new Set<string>();
    expect(nextPosition(stations, none, none, none)).toEqual({ station: 0, item: 0 });
    expect(nextPosition(stations, new Set(['a/1']), none, none)).toEqual({ station: 1, item: 1 });
    // Only the warm-up: an exercise passed over is still there, and so is the cool-down.
    expect(nextPosition(stations, new Set(['n/1', 'n/2']), none, none)).toEqual({ station: 1, item: 0 });
    expect(nextPosition(stations, new Set(['a/1', 'a/2', 'n/1', 'n/2']), none, none)).toEqual({ station: 3, item: 0 });
  });

  it('knows which screens run by themselves', () => {
    expect(stations.map(runsByItself)).toEqual([true, false, false, true]);
    const cardio = workout({ format: 'continuous', main: [timed('c', 'Bike')] });
    expect(buildStations(cardio, notTimed).map(runsByItself)).toEqual([false]);
  });

  it('picks and adds on strength days only, never for what has its own rules', () => {
    const at = (r: Parameters<typeof canPick>[2], format = w.format) => {
      const day = workout({ format, main: [r] });
      return canPick(day, buildStations(day, notTimed)[0]!, r);
    };
    expect(at(row('a', 'Bench'))).toBe(true);
    expect(at(row('a', 'Bench'), 'circuit')).toBe(true);
    for (const own of [{ is_test: true }, { skill_track: 'pull_up' as const }, { is_burnout: true }]) expect(at(row('a', 'x', own))).toBe(false);
    expect(canPick(w, stations[0]!, w.warm_up[0]!)).toBe(false);
    for (const format of ['intervals', 'continuous', 'flow'] as const) {
      expect(at(timed('a', 'x'), format)).toBe(false);
      expect(canAddExercise({ format })).toBe(false);
    }
  });
});
