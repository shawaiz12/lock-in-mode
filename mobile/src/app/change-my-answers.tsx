/**
 * "Change my answers" (ADR 0043), from Settings → Your plan. Each answer the plan is built
 * around is a row; tapping one opens the same question as onboarding, in a sheet. Nothing
 * is sent until "Save changes", then a sheet says what happens and asks once: the plan
 * is rebuilt at once for the new answers; streak, XP, bests and the buddy stay.
 *
 * Not while a workout on this phone is unfinished or waiting to send (rebuilding ends the
 * plan its sets belong to), and not offline. The level isn't here: it moves up by itself.
 * React: the sheet edits a draft copy, so closing it changes nothing.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { getProfileOrNull } from '@/api/endpoints';
import { describeError, isApiError } from '@/api/problem';
import {
  changedSteps,
  EDIT_STEPS,
  type EditStep,
  fromProfile,
  REBUILD_LINE,
  ROW_TITLES,
  rowValue,
  toChanges,
} from '@/features/answers/edit';
import { type Answers, echoFor, QUESTIONS } from '@/features/onboarding/flow';
import { useJournal } from '@/state/journal';
import { useOnline } from '@/state/online';
import { saveProfileChanges } from '@/state/profile';
import { keys } from '@/state/startup';
import { AnswerChoices } from '@/ui/answers';
import {
  BackButton,
  Body,
  Card,
  ErrorView,
  Loading,
  LockInButton,
  Row,
  RowGroup,
  Screen,
  Sheet,
  TextButton,
  Tick,
  Title,
} from '@/ui/kit';
import { makeStyles, space } from '@/ui/theme';

/** Read fresh every time the screen opens: another phone may have changed them. */
const FRESH = ['profile', 'to-change'] as const;

export default function ChangeMyAnswers() {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const waiting = useJournal().journal;
  const profile = useQuery({ queryKey: FRESH, queryFn: getProfileOrNull, staleTime: 0, gcTime: 0 });
  const [draft, setDraft] = useState<Answers | null>(null);
  const [editing, setEditing] = useState<EditStep | null>(null);
  const [confirming, setConfirming] = useState(false);

  const saved = profile.data ? fromProfile(profile.data) : null;
  const answers = draft ?? saved;
  const changed = saved && answers ? changedSteps(saved, answers) : [];
  const unsent = waiting !== null && !waiting.done;

  const save = useMutation({
    mutationFn: (final: Answers) => saveProfileChanges(toChanges(final)),
    onSuccess: async (updated) => {
      queryClient.setQueryData(keys.profile, updated);
      // The plan was rebuilt on the server: Home and everything drawn from it reload.
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: keys.plan }),
        queryClient.invalidateQueries({ queryKey: ['workout'] }),
        queryClient.invalidateQueries({ queryKey: ['me'] }),
      ]);
      setConfirming(false);
      router.dismissTo('/plan');
    },
    onError: (error) => {
      // The level moved up elsewhere since this screen loaded: load the answers again.
      if (isApiError(error, 'level_is_automatic')) void profile.refetch();
    },
  });

  if (!answers) {
    if (profile.isError) return <ErrorView message={describeError(profile.error)} onRetry={() => void profile.refetch()} />;
    return <Loading message="Loading your answers…" />;
  }

  const blocked = unsent || !online;
  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Your answers</Title>
        </View>
      }
      footer={
        <LockInButton
          title="Save changes"
          disabled={changed.length === 0 || blocked}
          onPress={() => setConfirming(true)}
        />
      }
    >
      <Body muted>What your plan is built around. Change any of them and your plan is rebuilt to fit.</Body>
      <RowGroup>
        {EDIT_STEPS.map((step, i) => (
          <Row
            key={step}
            title={changed.includes(step) ? `${ROW_TITLES[step]} · changed` : ROW_TITLES[step]}
            value={rowValue(step, answers)}
            onPress={() => setEditing(step)}
            last={i === EDIT_STEPS.length - 1}
          />
        ))}
      </RowGroup>
      {changed.includes('goal') ? (
        // The goal's echo, as in onboarding: what the new goal changes.
        <Card style={styles.echo}>
          <Tick size={22} />
          <View style={styles.grow}>
            <Body>{echoFor(answers.goal)}</Body>
          </View>
        </Card>
      ) : null}
      <Body muted>Your level isn’t here: it moves up by itself as you train.</Body>
      {unsent ? (
        <Body>Finish today’s workout first, and let it send. Then change your answers.</Body>
      ) : !online ? (
        <Body>Connect to change your answers.</Body>
      ) : null}
      {changed.length > 0 && !blocked ? (
        <TextButton title="Undo my changes" onPress={() => setDraft(null)} />
      ) : null}

      {editing ? (
        <QuestionSheet
          step={editing}
          answers={answers}
          onDone={(updated) => {
            setDraft(updated);
            setEditing(null);
          }}
          onClose={() => setEditing(null)}
        />
      ) : null}
      {confirming ? (
        <Sheet visible onClose={save.isPending ? () => {} : () => setConfirming(false)}>
          <Title>Rebuild your plan?</Title>
          <Body>{REBUILD_LINE}</Body>
          {save.isError ? (
            <Body>
              {isApiError(save.error, 'level_is_automatic')
                ? 'Your level moved up on another phone. Your answers are loaded again: check them and save.'
                : describeError(save.error)}
            </Body>
          ) : null}
          <LockInButton
            title={save.isError ? 'Try again' : 'Rebuild my plan'}
            busy={save.isPending}
            disabled={blocked}
            onPress={() => save.mutate(answers)}
          />
          <TextButton title="Not now" onPress={() => (save.isPending ? undefined : setConfirming(false))} />
        </Sheet>
      ) : null}
    </Screen>
  );
}

/** One question, as in onboarding. Single choices are done in one tap; home kit and sore
 * areas need "Done". Closing the sheet keeps the answer as it was. */
function QuestionSheet({
  step,
  answers,
  onDone,
  onClose,
}: {
  step: EditStep;
  answers: Answers;
  onDone: (updated: Answers) => void;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState(answers);
  const question = QUESTIONS[step];
  const needsDone = step === 'limits' || (step === 'where' && draft.location === 'home');
  return (
    <Sheet visible onClose={onClose}>
      <Title>{question.title}</Title>
      <Body muted>{question.why}</Body>
      <AnswerChoices step={step} answers={draft} onChange={setDraft} onPick={onDone} />
      {needsDone ? <LockInButton title="Done" onPress={() => onDone(draft)} /> : null}
      <TextButton title="Cancel" onPress={onClose} />
    </Sheet>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  echo: { flexDirection: 'row', alignItems: 'flex-start', gap: space.s + 4 },
  grow: { flex: 1 },
}));
