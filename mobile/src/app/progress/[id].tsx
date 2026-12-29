/**
 * One lift over time (ADR 0041, Pro): the graph of each workout's top set with new bests
 * in gold, "since your first workout", every new best as it happened, and every workout.
 *
 * Reached from "Your progress" by Pro users. A free user who lands here anyway (an old
 * link, Pro just ended) gets 403 pro_required and a way to the Pro screen, never a blank.
 */
import { useQuery } from '@tanstack/react-query';
import { type Href, router, useLocalSearchParams } from 'expo-router';
import { View } from 'react-native';

import { getExerciseHistory } from '@/api/endpoints';
import { describeError, isApiError } from '@/api/problem';
import { bestLine, dayLabel, sinceFirstLine, valueText, workoutsLine } from '@/features/history/words';
import { keys } from '@/state/startup';
import { BackButton, Body, Card, ErrorView, Label, Loading, OutlineButton, Row, RowGroup, Screen, Title } from '@/ui/kit';
import { LiftChart } from '@/ui/progress';
import { makeStyles } from '@/ui/theme';

const MEASURE_LABEL = {
  weight: 'Heaviest set each workout',
  help: 'Least help each workout (less is better)',
  reps: 'Most reps in a set each workout',
  seconds: 'Longest hold each workout',
} as const;

export default function LiftScreen() {
  const styles = useStyles();
  const { id } = useLocalSearchParams<{ id: string }>();
  const lift = useQuery({
    queryKey: keys.liftHistory(id),
    queryFn: () => getExerciseHistory(id),
    retry: (count, error) => !isApiError(error, 'pro_required') && !isApiError(error, 'exercise_not_trained') && count < 2,
  });
  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
    </View>
  );

  if (lift.data === undefined) {
    if (lift.isPending) return <Loading />;
    if (isApiError(lift.error, 'pro_required')) {
      return (
        <Screen header={header}>
          <Title>Every lift over time</Title>
          <Card>
            <Body>This graph and every best are part of Lock In Pro.</Body>
            <OutlineButton title="See Pro ›" onPress={() => router.replace('/lock-in-pro?from=pro_feature' as Href)} />
          </Card>
        </Screen>
      );
    }
    if (isApiError(lift.error, 'exercise_not_trained')) {
      return <ErrorView message="Nothing logged for this lift yet." onRetry={() => router.back()} />;
    }
    return <ErrorView message={describeError(lift.error)} onRetry={() => lift.refetch()} />;
  }
  const h = lift.data;
  const since = sinceFirstLine(h);

  return (
    <Screen header={header}>
      <Title>{h.exercise.name}</Title>
      <Label>{MEASURE_LABEL[h.measure]}</Label>
      <LiftChart history={h} />
      {since ? <Body>{since}</Body> : <Body muted>Your graph grows with every workout of this lift.</Body>}

      <Label>Every new best</Label>
      {h.bests.length === 0 ? (
        <Body muted>Beat your best set and it shows up here.</Body>
      ) : (
        <RowGroup>
          {[...h.bests].reverse().map((best, i) => (
            <Row
              key={best.at}
              title={dayLabel(best.at)}
              value={bestLine(best)}
              last={i === h.bests.length - 1}
            />
          ))}
        </RowGroup>
      )}

      <Label>{`Every workout · ${workoutsLine(h.points.length)}`}</Label>
      <RowGroup>
        {[...h.points].reverse().map((point, i) => (
          <Row
            key={point.finished_at}
            title={dayLabel(point.finished_at)}
            value={`${valueText(point.value, h.measure)} · ${point.sets} ${point.sets === 1 ? 'set' : 'sets'}`}
            last={i === h.points.length - 1}
          />
        ))}
      </RowGroup>
    </Screen>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
}));
