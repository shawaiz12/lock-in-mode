/**
 * The workout while they change it (ADR 0057). Pure: every tap returns a new list, the
 * screen only draws it. The server checks the same rules again when it's saved.
 * .NET: an immutable view model; each command returns a new state.
 */
import type { EditChoice, EditItem, EditTrains, MuscleGroup, PlannedExercise, WorkoutDetail } from '@/api/endpoints';

export const MOST_EXERCISES = 12;
export const MOST_SETS = 10;
const MOST_REPS = 100;
const SECONDS = { min: 5, max: 600, step: 5 };
const REST = { min: 0, max: 600, step: 15 };

export type Line = {
  /** Stays the same while they move it around (and as they pick another exercise for it). */
  key: string;
  /** The planned row it comes from. null: they added it. */
  rowId: string | null;
  exerciseId: string;
  name: string;
  isTimed: boolean;
  sets: number;
  repsMin: number | null;
  repsMax: number | null;
  seconds: number | null;
  rest: number;
  /** Stays as it is: the strength test, a skill track's practice, a finisher. */
  locked: 'test' | 'track' | 'finisher' | null;
};

export type Draft = readonly Line[];
export type Field = 'sets' | 'repsMin' | 'repsMax' | 'seconds' | 'rest';

function lockOf(row: PlannedExercise): Line['locked'] {
  if (row.is_test) return 'test';
  if (row.skill_track) return 'track';
  return row.is_burnout ? 'finisher' : null;
}

export function draftOf(workout: Pick<WorkoutDetail, 'main'>): Draft {
  return workout.main.map((row) => ({
    key: row.id,
    rowId: row.id,
    exerciseId: row.exercise.id,
    name: row.exercise.name,
    isTimed: row.seconds !== null,
    sets: row.sets,
    repsMin: row.reps_min,
    repsMax: row.reps_max,
    seconds: row.seconds,
    rest: row.rest_seconds,
    locked: lockOf(row),
  }));
}

function fromChoice(choice: EditChoice) {
  return {
    exerciseId: choice.exercise.id,
    name: choice.exercise.name,
    isTimed: choice.is_timed,
    sets: choice.sets,
    repsMin: choice.reps_min,
    repsMax: choice.reps_max,
    seconds: choice.seconds,
    rest: choice.rest_seconds,
  };
}

/** The rounds everyone does in a circuit now. */
function rounds(draft: Draft): number | null {
  return draft[0]?.sets ?? null;
}

/** Added after their last own exercise: a finisher stays the last thing they do. */
export function add(draft: Draft, choice: EditChoice, circuit: boolean): Draft {
  if (draft.length >= MOST_EXERCISES) return draft;
  const line: Line = { key: `new-${choice.exercise.id}`, rowId: null, locked: null, ...fromChoice(choice) };
  const at = draft.findIndex((l) => l.locked === 'finisher');
  const end = at === -1 ? draft.length : at;
  const joined = circuit ? { ...line, sets: rounds(draft) ?? line.sets } : line;
  return [...draft.slice(0, end), joined, ...draft.slice(end)];
}

/** Another exercise in the same place, with the plan's numbers for it (so it progresses like
 * any other). The rest stays: it belongs to the place, and in a circuit so do the rounds. */
export function replace(draft: Draft, key: string, choice: EditChoice, circuit: boolean): Draft {
  return draft.map((line) => {
    if (line.key !== key || line.locked) return line;
    return { ...line, ...fromChoice(choice), rest: line.rest, ...(circuit ? { sets: line.sets } : {}) };
  });
}

/** The last one can't go: a workout has something in it. */
export function canRemove(draft: Draft, line: Line): boolean {
  return !line.locked && draft.length > 1;
}

export function remove(draft: Draft, key: string): Draft {
  return draft.filter((line) => line.key !== key || !canRemove(draft, line));
}

/** Skill tracks come first and finishers last, always: nothing moves past them. */
const fixed = (line: Line | undefined) => line === undefined || line.locked === 'track' || line.locked === 'finisher';

export function canMove(draft: Draft, key: string, by: -1 | 1): boolean {
  const at = draft.findIndex((line) => line.key === key);
  return at !== -1 && !fixed(draft[at]) && !fixed(draft[at + by]);
}

export function move(draft: Draft, key: string, by: -1 | 1): Draft {
  if (!canMove(draft, key, by)) return draft;
  const at = draft.findIndex((line) => line.key === key);
  const next = [...draft];
  const [line] = next.splice(at, 1);
  next.splice(at + by, 0, line!);
  return next;
}

const clamp = (value: number, min: number, max: number) => Math.min(max, Math.max(min, value));

/** One press of − or +. Reps keep their order: moving one end takes the other with it. In a
 * circuit the rounds belong to everyone. */
export function step(draft: Draft, key: string, field: Field, by: -1 | 1, circuit: boolean): Draft {
  const target = draft.find((line) => line.key === key);
  if (!target || target.locked) return draft;
  if (field === 'sets') {
    if (circuit && draft.some((line) => line.locked)) return draft;
    const sets = clamp(target.sets + by, 1, MOST_SETS);
    return draft.map((line) => (circuit || line.key === key ? { ...line, sets } : line));
  }
  return draft.map((line) => (line.key === key ? stepLine(line, field, by) : line));
}

function stepLine(line: Line, field: Exclude<Field, 'sets'>, by: -1 | 1): Line {
  switch (field) {
    case 'repsMin': {
      const repsMin = clamp((line.repsMin ?? 1) + by, 1, MOST_REPS);
      return { ...line, repsMin, repsMax: Math.max(repsMin, line.repsMax ?? repsMin) };
    }
    case 'repsMax': {
      const repsMax = clamp((line.repsMax ?? 1) + by, 1, MOST_REPS);
      return { ...line, repsMax, repsMin: Math.min(repsMax, line.repsMin ?? repsMax) };
    }
    case 'seconds':
      return { ...line, seconds: clamp((line.seconds ?? 30) + by * SECONDS.step, SECONDS.min, SECONDS.max) };
    case 'rest':
      return { ...line, rest: clamp(line.rest + by * REST.step, REST.min, REST.max) };
  }
}

/** May the sets of this line change? Not in a circuit with a locked exercise in it. */
export function canChangeSets(draft: Draft, circuit: boolean): boolean {
  return !circuit || !draft.some((line) => line.locked);
}

export function same(a: Draft, b: Draft): boolean {
  return JSON.stringify(a) === JSON.stringify(b);
}

export function toItems(draft: Draft): EditItem[] {
  return draft.map((line) => ({
    planned_exercise_id: line.rowId,
    exercise_id: line.exerciseId,
    sets: line.sets,
    reps_min: line.repsMin,
    reps_max: line.repsMax,
    seconds: line.seconds,
    rest_seconds: line.rest,
  }));
}

// --- the picker -------------------------------------------------------------------------------

/** The muscles there is something for, the ones this workout trains first. */
export function musclesOf(choices: readonly EditChoice[], trains: readonly EditTrains[]): { today: MuscleGroup[]; others: MuscleGroup[] } {
  const there = new Set(choices.map((c) => c.muscle));
  const today = [...new Set(trains.map((t) => t.muscle))].filter((m): m is MuscleGroup => m !== null && there.has(m));
  const others = [...there].filter((m): m is MuscleGroup => m !== null && !today.includes(m));
  return { today, others };
}

function compare(a: number[], b: number[]): number {
  const at = a.findIndex((n, i) => n !== b[i]);
  return at === -1 ? 0 : a[at]! - b[at]!;
}

/** What to show: one muscle, or a search by name everywhere. Never what's in it already.
 * Taking an exercise's place: the closest to it first (the server's best-first order decides
 * between equals). Adding: today's muscles before the rest. */
export function found(
  choices: readonly EditChoice[],
  used: ReadonlySet<string>,
  want: { muscle: MuscleGroup | null; search: string; instead: EditTrains | null; today: readonly MuscleGroup[] },
): EditChoice[] {
  const words = want.search.toLowerCase().split(/[\s-]+/).filter(Boolean);
  const list = choices.filter((c) => {
    if (used.has(c.exercise.id)) return false;
    if (words.length === 0) return c.muscle === want.muscle;
    const name = c.exercise.name.toLowerCase();
    return words.every((word) => name.includes(word));
  });
  const { instead, today } = want;
  /** Lower comes first. Moves that can bother a sore area, or are hard for their level, stay
   * below the others of the same muscle. */
  const key = (c: EditChoice): number[] => {
    const care = [c.cautions.length > 0 ? 1 : 0, c.hard ? 1 : 0];
    if (!instead) return [c.muscle !== null && today.includes(c.muscle) ? 0 : 1, ...care];
    const shared = c.heads.filter((head) => instead.heads.includes(head)).length;
    const other = c.heads.length - shared;
    return [c.muscle === instead.muscle ? 0 : 1, ...care, c.movement === instead.movement ? 0 : 1, -shared, other];
  };
  return list.sort((a, b) => compare(key(a), key(b))); // equals keep their order
}
