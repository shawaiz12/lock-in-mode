/**
 * "/my-workouts": every workout they've finished, newest first (ADR 0056). Free. From
 * Home's lifetime row and "Your progress". Tap one: every set of it.
 */
import { useInfiniteQuery } from '@tanstack/react-query';
import { router } from 'expo-router';
import { View } from 'react-native';

import { getPastWorkouts } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { keys } from '@/state/startup';
import { AdCard } from '@/ui/ad-card';
import { BackButton, Body, Card, ErrorView, Loading, OutlineButton, Screen, Title } from '@/ui/kit';
import { PastWorkoutList } from '@/ui/past-workouts';
import { makeStyles } from '@/ui/theme';

export default function MyWorkoutsScreen() {
  const styles = useStyles();
  const past = useInfiniteQuery({
    queryKey: keys.pastWorkouts,
    queryFn: ({ pageParam }) => getPastWorkouts(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (page) => page.next,
  });
  if (past.data === undefined) {
    if (past.isPending) return <Loading />;
    return <ErrorView message={describeError(past.error)} onRetry={() => past.refetch()} />;
  }
  const workouts = past.data.pages.flatMap((page) => page.workouts);

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Your workouts</Title>
        </View>
      }
    >
      {workouts.length === 0 ? (
        <Card>
          <Body>Every workout you finish is kept here, set by set.</Body>
        </Card>
      ) : (
        <>
          <PastWorkoutList workouts={workouts} />
          <AdCard />
        </>
      )}
      {past.isFetchNextPageError ? <Body muted>{describeError(past.error)}</Body> : null}
      {past.hasNextPage ? (
        <OutlineButton
          title={past.isFetchingNextPage ? 'Loading…' : 'Show older workouts'}
          onPress={() => (past.isFetchingNextPage ? undefined : void past.fetchNextPage())}
        />
      ) : null}
    </Screen>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
}));
