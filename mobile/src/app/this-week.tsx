/**
 * "This week" (ADR 0055), from the week tile on Home and Settings → Your plan: a week that
 * doesn't fit the plan. Pick how many workouts fit, see what they'd be, one tap, back Home.
 * Their answers never change, and the normal week can come back until one is started.
 *
 * Not while a workout on this phone is unfinished or waiting to send, and not offline.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { changeThisWeek, getThisWeek, undoThisWeek } from '@/api/endpoints';
import { describeError, isApiError } from '@/api/problem';
import {
  INTRO,
  optionHint,
  question,
  soFar,
  spacingLine,
  splitName,
  startWith,
  streakNote,
  WAITS,
  workoutsWord,
} from '@/features/this-week/words';
import { useJournal } from '@/state/journal';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Choice, ErrorView, Label, Loading, LockInButton, Screen, TextButton, Title } from '@/ui/kit';
import { chunky, font, makeStyles } from '@/ui/theme';

type FitSplit = NonNullable<Parameters<typeof changeThisWeek>[1]>;

export default function ThisWeekScreen() {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const waiting = useJournal().journal;
  // Never from the cache: what still fits changes with every workout and every day.
  const week = useQuery({ queryKey: keys.thisWeek, queryFn: getThisWeek, staleTime: 0, gcTime: 0, enabled: online });
  const [picked, setPicked] = useState<number | null>(null);
  const [split, setSplit] = useState<FitSplit | null>(null);
  const save = useMutation({
    mutationFn: (change: { workouts: number; split: FitSplit } | null) =>
      change ? changeThisWeek(change.workouts, change.split) : undoThisWeek(),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: keys.plan }),
        queryClient.invalidateQueries({ queryKey: ['workout'] }),
        queryClient.invalidateQueries({ queryKey: keys.week }),
        queryClient.invalidateQueries({ queryKey: keys.muscles }), // "next up" changed
      ]);
      router.dismissTo('/plan');
    },
    // It moved on since this screen opened (another phone, midnight): look again.
    onError: (error) => {
      if (isApiError(error, 'week_doesnt_fit') || isApiError(error, 'week_started')) void week.refetch();
    },
  });

  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
      <Title>This week</Title>
    </View>
  );
  if (week.data === undefined) {
    if (!online) {
      return (
        <Screen header={header}>
          <Body>Connect to change your week.</Body>
        </Screen>
      );
    }
    if (isApiError(week.error, 'block_complete')) {
      return (
        <Screen header={header}>
          <Body>This block is done. Start your next one from Home, then you can change its first week.</Body>
        </Screen>
      );
    }
    if (week.isError) return <ErrorView message={describeError(week.error)} onRetry={() => void week.refetch()} />;
    return <Loading message="Looking at your week…" />;
  }
  const data = week.data;
  const workouts = picked ?? startWith(data);
  const options = data.choices.find((c) => c.workouts === workouts)?.options ?? [];
  // Their pick for this number, else what the week is now (nothing tapped yet), else ours.
  const wanted = split ?? (picked === null ? data.split : null);
  const option = options.find((o) => o.split === wanted) ?? options[0];
  const unsent = waiting !== null && !waiting.done;
  const blocked = unsent || !online;
  const already = picked === null && split === null; // nothing touched: nothing to save
  const intro = soFar(data);
  const spacing = option ? spacingLine(option) : null;
  const streak = workouts === null ? null : streakNote(data, workouts);

  return (
    <Screen
      header={header}
      footer={
        option && workouts !== null && !already ? (
          <LockInButton
            title={`Lock In: ${workoutsWord(workouts)}`}
            detail={splitName(option.split)}
            busy={save.isPending && save.variables !== null}
            disabled={blocked || save.isPending}
            onPress={() => save.mutate({ workouts, split: option.split })}
          />
        ) : undefined
      }
    >
      <Body muted>{INTRO}</Body>
      {intro ? <Body>{intro}</Body> : null}
      <Label>{question(data)}</Label>
      <View style={styles.numbers} accessibilityRole="radiogroup">
        {data.choices.map(({ workouts: n }) => (
          <Pressable
            key={n}
            accessibilityRole="radio"
            accessibilityLabel={workoutsWord(n)}
            accessibilityState={{ selected: n === workouts }}
            onPress={() => {
              setPicked(n);
              setSplit(null);
            }}
            style={({ pressed }) => [styles.number, n === workouts && styles.numberOn, pressed && styles.numberDown]}
          >
            <Text style={[styles.numberText, n === workouts && styles.numberTextOn]}>{n}</Text>
          </Pressable>
        ))}
      </View>

      {option ? (
        <>
          <Label>{options.length > 1 ? 'Train them as' : 'Your week'}</Label>
          {options.map((o, i) => (
            <Choice
              key={o.split}
              label={`${splitName(o.split)}${i === 0 && options.length > 1 ? ' (recommended)' : ''}`}
              hint={optionHint(o)}
              selected={o.split === option.split}
              onPress={() => setSplit(o.split)}
            />
          ))}
          {spacing ? <Body muted>{spacing}</Body> : null}
          {streak ? <Body muted>{streak}</Body> : null}
          <Body muted>{WAITS}</Body>
        </>
      ) : null}

      {unsent ? (
        <Body>Finish today’s workout first, and let it send. Then change your week.</Body>
      ) : !online ? (
        <Body>Connect to change your week.</Body>
      ) : null}
      {save.isError ? <Body>{describeError(save.error)}</Body> : null}
      {data.can_undo ? (
        <TextButton
          title={save.isPending && save.variables === null ? 'Bringing it back…' : 'Back to my normal week'}
          onPress={() => (blocked || save.isPending ? undefined : save.mutate(null))}
        />
      ) : null}
    </Screen>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  numbers: { flexDirection: 'row', gap: 8 },
  number: {
    ...chunky,
    flex: 1,
    maxWidth: 64,
    minHeight: 54,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 16,
  },
  numberOn: { backgroundColor: p.button, borderColor: p.buttonLip },
  numberDown: { borderBottomWidth: 2, marginTop: 3 },
  numberText: { fontFamily: font.heavy, color: p.text, fontSize: 20 },
  numberTextOn: { color: p.onButton },
}));
