/** Words of the edit screen (ADR 0057). Pure, tested without screens. */
import type { EditChoice, WorkoutEditRead } from '@/api/endpoints';
import { formatSeconds } from '@/features/plan/format';
import type { Line } from './draft';

export const LOCKED_WORDS = {
  test: 'Your strength test. It sets your starting point, so it stays.',
  track: 'From your skill track. Change it in Settings.',
  finisher: 'Your finisher. Change it in Settings.',
} as const;

type Numbers = Pick<Line, 'sets' | 'repsMin' | 'repsMax' | 'seconds'>;

/** "3 sets · 8–12 reps", "3 rounds · 40 s" */
export function numbersLine(line: Numbers, circuit: boolean): string {
  const word = circuit ? 'round' : 'set';
  const sets = `${line.sets} ${word}${line.sets === 1 ? '' : 's'}`;
  if (line.seconds !== null) return `${sets} · ${formatSeconds(line.seconds)}`;
  if (line.repsMin === null) return sets;
  return line.repsMin === line.repsMax
    ? `${sets} · ${line.repsMin} ${line.repsMin === 1 ? 'rep' : 'reps'}`
    : `${sets} · ${line.repsMin}–${line.repsMax} reps`;
}

export function lineText(line: Line, circuit: boolean): string {
  if (line.locked) return LOCKED_WORDS[line.locked];
  return `${numbersLine(line, circuit)} · rest ${formatSeconds(line.rest)}`;
}

const CAUTIONS: Record<EditChoice['cautions'][number], string> = {
  knees: 'Can bother sore knees',
  back: 'Can bother a sore back',
  shoulders: 'Can bother sore shoulders',
  low_intensity: 'Hard on the heart',
  not_quiet: 'Not a quiet one',
};

/** What to know before picking it: sore areas first, then the level. null: nothing. */
export function choiceNote(choice: Pick<EditChoice, 'cautions' | 'hard'>): string | null {
  const notes = choice.cautions.map((c) => CAUTIONS[c]);
  if (choice.hard) notes.push('Hard for your level');
  return notes.length > 0 ? notes.join(' · ') : null;
}

export function choiceLine(choice: EditChoice, circuit: boolean): string {
  const { sets, reps_min: repsMin, reps_max: repsMax, seconds } = choice;
  return numbersLine({ sets, repsMin, repsMax, seconds }, circuit);
}

/** "Every Push day", "Every Upper body A day" */
export function everyDay(edit: Pick<WorkoutEditRead, 'day'>): string {
  return `Every ${edit.day} day`;
}

/** The way back, when there is one: this workout's change first, then the kept day. */
export function undoTitle(edit: Pick<WorkoutEditRead, 'edited' | 'kept' | 'day'>): string | null {
  if (edit.edited) return 'Undo my changes';
  return edit.kept ? `Back to the app’s ${edit.day} day` : null;
}

export function undoAsk(edit: Pick<WorkoutEditRead, 'edited' | 'day'>): string {
  return edit.edited
    ? 'This workout goes back to how it was before you changed it.'
    : `${edit.day} goes back to the app’s exercises, in every week.`;
}

/** The formats that can be changed: strength, not what runs on a timer. */
export function canChangeFormat(format: string): boolean {
  return !['intervals', 'continuous', 'flow'].includes(format);
}
