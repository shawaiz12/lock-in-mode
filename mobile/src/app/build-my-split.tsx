/**
 * "Build your split" (ADR 0047, Lock In Pro; free to try). One card per training day: tap
 * the areas it trains, or make it an easy day. It starts from the week they have now (or
 * their saved split). The plan check runs on the server as they tap: it blocks only a
 * missing area, the same muscle two days running (in every order) and too many hard days;
 * everything else is a tip. The week the app would lay out is shown, so a moved day is
 * no surprise.
 *
 * Each day shows about how long it takes in full (ADR 0049). When their time per workout
 * cuts a day, the sheet offers the time that keeps every day whole first, or keeping theirs.
 *
 * Pro: "Save and start a new block", after one sheet. Free: the same screen, and the button
 * opens the Pro screen. Not while a workout is waiting to send, and not offline.
 * .NET: a form bound to a draft, with server-side validation on every change.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { checkOwnSplit, getSplit, type NewTime, saveOwnSplit, type SplitArea } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import {
  AREA_NAMES,
  AREAS,
  BUILD_INTRO,
  cutLine,
  dayLine,
  LOCKED_LINE,
  sameDays,
  SWITCH_LINE,
  timeButtons,
  toggleArea,
  weekdayLine,
} from '@/features/split/words';
import { useJournal } from '@/state/journal';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Card, ErrorView, Label, Loading, LockInButton, Screen, Sheet, TextButton, Title } from '@/ui/kit';
import { chunky, font, makeStyles, space } from '@/ui/theme';

export default function BuildMySplit() {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const waiting = useJournal().journal;
  const split = useQuery({ queryKey: keys.split, queryFn: getSplit, staleTime: 0 });
  const [draft, setDraft] = useState<SplitArea[][] | null>(null);
  const [confirming, setConfirming] = useState(false);
  const days = draft ?? split.data?.start_from ?? null;
  const check = useQuery({
    queryKey: ['me', 'split', 'check', days],
    queryFn: () => checkOwnSplit(days ?? []),
    enabled: days !== null && online,
    placeholderData: keepPreviousData,
  });
  const save = useMutation({
    mutationFn: ({ final, newTime }: { final: SplitArea[][]; newTime?: NewTime }) => saveOwnSplit(final, newTime),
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

  if (split.data === undefined || days === null) {
    if (split.isError) return <ErrorView message={describeError(split.error)} onRetry={() => void split.refetch()} />;
    return <Loading message="Loading your week…" />;
  }
  const data = split.data;
  const unsent = waiting !== null && !waiting.done;
  const result = check.data;
  const ok = result?.ok === true && !check.isPlaceholderData;
  const unchanged = data.split === 'custom' && data.custom_fits && sameDays(days, data.custom);
  const cut = ok && result?.cut === true;
  const [raise, keep] = timeButtons('Save', result?.minutes_per_session ?? null, result?.fits_in ?? null);

  let footer;
  if (!data.pro) {
    footer = <LockInButton title="See Lock In Pro ›" onPress={() => router.push('/lock-in-pro?from=pro_feature' as Href)} />;
  } else {
    footer = (
      <LockInButton
        title="Save my split"
        disabled={!ok || unchanged || unsent || !online}
        onPress={() => setConfirming(true)}
      />
    );
  }

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Build your split</Title>
        </View>
      }
      footer={footer}
    >
      <Body>{BUILD_INTRO}</Body>
      {!data.pro ? <Body muted>{LOCKED_LINE}</Body> : null}

      {days.map((areas, day) => (
        <Card key={day}>
          <Label>{`Day ${day + 1} · ${dayLine(areas)}`}</Label>
          <View style={styles.chips}>
            {AREAS.map((area) => (
              <AreaChip
                key={area}
                label={AREA_NAMES[area]}
                on={areas.includes(area)}
                onPress={() => setDraft(toggleArea(days, day, area))}
              />
            ))}
            <AreaChip label="Easy day" on={areas.length === 0} onPress={() => setDraft(toggleArea(days, day, 'easy'))} />
          </View>
        </Card>
      ))}

      {!online ? (
        <Body>Connect to check your split.</Body>
      ) : result ? (
        <>
          {result.problems.map((problem) => (
            <Body key={problem.code}>{`✋ ${problem.text}`}</Body>
          ))}
          {result.week.length > 0 ? (
            <>
              <Label>Your week</Label>
              {result.week.map((d) => (
                <Body key={d.weekday} muted>
                  {weekdayLine(d.weekday, d.title, d.minutes)}
                </Body>
              ))}
            </>
          ) : null}
          {result.cut ? <Body>{cutLine(result.minutes_per_session, result.fits_in)}</Body> : null}
          {result.tips.map((tip) => (
            <Body key={tip} muted>{`Tip: ${tip}`}</Body>
          ))}
        </>
      ) : null}
      {unsent ? <Body>Finish today’s workout first, and let it send. Then save your split.</Body> : null}
      {draft !== null ? <TextButton title="Start again" onPress={() => setDraft(null)} /> : null}

      {confirming ? (
        <Sheet visible onClose={save.isPending ? () => {} : () => setConfirming(false)}>
          <Title>Start your own split?</Title>
          <Body>{SWITCH_LINE}</Body>
          {save.isError ? <Body>{describeError(save.error)}</Body> : null}
          {cut && result ? (
            <>
              <Body>{cutLine(result.minutes_per_session, result.fits_in)}</Body>
              <LockInButton
                title={raise}
                busy={save.isPending}
                onPress={() => save.mutate({ final: days, newTime: { minutes: result.fits_in } })}
              />
              <TextButton title={keep} onPress={() => save.mutate({ final: days })} />
            </>
          ) : (
            <LockInButton title="Save and start a new block" busy={save.isPending} onPress={() => save.mutate({ final: days })} />
          )}
          <TextButton title="Not now" onPress={() => setConfirming(false)} />
        </Sheet>
      ) : null}
    </Screen>
  );
}

function AreaChip({ label, on, onPress }: { label: string; on: boolean; onPress: () => void }) {
  const styles = useStyles();
  return (
    <Pressable
      accessibilityRole="checkbox"
      accessibilityState={{ checked: on }}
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
