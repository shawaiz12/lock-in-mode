/** Past workouts as tappable rows (ADR 0056): the latest three on "Your progress", all of
 * them on "Your workouts". A tap opens one, set by set. */
import { type Href, router } from 'expo-router';
import { Pressable, Text, View } from 'react-native';

import type { PastWorkout } from '@/api/endpoints';
import { pastDay, pastLine } from '@/features/past-workouts/words';
import { chunky, font, makeStyles } from '@/ui/theme';

export function PastWorkoutList({ workouts }: { workouts: PastWorkout[] }) {
  const styles = useStyles();
  return (
    <View style={styles.list}>
      {workouts.map((w, i) => (
        <Pressable
          key={w.workout_id}
          accessibilityRole="button"
          accessibilityLabel={`${w.title}, ${pastDay(w.finished_at)}, ${pastLine(w)}`}
          accessibilityHint="Opens every set"
          onPress={() => router.push(`/my-workouts/${w.workout_id}` as Href)}
          style={({ pressed }) => [styles.row, i < workouts.length - 1 && styles.line, pressed && styles.down]}
        >
          <View style={styles.grow}>
            <Text style={styles.name}>{w.title}</Text>
            <Text style={styles.meta}>{pastLine(w)}</Text>
          </View>
          <Text style={styles.day}>{pastDay(w.finished_at)}</Text>
          <Text style={styles.chevron}>›</Text>
        </Pressable>
      ))}
    </View>
  );
}

const useStyles = makeStyles((p) => ({
  list: { ...chunky, backgroundColor: p.card, borderColor: p.edge, borderRadius: 20, overflow: 'hidden' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingHorizontal: 14, paddingVertical: 12, minHeight: 56 },
  line: { borderBottomWidth: 1, borderBottomColor: p.line },
  down: { backgroundColor: p.chip },
  grow: { flex: 1 },
  name: { fontFamily: font.bold, color: p.text, fontSize: 16 },
  meta: { fontFamily: font.regular, color: p.muted, fontSize: 13, marginTop: 2 },
  day: { fontFamily: font.semibold, color: p.muted, fontSize: 13 },
  chevron: { fontFamily: font.heavy, color: p.muted, fontSize: 18 },
}));
