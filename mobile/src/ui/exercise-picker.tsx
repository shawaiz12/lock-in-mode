/**
 * Picking an exercise from the library: instead of one in the workout, or one more (ADR 0057,
 * 0061). The edit screen and the workout player share it.
 *
 * The same muscles come first, always (his rule): taking a place shows that exercise's own
 * muscle, the closest match on top; adding shows the muscles of today's workout. Everything
 * else is one tap further, and a search looks everywhere.
 */
import { useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';

import type { EditChoice, EditTrains, MuscleGroup } from '@/api/endpoints';
import { found, musclesOf } from '@/features/edit/draft';
import { choiceLine, choiceNote } from '@/features/edit/words';
import { GROUP_NAMES } from '@/features/muscles/words';
import { BackButton, Body, Label, OutlineButton, Screen, Title } from '@/ui/kit';
import { chunky, font, makeStyles, space, usePalette } from '@/ui/theme';

export function ExercisePicker({
  choices,
  trains,
  used,
  circuit,
  instead,
  onPick,
  onClose,
}: {
  choices: readonly EditChoice[];
  /** What the exercises in the workout train. */
  trains: readonly EditTrains[];
  /** The exercises in the workout now: never offered again. */
  used: ReadonlySet<string>;
  circuit: boolean;
  /** The exercise to take the place of. null: one more. */
  instead: { exerciseId: string; name: string } | null;
  onPick: (choice: EditChoice) => void;
  onClose: () => void;
}) {
  const styles = useStyles();
  const palette = usePalette();
  const place = instead ? whatItTrains(instead.exerciseId, trains, choices) : null;
  const { today, others } = musclesOf(choices, trains);
  const start = place?.muscle ?? today[0] ?? others[0] ?? null;
  const [muscle, setMuscle] = useState<MuscleGroup | null>(start);
  const [everything, setEverything] = useState(start === null);
  const [search, setSearch] = useState('');
  const searching = search.trim() !== '';
  const list = found(choices, used, { muscle, search, instead: place, today });
  const first = place?.muscle ? [place.muscle] : today;
  const shown = everything ? [...first, ...today, ...others].filter((m, i, all) => all.indexOf(m) === i) : first;

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={onClose} />
          <View style={styles.grow}>
            <Title>{instead ? 'Pick another' : 'Add an exercise'}</Title>
          </View>
        </View>
      }
    >
      <Body muted>
        {instead
          ? `Instead of ${instead.name}. Same muscle first, the closest match on top.`
          : 'The muscles you’re training today come first.'}
      </Body>
      <TextInput
        style={styles.search}
        value={search}
        onChangeText={setSearch}
        placeholder="Search by name"
        placeholderTextColor={palette.muted}
        accessibilityLabel="Search exercises"
        autoCorrect={false}
        returnKeyType="search"
      />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.chips} keyboardShouldPersistTaps="handled">
        {shown.map((m) => {
          const on = !searching && m === muscle;
          return (
            <Pressable
              key={m}
              accessibilityRole="radio"
              accessibilityState={{ selected: on }}
              accessibilityLabel={GROUP_NAMES[m]}
              onPress={() => {
                setMuscle(m);
                setSearch('');
              }}
              style={[styles.chip, on && styles.chipOn]}
            >
              <Text style={[styles.chipText, on && styles.chipTextOn]}>{GROUP_NAMES[m]}</Text>
            </Pressable>
          );
        })}
      </ScrollView>
      {list.length === 0 ? (
        <Body muted>{searching ? 'Nothing with that name for your equipment.' : 'Everything for this muscle is in your workout.'}</Body>
      ) : (
        <View style={styles.list}>
          {list.map((choice, index) => {
            const note = choiceNote(choice);
            const numbers = choiceLine(choice, circuit);
            const closest = instead !== null && index === 0 && !searching && muscle === place?.muscle;
            // A search mixes muscles: say which one each is for.
            const trainsWhat = searching && choice.muscle ? `${GROUP_NAMES[choice.muscle]} · ${numbers}` : numbers;
            return (
              <Pressable
                key={choice.exercise.id}
                accessibilityRole="button"
                accessibilityLabel={[choice.exercise.name, trainsWhat, note].filter(Boolean).join(', ')}
                onPress={() => onPick(choice)}
                style={({ pressed }) => [styles.row, closest && styles.rowClosest, pressed && styles.down]}
              >
                <View style={styles.grow}>
                  {closest ? <Label>Closest match</Label> : null}
                  <Text style={styles.name}>{choice.exercise.name}</Text>
                  <Text style={styles.meta}>{trainsWhat}</Text>
                  {note ? <Text style={styles.note}>{note}</Text> : null}
                </View>
                <Text style={styles.plus}>+</Text>
              </Pressable>
            );
          })}
        </View>
      )}
      {!everything && !searching ? <OutlineButton title="Other muscles" onPress={() => setEverything(true)} /> : null}
    </Screen>
  );
}

/** What the exercise trains: from the workout, or (one picked a moment ago, not saved yet)
 * from the library. */
function whatItTrains(id: string, trains: readonly EditTrains[], choices: readonly EditChoice[]): EditTrains | null {
  const there = trains.find((t) => t.exercise_id === id);
  if (there) return there;
  const picked = choices.find((c) => c.exercise.id === id);
  return picked ? { exercise_id: id, muscle: picked.muscle, heads: picked.heads, movement: picked.movement } : null;
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  list: { gap: space.s },
  row: {
    ...chunky,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: p.card,
    borderColor: p.keyEdge,
    borderRadius: 18,
    paddingHorizontal: 14,
    paddingVertical: 12,
    minHeight: 60,
  },
  rowClosest: { borderColor: p.brand },
  down: { borderBottomWidth: 2, marginTop: 3 },
  name: { fontFamily: font.bold, color: p.text, fontSize: 16 },
  meta: { fontFamily: font.regular, color: p.muted, fontSize: 14, marginTop: 2 },
  note: { fontFamily: font.semibold, color: p.text, fontSize: 13, marginTop: 2 },
  plus: { fontFamily: font.heavy, color: p.brand, fontSize: 24 },
  search: {
    ...chunky,
    borderBottomWidth: 2,
    backgroundColor: p.card,
    borderColor: p.keyEdge,
    borderRadius: 16,
    paddingHorizontal: 14,
    minHeight: 50,
    fontFamily: font.regular,
    color: p.text,
    fontSize: 16,
  },
  chips: { gap: space.s, paddingRight: space.m },
  chip: {
    ...chunky,
    borderColor: p.keyEdge,
    backgroundColor: p.card,
    borderRadius: 999,
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: 14,
  },
  chipOn: { borderColor: p.brand, backgroundColor: p.chip },
  chipText: { fontFamily: font.bold, color: p.text, fontSize: 15 },
  chipTextOn: { color: p.chipText },
}));
