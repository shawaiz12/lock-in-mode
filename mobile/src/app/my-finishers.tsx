/**
 * Finishers (ADR 0050, Lock In Pro; free to look). One card per strength day of their week:
 * "None" or a move for the day's muscle (push-ups after chest, pull-ups after back), the
 * app's pick named. A finisher is as many good reps as they can, at the end of the day,
 * counted in their workout time.
 *
 * Pro: "Save my finishers" puts them in the workouts still to do. Free: the same screen,
 * and the button opens the Pro screen. Not while a workout is waiting to send, not offline.
 * .NET: a form bound to a dictionary of per-day choices.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { getFinishers, saveFinishers } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { appPickLine, dayLabel, type Draft, draftOf, intro, LOCKED_LINE, NONE, pick, sameDraft } from '@/features/finishers/words';
import { useJournal } from '@/state/journal';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Card, ErrorView, Label, Loading, LockInButton, Screen, TextButton, Title } from '@/ui/kit';
import { chunky, font, makeStyles, space } from '@/ui/theme';

export default function MyFinishers() {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const waiting = useJournal().journal;
  const finishers = useQuery({ queryKey: keys.finishers, queryFn: getFinishers, staleTime: 0 });
  const [draft, setDraft] = useState<Draft | null>(null);
  const save = useMutation({
    mutationFn: (days: Draft) => saveFinishers(days),
    onSuccess: async (updated) => {
      queryClient.setQueryData(keys.finishers, updated);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: keys.plan }),
        queryClient.invalidateQueries({ queryKey: ['workout'] }),
      ]);
      setDraft(null);
      router.back();
    },
  });

  if (finishers.data === undefined) {
    if (finishers.isError) return <ErrorView message={describeError(finishers.error)} onRetry={() => void finishers.refetch()} />;
    return <Loading message="Loading your finishers…" />;
  }
  const data = finishers.data;
  const saved = draftOf(data);
  const current = draft ?? saved;
  const unsent = waiting !== null && !waiting.done;

  let footer;
  if (!data.available) footer = undefined;
  else if (!data.pro) {
    footer = <LockInButton title="See Lock In Pro ›" onPress={() => router.push('/lock-in-pro?from=pro_feature' as Href)} />;
  } else {
    footer = (
      <LockInButton
        title="Save my finishers"
        busy={save.isPending}
        disabled={sameDraft(current, saved) || unsent || !online}
        onPress={() => save.mutate(current)}
      />
    );
  }

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Finishers</Title>
        </View>
      }
      footer={footer}
    >
      {!data.available ? (
        <Body>{data.why_not ?? ''}</Body>
      ) : (
        <>
          <Body>{intro(data)}</Body>
          {!data.pro ? <Body muted>{LOCKED_LINE}</Body> : null}
          {data.days.map((day) => (
            <Card key={day.key}>
              <Label>{dayLabel(day)}</Label>
              <View style={styles.chips}>
                <MoveChip label={NONE} on={current[day.key] === undefined} onPress={() => setDraft(pick(current, day.key, null))} />
                {day.choices.map((move) => (
                  <MoveChip
                    key={move.slug}
                    label={move.name}
                    on={current[day.key] === move.slug}
                    onPress={() => setDraft(pick(current, day.key, move.slug))}
                  />
                ))}
              </View>
              {appPickLine(day) ? <Body muted>{appPickLine(day)}</Body> : null}
            </Card>
          ))}
          {!online ? <Body>Connect to save your finishers.</Body> : null}
          {unsent ? <Body>Finish today’s workout first, and let it send. Then save your finishers.</Body> : null}
          {save.isError ? <Body>{describeError(save.error)}</Body> : null}
          {draft !== null ? <TextButton title="Start again" onPress={() => setDraft(null)} /> : null}
        </>
      )}
    </Screen>
  );
}

function MoveChip({ label, on, onPress }: { label: string; on: boolean; onPress: () => void }) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="radio"
      accessibilityState={{ selected: on }}
      accessibilityLabel={label}
      onPress={onPress}
      style={({ pressed }) => [styles.chip, on && styles.chipOn, pressed && styles.down]}
    >
      <Text style={[styles.chipText, on && styles.chipTextOn]}>{label}</Text>
    </Pressable>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: space.s, marginTop: space.s },
  chip: {
    ...chunky,
    borderColor: p.edge,
    backgroundColor: p.card,
    borderRadius: 999,
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: 14,
  },
  chipOn: { borderColor: p.brand, backgroundColor: p.chip },
  chipText: { fontFamily: font.bold, color: p.text, fontSize: 15 },
  chipTextOn: { color: p.chipText },
  down: { transform: [{ translateY: 2 }] },
}));
