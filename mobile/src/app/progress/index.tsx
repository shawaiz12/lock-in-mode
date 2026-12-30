/**
 * Your progress (ADR 0041), from the "new bests" tile on Home or "See how this block
 * compares" after a block.
 *
 *   Your workouts  free: the latest three, and a way to all of them (ADR 0056).
 *   Every lift   free: each trained exercise, first top set → best ("8 → 14 reps").
 *                Tap one: its graph and every best (Pro), or the Pro screen.
 *   Blocks       Pro: sets per block and each block's numbers. Free: a labelled example
 *                and a way to Pro.
 *
 * Real progress is the headline for everyone; Pro shows every step of it.
 */
import { type UseQueryResult, useQuery } from '@tanstack/react-query';
import { type Href, router, useLocalSearchParams } from 'expo-router';
import { Pressable, Text, View } from 'react-native';
import Svg, { Path, Rect } from 'react-native-svg';

import { type BlockTrend, type ExerciseProgress, getBlockTrends, getHistory, getPastWorkouts } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { blockLine, blockTitle, changeLine, isBetter, workoutsLine } from '@/features/history/words';
import { keys } from '@/state/startup';
import { AdCard } from '@/ui/ad-card';
import { BackButton, Body, Card, ErrorView, Label, Loading, OutlineButton, Screen, Title } from '@/ui/kit';
import { PastWorkoutList } from '@/ui/past-workouts';
import { BlockBars, ExampleChart } from '@/ui/progress';
import { chunky, font, makeStyles, usePalette } from '@/ui/theme';

export default function ProgressScreen() {
  const styles = useStyles();
  const { from } = useLocalSearchParams<{ from?: string }>();
  // Opened after a block: a Pro screen from here counts as "block complete".
  const placement = from === 'block_complete' ? 'block_complete' : 'pro_feature';
  const toPro = () => router.push(`/lock-in-pro?from=${placement}` as Href);
  const history = useQuery({ queryKey: keys.history, queryFn: getHistory });
  const pro = history.data?.pro === true;
  const blocks = useQuery({ queryKey: keys.blocks, queryFn: getBlockTrends, enabled: pro });

  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
      <Title>Your progress</Title>
    </View>
  );
  if (history.data === undefined) {
    if (history.isPending) return <Loading />;
    return <ErrorView message={describeError(history.error)} onRetry={() => history.refetch()} />;
  }
  const lifts = history.data.exercises;

  return (
    <Screen header={header}>
      <LatestWorkouts />

      <Label>Every lift</Label>
      {lifts.length === 0 ? (
        <Card>
          <Body>Finish a workout and your lifts show up here, each with its best.</Body>
        </Card>
      ) : (
        <View style={styles.list}>
          {lifts.map((lift, i) => (
            <LiftRow
              key={lift.exercise.id}
              lift={lift}
              pro={pro}
              last={i === lifts.length - 1}
              onPress={() =>
                pro ? router.push(`/progress/${lift.exercise.id}` as Href) : toPro()
              }
            />
          ))}
        </View>
      )}
      {/* Only with something of theirs on the screen: Google wants no ads on empty ones. */}
      {lifts.length > 0 ? <AdCard /> : null}

      <Label>Blocks</Label>
      {pro ? (
        <BlockTrends blocks={blocks} />
      ) : (
        <Card>
          <Label>Lock In Pro</Label>
          <Body>Tap any lift to see it over time, with every new best, and see how each block compares.</Body>
          <ExampleChart />
          <OutlineButton title="See Pro ›" onPress={toPro} />
        </Card>
      )}
    </Screen>
  );
}

/** The last three workouts, and the way to every one. Nothing yet: no empty box here, the
 * lifts below already say what to do. */
function LatestWorkouts() {
  const latest = useQuery({ queryKey: keys.latestWorkouts, queryFn: () => getPastWorkouts(null, 3) });
  const workouts = latest.data?.workouts ?? [];
  if (workouts.length === 0) return null;
  return (
    <>
      <Label>Your workouts</Label>
      <PastWorkoutList workouts={workouts} />
      <OutlineButton title="All your workouts ›" onPress={() => router.push('/my-workouts' as Href)} />
    </>
  );
}

function BlockTrends({ blocks }: { blocks: UseQueryResult<BlockTrend[]> }) {
  if (blocks.data === undefined) {
    if (blocks.isPending) return <Body muted>Loading your blocks…</Body>;
    return <Body>{describeError(blocks.error)}</Body>;
  }
  if (blocks.data.length === 0) return <Body muted>Your first block shows up once it starts.</Body>;
  return (
    <>
      <BlockBars blocks={blocks.data} />
      <Card>
        {[...blocks.data].reverse().map((b) => (
          <View key={b.block}>
            <Label>{blockTitle(b)}</Label>
            <Body>{blockLine(b)}</Body>
          </View>
        ))}
      </Card>
    </>
  );
}

function LiftRow({
  lift,
  pro,
  last,
  onPress,
}: {
  lift: ExerciseProgress;
  pro: boolean;
  last: boolean;
  onPress: () => void;
}) {
  const styles = useStyles();
  const palette = usePalette();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${lift.exercise.name}, ${changeLine(lift)}, ${workoutsLine(lift.workouts)}`}
      accessibilityHint={pro ? 'Opens its graph and every best' : 'Part of Lock In Pro'}
      onPress={onPress}
      style={({ pressed }) => [styles.row, !last && styles.rowLine, pressed && styles.rowDown]}
    >
      <View style={styles.grow}>
        <Text style={styles.name}>{lift.exercise.name}</Text>
        <Text style={styles.meta}>{workoutsLine(lift.workouts)}</Text>
      </View>
      <Text style={[styles.change, isBetter(lift.best, lift.first, lift.measure) && { color: palette.goldText }]}>{changeLine(lift)}</Text>
      {pro ? <Text style={styles.chevron}>›</Text> : <LockIcon color={palette.muted} />}
    </Pressable>
  );
}

/** A small padlock: this opens with Pro. */
function LockIcon({ color }: { color: string }) {
  return (
    <Svg width={18} height={18} viewBox="0 0 24 24" fill="none" accessibilityElementsHidden>
      <Rect x={5} y={11} width={14} height={10} rx={2.5} stroke={color} strokeWidth={2.2} />
      <Path d="M8 11V8a4 4 0 0 1 8 0v3" stroke={color} strokeWidth={2.2} strokeLinecap="round" />
    </Svg>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  list: { ...chunky, backgroundColor: p.card, borderColor: p.edge, borderRadius: 20, overflow: 'hidden' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 14, paddingVertical: 12, minHeight: 56 },
  rowLine: { borderBottomWidth: 1, borderBottomColor: p.line },
  rowDown: { backgroundColor: p.chip },
  name: { fontFamily: font.bold, color: p.text, fontSize: 16 },
  meta: { fontFamily: font.regular, color: p.muted, fontSize: 13, marginTop: 2 },
  change: { fontFamily: font.heavy, color: p.text, fontSize: 15 },
  chevron: { fontFamily: font.heavy, color: p.muted, fontSize: 18, width: 22, textAlign: 'center' },
}));
