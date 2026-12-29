/**
 * "/my-workouts/<workout id>": one past workout, every set of it (ADR 0056). Tap a set to
 * fix a wrong number: the bests, graphs and next weight follow; XP and the streak stay.
 * Fixing needs a connection (the sets live on the server by now); looking doesn't, once
 * it was opened before.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { fixPastSet, getPastWorkout, type PastExercise, type PastSet, type PastWorkoutDetail } from '@/api/endpoints';
import { describeError, isApiError } from '@/api/problem';
import { bestText, FIX_LINE, fieldsOf, pastDay, pastNumbers, setText } from '@/features/past-workouts/words';
import type { Entry } from '@/features/player/entry';
import { partLabel } from '@/features/player/words';
import { keys } from '@/state/startup';
import {
  BackButton,
  Body,
  Card,
  ErrorView,
  Label,
  Loading,
  LockInButton,
  Screen,
  Sheet,
  TextButton,
  Title,
} from '@/ui/kit';
import { SetFields } from '@/ui/set-fields';
import { chunky, font, makeStyles, space } from '@/ui/theme';

type Editing = { exercise: PastExercise; set: PastSet };

const PARTS = ['warm_up', 'main', 'finisher', 'cool_down'] as const;
const FELT = { too_easy: 'Felt too easy', just_right: 'Felt just right', too_hard: 'Felt too hard' } as const;

export default function PastWorkoutScreen() {
  const styles = useStyles();
  const { id } = useLocalSearchParams<{ id: string }>();
  const past = useQuery({
    queryKey: keys.pastWorkout(id),
    queryFn: () => getPastWorkout(id),
    retry: (count, error) => !isApiError(error, 'past_workout_not_found') && count < 2,
  });
  const [editing, setEditing] = useState<Editing | null>(null);

  if (past.data === undefined) {
    if (past.isPending) return <Loading />;
    if (isApiError(past.error, 'past_workout_not_found')) {
      return (
        <ErrorView message="No sets were ticked in this workout." retryTitle="Back" onRetry={() => router.back()} />
      );
    }
    return <ErrorView message={describeError(past.error)} onRetry={() => past.refetch()} />;
  }
  const w = past.data;

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <View style={styles.grow}>
            <Title>{w.title}</Title>
          </View>
        </View>
      }
    >
      <Label>
        {pastDay(w.finished_at)} · Block {w.block}, week {w.week}
      </Label>
      <View style={styles.tiles}>
        {pastNumbers(w).map(([value, word]) => (
          <View key={word} style={styles.tile} accessible accessibilityLabel={`${value} ${word}`}>
            <Text style={styles.number}>{value}</Text>
            <Text style={styles.word}>{word}</Text>
          </View>
        ))}
      </View>
      {w.feedback ? <Body muted>{FELT[w.feedback]}</Body> : null}
      {w.new_bests.length > 0 ? (
        <Card>
          <Label>{w.new_bests.length === 1 ? 'New best' : 'New bests'}</Label>
          {w.new_bests.map((best) => (
            <Body key={best.exercise.id}>{bestText(best)}</Body>
          ))}
        </Card>
      ) : null}
      <Body muted>Wrong number? Tap the set to fix it.</Body>

      {PARTS.map((part) => {
        const exercises = w.exercises.filter((e) => e.part === part);
        if (exercises.length === 0) return null;
        return (
          <View key={part} style={styles.part}>
            <Label>{partLabel(part)}</Label>
            {exercises.map((exercise) => (
              <Exercise
                key={exercise.planned_exercise_id}
                exercise={exercise}
                onEdit={(set) => setEditing({ exercise, set })}
              />
            ))}
          </View>
        );
      })}
      {editing ? (
        <FixSheet
          key={`${editing.exercise.planned_exercise_id}/${editing.set.set_number}`}
          workoutId={id}
          editing={editing}
          onClose={() => setEditing(null)}
        />
      ) : null}
    </Screen>
  );
}

function Exercise({ exercise, onEdit }: { exercise: PastExercise; onEdit: (set: PastSet) => void }) {
  const styles = useStyles();
  const name = exercise.exercise.name;
  // One set (warm-ups, stretches): one line. More: the name, then a line per set.
  const [only] = exercise.sets;
  const one = exercise.sets.length === 1 && only !== undefined;
  return (
    <View style={styles.card}>
      {one ? null : <Text style={[styles.name, styles.heading]}>{name}</Text>}
      {exercise.sets.map((set) => (
        <Pressable
          key={set.set_number}
          accessibilityRole="button"
          accessibilityLabel={`${name}, set ${set.set_number}: ${setText(set, exercise.exercise.assisted)}`}
          accessibilityHint="Fix a wrong number"
          onPress={() => onEdit(set)}
          style={({ pressed }) => [styles.set, pressed && styles.down]}
        >
          <Text style={one ? styles.name : styles.setName}>{one ? name : `Set ${set.set_number}`}</Text>
          <Text style={styles.value}>{setText(set, exercise.exercise.assisted)}</Text>
        </Pressable>
      ))}
    </View>
  );
}

function FixSheet({ workoutId, editing, onClose }: { workoutId: string; editing: Editing; onClose: () => void }) {
  const { exercise, set } = editing;
  const queryClient = useQueryClient();
  const [entry, setEntry] = useState<Entry>({ reps: set.reps, weight_kg: set.weight_kg, seconds: set.seconds });
  const show = fieldsOf(exercise, set);
  const save = useMutation({
    networkMode: 'always', // offline it fails at once with a clear message, never waits
    mutationFn: () =>
      fixPastSet(
        { workoutId, plannedExerciseId: exercise.planned_exercise_id, setNumber: set.set_number },
        entry,
      ),
    onSuccess: (fixed: PastWorkoutDetail) => {
      queryClient.setQueryData(keys.pastWorkout(workoutId), fixed);
      // Everything read from the sets: the lists, graphs and bests, and the next
      // workout's weight and "last time".
      void queryClient.invalidateQueries({ queryKey: keys.history });
      void queryClient.invalidateQueries({ queryKey: keys.bests });
      void queryClient.invalidateQueries({ queryKey: ['workout'] });
      onClose();
    },
  });
  const ready = (!show.reps || entry.reps !== null) && (!show.seconds || entry.seconds !== null);
  return (
    <Sheet visible onClose={onClose}>
      <Title>{exercise.exercise.name}</Title>
      <Body muted>{`Set ${set.set_number}: ${setText(set, exercise.exercise.assisted)}`}</Body>
      <SetFields
        entry={entry}
        onChange={setEntry}
        show={show}
        kgStep={exercise.weight_step}
        assisted={exercise.exercise.assisted}
      />
      <Body muted>{FIX_LINE}</Body>
      {save.error ? <Body>{describeError(save.error)}</Body> : null}
      <LockInButton
        title={save.isPending ? 'Saving…' : 'Save changes'}
        disabled={!ready || save.isPending}
        onPress={() => save.mutate()}
      />
      <TextButton title="Cancel" onPress={onClose} />
    </Sheet>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  tiles: { flexDirection: 'row', gap: 10 },
  tile: {
    ...chunky,
    flex: 1,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 18,
    paddingVertical: 12,
    alignItems: 'center',
  },
  number: { fontFamily: font.heavy, color: p.text, fontSize: 22 },
  word: { fontFamily: font.regular, color: p.muted, fontSize: 13 },
  part: { gap: space.s },
  card: { ...chunky, backgroundColor: p.card, borderColor: p.edge, borderRadius: 18, paddingVertical: 6, overflow: 'hidden' },
  name: { fontFamily: font.bold, color: p.text, fontSize: 16, flexShrink: 1, paddingVertical: 4 },
  heading: { paddingHorizontal: 14, paddingTop: 8 },
  set: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 12,
    minHeight: 48,
    paddingHorizontal: 14,
  },
  down: { backgroundColor: p.chip },
  setName: { fontFamily: font.regular, color: p.muted, fontSize: 15 },
  value: { fontFamily: font.heavy, color: p.text, fontSize: 16 },
}));
