/**
 * − / + for one set's numbers: reps, weight, seconds. Used while training (EditSheet in
 * player.tsx) and when fixing a past workout (src/app/my-workouts/[id].tsx), so both feel
 * the same and step by the same real weights.
 */
import { type Entry, step } from '@/features/player/entry';
import { Stepper } from '@/ui/kit';

export function SetFields({
  entry,
  onChange,
  show,
  kgStep,
  assisted = false,
  startReps = 0,
}: {
  entry: Entry;
  onChange: (entry: Entry) => void;
  show: { reps: boolean; weight: boolean; seconds: boolean };
  kgStep: number;
  /** The kg is the machine's help, not weight lifted (ADR 0058). */
  assisted?: boolean;
  /** Where the first + starts when no reps are filled in yet. */
  startReps?: number;
}) {
  return (
    <>
      {show.reps ? (
        <Stepper
          label="Reps"
          unit="reps"
          value={entry.reps}
          onStep={(d) => onChange({ ...entry, reps: step(entry.reps, d, startReps) })}
          onType={(reps) => onChange({ ...entry, reps: reps === null ? null : Math.round(reps) })}
        />
      ) : null}
      {show.weight ? (
        <Stepper
          label={assisted ? 'Help' : 'Weight'}
          unit="kg"
          value={entry.weight_kg}
          onStep={(d) => onChange({ ...entry, weight_kg: step(entry.weight_kg, d * kgStep) })}
          onType={(kg) => onChange({ ...entry, weight_kg: kg === null ? null : Math.round(kg * 2) / 2 })}
        />
      ) : null}
      {show.seconds ? (
        <Stepper
          label="Seconds"
          unit="s"
          value={entry.seconds}
          onStep={(d) => onChange({ ...entry, seconds: step(entry.seconds, d * 5) })}
          onType={(s) => onChange({ ...entry, seconds: s === null ? null : Math.round(s) })}
        />
      ) : null}
    </>
  );
}
