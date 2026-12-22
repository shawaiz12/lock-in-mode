/**
 * Onboarding (docs/onboarding.md, ADR 0036): six questions, one per screen, steps 1-6 of
 * the 8-step first run (then the safety list and the pact). Single choices move on by
 * themselves; home kit and sore spots have a "Lock In" button. Every screen says why it
 * asks. The answers live in this screen's state until the end, then go to the API in one
 * PUT /me/profile. Which questions exist and what they become is in
 * src/features/onboarding/flow.ts; the choices themselves are src/ui/answers.tsx, shared
 * with "Change my answers" (ADR 0043).
 *
 * React: `useState` is a value that survives redraws (like a field on a MonoBehaviour);
 * setting it redraws the screen. `useMutation` runs a save and tracks busy/error.
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { saveProfile } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import {
  type Answers,
  EMPTY_ANSWERS,
  echoFor,
  FLOW_LENGTH,
  isAnswered,
  needsButton,
  QUESTIONS,
  STEPS,
  toProfileWrite,
} from '@/features/onboarding/flow';
import { SAVED_LINE } from '@/features/sign-in/words';
import { useMe } from '@/state/reminders';
import { keys } from '@/state/startup';
import { AnswerChoices } from '@/ui/answers';
import { SignInWithGoogle } from '@/ui/google';
import { Body, Card, Label, LockInButton, Screen, StepHeader, TextButton, Tick, Title } from '@/ui/kit';
import { makeStyles, space } from '@/ui/theme';

export default function Onboarding() {
  const styles = useStyles();
  const [answers, setAnswers] = useState<Answers>(EMPTY_ANSWERS);
  const [index, setIndex] = useState(0);
  const queryClient = useQueryClient();

  const save = useMutation({
    mutationFn: (final: Answers) => saveProfile(toProfileWrite(final)),
    // The new profile moves the app to the safety check (see src/app/_layout.tsx).
    onSuccess: (profile) => queryClient.setQueryData(keys.profile, profile),
  });

  const step = STEPS[index] ?? 'goal';
  const question = QUESTIONS[step];

  function next(updated: Answers = answers) {
    if (index >= STEPS.length - 1) save.mutate(updated);
    else setIndex(index + 1);
  }

  /** One tap on a single-choice answer: remember it and move on. */
  function pick(updated: Answers) {
    setAnswers(updated);
    next(updated);
  }

  const footer = needsButton(step, answers) ? (
    <LockInButton
      title={save.isError ? 'Try again' : 'Lock In'}
      onPress={() => next()}
      disabled={!isAnswered(step, answers)}
      busy={save.isPending}
    />
  ) : undefined;

  return (
    <Screen
      header={
        <StepHeader
          step={index + 1}
          of={FLOW_LENGTH}
          onBack={index > 0 && !save.isPending ? () => setIndex(index - 1) : undefined}
        />
      }
      footer={footer}
    >
      {step === 'goal' ? <Label>Let’s build your plan</Label> : null}
      {step === 'history' && answers.goal ? (
        // The goal's echo: proof we listened, without a screen of its own.
        <Card style={styles.echo}>
          <Tick size={22} />
          <View style={styles.grow}>
            <Body>{echoFor(answers.goal)}</Body>
          </View>
        </Card>
      ) : null}
      <Title>{question.title}</Title>
      <Body muted>{question.why}</Body>

      <AnswerChoices step={step} answers={answers} onChange={setAnswers} onPick={pick} busy={save.isPending} />
      {step === 'goal' ? (
        // ADR 0042: someone moving from the web app (or another phone) keeps their account.
        <>
          <TextButton title="Already training with us? I have a code" onPress={() => router.push('/i-have-a-code')} />
          {/* ADR 0051: a new phone or a reinstall. Below the question, never before it. */}
          <Returning />
        </>
      ) : null}

      {save.isPending && !footer ? <Body muted>Saving your answers…</Body> : null}
      {save.isError ? <Body>{describeError(save.error)}</Body> : null}
    </Screen>
  );
}

/** Back on a new phone: Google opens their account at once. A Google account that's new here
 * is simply saved to this one, and the questions carry on. */
function Returning() {
  const me = useMe();
  if (me.data?.is_guest === false) return <Body muted>{SAVED_LINE}</Body>;
  return <SignInWithGoogle nothingToLose />;
}

const useStyles = makeStyles(() => ({
  echo: { flexDirection: 'row', alignItems: 'flex-start', gap: space.s + 4 },
  grow: { flex: 1 },
}));
