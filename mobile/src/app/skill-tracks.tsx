/**
 * Skill tracks (ADR 0048, Lock In Pro; free to look). Each track is a card: its steps with
 * their targets, where they are, and Start / Stop. Starting puts the step's 2 sets at the
 * start of the workouts that train that movement, from the next workout on. Up to two run
 * at once. Stopping is free and keeps the step.
 *
 * Free: tapping Start opens the Pro screen. A track their kit, limits or level don't allow
 * says why, in plain words. Offline: nothing to tap.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { getTracks, type SkillTrack, startTrack, stopTrack, type TracksRead } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { LOCKED_LINE, progressLine, running, TRACK_NAMES, TRACKS_INTRO, TWO_RUNNING, targetLine } from '@/features/tracks/words';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Card, Choice, ErrorView, Label, Loading, OutlineButton, Screen, TextButton, Title } from '@/ui/kit';
import { makeStyles } from '@/ui/theme';

export default function SkillTracks() {
  const styles = useStyles();
  const online = useOnline();
  const queryClient = useQueryClient();
  const tracks = useQuery({ queryKey: keys.tracks, queryFn: getTracks, staleTime: 0 });
  const [choosing, setChoosing] = useState<SkillTrack | null>(null);
  const [from, setFrom] = useState<string | null>(null);
  const after = (updated: TracksRead) => {
    queryClient.setQueryData(keys.tracks, updated);
    void queryClient.invalidateQueries({ queryKey: keys.plan });
    void queryClient.invalidateQueries({ queryKey: ['workout'] });
    setChoosing(null);
  };
  const start = useMutation({ mutationFn: (v: { track: SkillTrack; step: string | null }) => startTrack(v.track, v.step), onSuccess: after });
  const stop = useMutation({ mutationFn: (track: SkillTrack) => stopTrack(track), onSuccess: after });

  if (tracks.data === undefined) {
    if (tracks.isError) return <ErrorView message={describeError(tracks.error)} onRetry={() => void tracks.refetch()} />;
    return <Loading message="Loading your tracks…" />;
  }
  const data = tracks.data;
  const full = running(data) >= data.max_active;
  const busy = start.isPending || stop.isPending;

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Skill tracks</Title>
        </View>
      }
    >
      <Body>{TRACKS_INTRO}</Body>
      {!data.pro ? <Body muted>{LOCKED_LINE}</Body> : null}
      {!online ? <Body>Connect to start or stop a track.</Body> : null}

      {data.tracks.map((track) => (
        <Card key={track.track}>
          <Label>{TRACK_NAMES[track.track]}</Label>
          <Body>{progressLine(track)}</Body>
          {track.steps.map((step, i) => (
            <Body key={step.slug} muted={step.slug !== track.step}>
              {`${i + 1}. ${step.name} · ${targetLine(step)}`}
            </Body>
          ))}
          {track.why_not ? (
            <Body muted>{track.why_not}</Body>
          ) : track.active ? (
            <TextButton title="Stop this track" onPress={() => stop.mutate(track.track)} />
          ) : !data.pro ? (
            <OutlineButton title="See Lock In Pro ›" onPress={() => router.push('/lock-in-pro?from=pro_feature' as Href)} />
          ) : full ? (
            <Body muted>{TWO_RUNNING}</Body>
          ) : choosing === track.track ? (
            <>
              <Label>Start from</Label>
              {track.steps.map((step) => (
                <Choice
                  key={step.slug}
                  label={step.name}
                  hint={targetLine(step)}
                  selected={(from ?? track.step ?? track.steps[0]?.slug) === step.slug}
                  onPress={() => setFrom(step.slug)}
                />
              ))}
              <OutlineButton
                title={track.done_at ? 'Start again' : 'Start this track'}
                disabled={!online || busy}
                onPress={() => start.mutate({ track: track.track, step: from ?? track.step ?? null })}
              />
              <TextButton title="Not now" onPress={() => setChoosing(null)} />
            </>
          ) : (
            <OutlineButton
              title={track.step && !track.done_at ? 'Go on with this track' : track.done_at ? 'Do it again' : 'Start'}
              disabled={!online || busy}
              onPress={() => {
                setFrom(null);
                setChoosing(track.track);
              }}
            />
          )}
        </Card>
      ))}
      {start.isError ? <Body>{describeError(start.error)}</Body> : null}
      {stop.isError ? <Body>{describeError(stop.error)}</Body> : null}
    </Screen>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
}));
