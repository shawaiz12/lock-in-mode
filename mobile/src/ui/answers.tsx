/**
 * The choices of one onboarding question, shared by onboarding and "Change my answers"
 * (ADR 0043), so both ask exactly the same way. Single choices call `onPick` (done with
 * this question: onboarding moves on, the edit sheet closes); home kit, quiet workouts
 * and sore areas call `onChange` and stay, for the screen's own button.
 * .NET: a shared partial view / Blazor component with two callbacks.
 */
import {
  type Answers,
  chooseLocation,
  DAY_HINTS,
  DAYS,
  EQUIPMENT,
  GOALS,
  HISTORY,
  LIMITS,
  LOCATIONS,
  MINUTES,
  type StepId,
  toggle,
} from '@/features/onboarding/flow';
import { Body, Choice, Label } from '@/ui/kit';

export function AnswerChoices({
  step,
  answers,
  onChange,
  onPick,
  busy = false,
}: {
  step: StepId;
  answers: Answers;
  onChange: (updated: Answers) => void;
  onPick: (updated: Answers) => void;
  /** Saving: "None" doesn't send twice. */
  busy?: boolean;
}) {
  switch (step) {
    case 'goal':
      return GOALS.map((g) => (
        <Choice
          key={g.value}
          label={g.label}
          hint={g.hint}
          selected={answers.goal === g.value}
          onPress={() => onPick({ ...answers, goal: g.value })}
        />
      ));
    case 'history':
      return HISTORY.map((h) => (
        <Choice
          key={h.value}
          label={h.label}
          hint={h.hint}
          selected={answers.history === h.value}
          onPress={() => onPick({ ...answers, history: h.value })}
        />
      ));
    case 'where':
      return (
        <>
          {LOCATIONS.map((l) => (
            <Choice
              key={l.value}
              label={l.label}
              hint={l.hint}
              selected={answers.location === l.value}
              onPress={() => {
                const updated = chooseLocation(answers, l.value);
                // The gym has everything: done. Home asks what's there first.
                if (l.value === 'gym') onPick(updated);
                else onChange(updated);
              }}
            />
          ))}
          {answers.location === 'home' ? (
            <>
              <Label>What do you have at home?</Label>
              <Body muted>Pick any, or none. No equipment is a full plan, not a lesser one.</Body>
              {EQUIPMENT.map((e) => (
                <Choice
                  key={e.value}
                  multi
                  label={e.label}
                  selected={answers.equipment.includes(e.value)}
                  onPress={() => onChange({ ...answers, equipment: toggle(answers.equipment, e.value) })}
                />
              ))}
              <Choice
                multi
                label="Quiet, small-space workouts"
                selected={answers.quiet}
                onPress={() => onChange({ ...answers, quiet: !answers.quiet })}
              />
            </>
          ) : null}
        </>
      );
    case 'days':
      return DAYS.map((d) => (
        <Choice
          key={d}
          badge={String(d)}
          label={`${d} days`}
          hint={DAY_HINTS[d]}
          selected={answers.days === d}
          onPress={() => onPick({ ...answers, days: d })}
        />
      ));
    case 'time':
      return MINUTES.map((m) => (
        <Choice
          key={m.label}
          label={m.label}
          selected={answers.minutes === m.value}
          onPress={() => onPick({ ...answers, minutes: m.value })}
        />
      ));
    default:
      return (
        <>
          {LIMITS.map((l) => (
            <Choice
              key={l.value}
              multi
              label={l.label}
              selected={answers.limits.includes(l.value)}
              onPress={() => onChange({ ...answers, limits: toggle(answers.limits, l.value) })}
            />
          ))}
          <Choice
            label="None"
            selected={false}
            onPress={() => (busy ? undefined : onPick({ ...answers, limits: [] }))}
          />
        </>
      );
  }
}
