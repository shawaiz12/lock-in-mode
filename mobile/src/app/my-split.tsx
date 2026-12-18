/**
 * "Your split" (ADR 0047), from Settings → Your plan and Home. Switch to a ready-made split
 * the rules allow for their days, time, kit and level (free), go back to the app's pick,
 * or open "Build your own" (Lock In Pro, free to try). Switching starts a new block now,
 * like changing an answer (ADR 0043), after one sheet that says so.
 *
 * Not while a workout on this phone is unfinished or waiting to send, and not offline.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { getSplit, pickSplit, type RoutineKind } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { routineLabel } from '@/features/plan/format';
import { OURS_HINT, ownHint, SWITCH_LINE, weekLine } from '@/features/split/words';
import { useJournal } from '@/state/journal';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Choice, ErrorView, Label, Loading, LockInButton, Screen, Sheet, TextButton, Title } from '@/ui/kit';
import { makeStyles } from '@/ui/theme';

export default function MySplit() {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const waiting = useJournal().journal;
  const split = useQuery({ queryKey: keys.split, queryFn: getSplit, staleTime: 0 });
  const [draft, setDraft] = useState<RoutineKind | null | undefined>(undefined);
  const [confirming, setConfirming] = useState(false);
  const save = useMutation({
    mutationFn: (kind: RoutineKind | null) => pickSplit(kind),
    onSuccess: async (updated) => {
      queryClient.setQueryData(keys.split, updated);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: keys.plan }),
        queryClient.invalidateQueries({ queryKey: ['workout'] }),
        queryClient.invalidateQueries({ queryKey: ['me'] }),
        queryClient.invalidateQueries({ queryKey: keys.profile }),
      ]);
      setConfirming(false);
      router.dismissTo('/plan');
    },
  });

  if (split.data === undefined) {
    if (split.isError) return <ErrorView message={describeError(split.error)} onRetry={() => void split.refetch()} />;
    return <Loading message="Loading your split…" />;
  }
  const data = split.data;
  // Their own split is picked in the builder, so here it reads as "not a ready-made one".
  const saved = data.split === 'custom' ? 'custom' : data.split;
  const chosen = draft === undefined ? saved : draft;
  const unsent = waiting !== null && !waiting.done;
  const blocked = unsent || !online;
  const changed = chosen !== saved && chosen !== 'custom';

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Your split</Title>
        </View>
      }
      footer={
        changed ? (
          <LockInButton title="Switch split" disabled={blocked} onPress={() => setConfirming(true)} />
        ) : undefined
      }
    >
      {data.current ? <Body muted>{`This block: ${routineLabel(data.current)}.`}</Body> : null}

      <Label>Ready-made</Label>
      {data.options.length > 0 ? (
        <>
          <Choice label="Let the app choose (recommended)" hint={OURS_HINT} selected={chosen === null} onPress={() => setDraft(null)} />
          {data.options.map((option) => (
            <Choice
              key={option.split}
              label={routineLabel(option.split)}
              hint={weekLine(option.sessions)}
              selected={chosen === option.split}
              onPress={() => setDraft(option.split)}
            />
          ))}
        </>
      ) : (
        <Body muted>Your goal, days and time have one right shape for now. It changes when they do.</Body>
      )}

      <Label>Your own split</Label>
      {data.can_build ? (
        <Choice
          label="Build your own"
          hint={ownHint(data)}
          selected={data.split === 'custom'}
          onPress={() => router.push('/build-my-split' as Href)}
        />
      ) : (
        <Body muted>Your own split is for building muscle or strength.</Body>
      )}

      {unsent ? (
        <Body>Finish today’s workout first, and let it send. Then switch your split.</Body>
      ) : !online ? (
        <Body>Connect to switch your split.</Body>
      ) : null}
      {changed ? <TextButton title="Keep my split" onPress={() => setDraft(undefined)} /> : null}

      {confirming && chosen !== 'custom' ? (
        <Sheet visible onClose={save.isPending ? () => {} : () => setConfirming(false)}>
          <Title>{`Switch to ${chosen === null ? 'the app’s pick' : routineLabel(chosen)}?`}</Title>
          <Body>{SWITCH_LINE}</Body>
          {save.isError ? <Body>{describeError(save.error)}</Body> : null}
          <LockInButton
            title="Switch and start a new block"
            busy={save.isPending}
            onPress={() => save.mutate(chosen === undefined ? null : chosen)}
          />
          <TextButton title="Not now" onPress={() => setConfirming(false)} />
        </Sheet>
      ) : null}
    </Screen>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
}));
