/**
 * "/workout/<id>/edit": change a workout yourself (ADR 0057). Tap an exercise: its numbers,
 * another exercise, up, down, out. "+ Add an exercise" opens the library. Saving asks where:
 * just this workout (free) or this day in every week (Lock In Pro).
 *
 * The app keeps doing its part: the minutes are counted as they go, the warm-up follows, and
 * notes are friendly, never a stop. Not once the workout is started, not offline.
 * .NET: a form over an immutable view model (features/edit/draft.ts), validated by the API.
 */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';

import {
  checkWorkoutEdit,
  type EditChoice,
  getWorkout,
  getWorkoutEdit,
  type MuscleGroup,
  saveWorkoutEdit,
  undoWorkoutEdit,
  type WorkoutDetail,
  type WorkoutEditRead,
} from '@/api/endpoints';
import { describeError, isApiError } from '@/api/problem';
import {
  add,
  canChangeSets,
  canMove,
  canRemove,
  type Draft,
  draftOf,
  type Field,
  found,
  type Line,
  MOST_EXERCISES,
  move,
  musclesOf,
  remove,
  replace,
  same,
  step,
  toItems,
} from '@/features/edit/draft';
import { choiceLine, choiceNote, everyDay, lineText, undoAsk, undoTitle } from '@/features/edit/words';
import { GROUP_NAMES } from '@/features/muscles/words';
import { formatSeconds } from '@/features/plan/format';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import {
  BackButton,
  Body,
  Choice,
  ErrorView,
  Label,
  Loading,
  LockInButton,
  OutlineButton,
  Screen,
  Sheet,
  TextButton,
  Title,
} from '@/ui/kit';
import { chunky, font, makeStyles, space, usePalette } from '@/ui/theme';

/** Picking for this line, or 'new' for one more. */
type Picking = string | 'new' | null;
type Asking = 'save' | 'undo' | 'leave' | null;

export default function EditWorkoutScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const online = useOnline();
  // Read fresh: the rows' ids change with every save, and the numbers with every workout.
  const workout = useQuery({ queryKey: [...keys.workoutEdit(id), 'rows'], queryFn: () => getWorkout(id), staleTime: 0, gcTime: 0, enabled: online });
  const edit = useQuery({ queryKey: keys.workoutEdit(id), queryFn: () => getWorkoutEdit(id), staleTime: 0, gcTime: 0, enabled: online });

  if (workout.data && edit.data) {
    if (!edit.data.can_edit) return <ErrorView message={edit.data.why_not ?? ''} retryTitle="Back" onRetry={() => router.back()} />;
    return <Editor id={id} workout={workout.data} edit={edit.data} />;
  }
  if (!online) return <ErrorView message="Connect to change this workout." retryTitle="Back" onRetry={() => router.back()} />;
  const error = edit.error ?? workout.error;
  if (isApiError(error, 'session_in_progress')) {
    return (
      <ErrorView
        message="This workout is started. While you train, tap More to swap an exercise or add a set."
        retryTitle="Back"
        onRetry={() => router.back()}
      />
    );
  }
  if (error) {
    return (
      <ErrorView
        message={describeError(error)}
        onRetry={() => {
          void workout.refetch();
          void edit.refetch();
        }}
      />
    );
  }
  return <Loading message="Getting your exercises…" />;
}

function Editor({ id, workout, edit }: { id: string; workout: WorkoutDetail; edit: WorkoutEditRead }) {
  const styles = useStyles();
  const queryClient = useQueryClient();
  const online = useOnline();
  const [saved] = useState<Draft>(() => draftOf(workout));
  const [draft, setDraft] = useState<Draft>(saved);
  const [open, setOpen] = useState<string | null>(null);
  const [picking, setPicking] = useState<Picking>(null);
  const [asking, setAsking] = useState<Asking>(null);
  const { circuit } = edit;
  const changed = !same(draft, saved);
  const items = toItems(draft);
  const check = useQuery({
    queryKey: [...keys.workoutEdit(id), 'check', items],
    queryFn: () => checkWorkoutEdit(id, items),
    placeholderData: keepPreviousData, // no flicker while the next answer is on its way
    enabled: changed && online,
  });

  async function done(now: WorkoutDetail) {
    queryClient.setQueryData(keys.workout(id), now);
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: keys.plan }),
      queryClient.invalidateQueries({ queryKey: ['workout'] }),
      queryClient.invalidateQueries({ queryKey: keys.muscles }), // "next up" changed
    ]);
    router.back();
  }
  const save = useMutation({
    mutationFn: (everyWeek: boolean) => saveWorkoutEdit(id, items, everyWeek),
    onSuccess: done,
    onError: () => setAsking(null),
  });
  const undo = useMutation({ mutationFn: () => undoWorkoutEdit(id), onSuccess: done, onError: () => setAsking(null) });
  const busy = save.isPending || undo.isPending;
  const failed = save.error ?? undo.error;

  if (picking !== null) {
    return (
      <Picker
        edit={edit}
        draft={draft}
        line={draft.find((l) => l.key === picking) ?? null}
        onPick={(choice) => {
          setDraft(picking === 'new' ? add(draft, choice, circuit) : replace(draft, picking, choice, circuit));
          setPicking(null);
        }}
        onClose={() => setPicking(null)}
      />
    );
  }

  const line = draft.find((l) => l.key === open) ?? null;
  const minutes = changed ? (check.data?.minutes ?? workout.total_minutes) : workout.total_minutes;
  const back = undoTitle(edit);
  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => (changed ? setAsking('leave') : router.back())} />
          <View style={styles.grow}>
            <Title>{workout.title}</Title>
          </View>
        </View>
      }
      footer={
        <LockInButton
          title="Save"
          busy={save.isPending && asking === null}
          disabled={!changed || busy || !online}
          onPress={() => (edit.can_keep ? setAsking('save') : save.mutate(false))}
        />
      }
    >
      <Label>{`About ${minutes} min`}</Label>
      {changed ? check.data?.tips.map((tip) => <Body key={tip}>{tip}</Body>) : null}
      <Body muted>Tap an exercise to change it.</Body>
      <View style={styles.list}>
        {draft.map((l) => (
          <Pressable
            key={l.key}
            accessibilityRole="button"
            accessibilityLabel={`${l.name}, ${lineText(l, circuit)}`}
            accessibilityState={{ disabled: l.locked === 'track' || l.locked === 'finisher' }}
            disabled={l.locked === 'track' || l.locked === 'finisher'}
            onPress={() => setOpen(l.key)}
            style={({ pressed }) => [styles.row, l.locked && styles.locked, pressed && styles.down]}
          >
            <View style={styles.grow}>
              <Text style={styles.name}>{l.name}</Text>
              <Text style={styles.meta}>{lineText(l, circuit)}</Text>
            </View>
            {l.locked === 'track' || l.locked === 'finisher' ? null : <Text style={styles.chevron}>›</Text>}
          </Pressable>
        ))}
      </View>
      {draft.length < MOST_EXERCISES ? <OutlineButton title="+ Add an exercise" onPress={() => setPicking('new')} /> : null}
      {edit.why_not_keep ? <Body muted>{edit.why_not_keep}</Body> : null}
      {!online ? <Body>Connect to save your changes.</Body> : null}
      {failed ? <Body>{describeError(failed)}</Body> : null}
      {back && !changed ? <TextButton title={back} onPress={() => setAsking('undo')} /> : null}

      <LineSheet
        line={line}
        draft={draft}
        circuit={circuit}
        onChange={setDraft}
        onPick={() => {
          setPicking(open);
          setOpen(null);
        }}
        onClose={() => setOpen(null)}
      />
      <Sheet visible={asking === 'save'} onClose={() => setAsking(null)}>
        <Title>Keep it like this?</Title>
        <Choice label="Just this workout" hint="The next ones stay as planned." selected={false} onPress={() => save.mutate(false)} />
        <Choice
          label={everyDay(edit)}
          hint={edit.pro ? 'In every week and every block, until you change it back.' : 'Part of Lock In Pro.'}
          badge={edit.pro ? undefined : 'Pro'}
          selected={false}
          onPress={() => {
            if (edit.pro) return save.mutate(true);
            setAsking(null);
            router.push('/lock-in-pro?from=pro_feature' as Href);
          }}
        />
        {save.isPending ? <Body muted>Saving…</Body> : null}
        <TextButton title="Cancel" onPress={() => setAsking(null)} />
      </Sheet>
      <Sheet visible={asking === 'undo'} onClose={() => setAsking(null)}>
        <Title>{back ?? ''}</Title>
        <Body>{undoAsk(edit)}</Body>
        <LockInButton title="Yes, change it back" busy={undo.isPending} onPress={() => undo.mutate()} />
        <TextButton title="Cancel" onPress={() => setAsking(null)} />
      </Sheet>
      <Sheet visible={asking === 'leave'} onClose={() => setAsking(null)}>
        <Title>Leave without saving?</Title>
        <Body>Your changes to this workout go.</Body>
        <LockInButton title="Keep editing" onPress={() => setAsking(null)} />
        <TextButton title="Leave" onPress={() => router.back()} />
      </Sheet>
    </Screen>
  );
}

// --- one exercise -------------------------------------------------------------------------------

function LineSheet({
  line,
  draft,
  circuit,
  onChange,
  onPick,
  onClose,
}: {
  line: Line | null;
  draft: Draft;
  circuit: boolean;
  onChange: (draft: Draft) => void;
  onPick: () => void;
  onClose: () => void;
}) {
  const styles = useStyles();
  if (line === null) return null;
  const press = (field: Field) => (by: -1 | 1) => onChange(step(draft, line.key, field, by, circuit));
  return (
    <Sheet visible onClose={onClose}>
      <Title>{line.name}</Title>
      {line.locked ? (
        <Body muted>{lineText(line, circuit)}</Body>
      ) : (
        <View>
          {canChangeSets(draft, circuit) ? (
            <NumberRow label={circuit ? 'Rounds, for everyone' : 'Sets'} value={String(line.sets)} onStep={press('sets')} />
          ) : null}
          {line.isTimed ? (
            <NumberRow label="Time" value={formatSeconds(line.seconds ?? 0)} onStep={press('seconds')} />
          ) : (
            <>
              <NumberRow label="Reps from" value={String(line.repsMin ?? '–')} onStep={press('repsMin')} />
              <NumberRow label="Reps to" value={String(line.repsMax ?? '–')} onStep={press('repsMax')} />
            </>
          )}
          <NumberRow label="Rest" value={line.rest === 0 ? 'None' : formatSeconds(line.rest)} onStep={press('rest')} />
        </View>
      )}
      <View style={styles.actions}>
        {([-1, 1] as const).map((by) =>
          canMove(draft, line.key, by) ? (
            <View key={by} style={styles.grow}>
              <OutlineButton title={by === -1 ? 'Move up' : 'Move down'} onPress={() => onChange(move(draft, line.key, by))} />
            </View>
          ) : null,
        )}
      </View>
      {line.locked ? null : <OutlineButton title="Pick another exercise" onPress={onPick} />}
      {canRemove(draft, line) ? (
        <OutlineButton
          title="Take it out"
          onPress={() => {
            onChange(remove(draft, line.key));
            onClose();
          }}
        />
      ) : null}
      <LockInButton title="Done" onPress={onClose} />
    </Sheet>
  );
}

/** A number on one line with − and +. Four of them fit in a sheet; the player's big
 * steppers are for tired hands in the middle of a set. */
function NumberRow({ label, value, onStep }: { label: string; value: string; onStep: (by: -1 | 1) => void }) {
  const styles = useStyles();
  const key = (by: -1 | 1) => (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${by === 1 ? 'More' : 'Less'}: ${label.toLowerCase()}`}
      onPress={() => onStep(by)}
      style={({ pressed }) => [styles.key, pressed && styles.keyDown]}
    >
      <Text style={styles.sign}>{by === 1 ? '+' : '−'}</Text>
    </Pressable>
  );
  return (
    <View style={styles.number}>
      <Text style={styles.numberLabel}>{label}</Text>
      {key(-1)}
      <Text style={styles.numberValue} accessibilityLabel={`${label}: ${value}`}>
        {value}
      </Text>
      {key(1)}
    </View>
  );
}

// --- the library -----------------------------------------------------------------------------------

function Picker({
  edit,
  draft,
  line,
  onPick,
  onClose,
}: {
  edit: WorkoutEditRead;
  draft: Draft;
  /** The exercise to take the place of. null: one more. */
  line: Line | null;
  onPick: (choice: EditChoice) => void;
  onClose: () => void;
}) {
  const styles = useStyles();
  const palette = usePalette();
  const muscles = musclesOf(edit.choices, draft);
  const now = edit.choices.find((c) => c.exercise.id === line?.exerciseId)?.muscle ?? null;
  const [muscle, setMuscle] = useState<MuscleGroup | null>(now ?? muscles[0] ?? null);
  const [search, setSearch] = useState('');
  const choices = found(edit.choices, draft, muscle, search);
  const searching = search.trim() !== '';
  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={onClose} />
          <View style={styles.grow}>
            <Title>{line ? 'Pick another' : 'Add an exercise'}</Title>
          </View>
        </View>
      }
    >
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
        {muscles.map((m) => {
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
      {choices.length === 0 ? (
        <Body muted>{searching ? 'Nothing with that name for your equipment.' : 'Everything for this muscle is in your workout.'}</Body>
      ) : (
        <View style={styles.list}>
          {choices.map((choice) => {
            const note = choiceNote(choice);
            const numbers = choiceLine(choice, edit.circuit);
            return (
              <Pressable
                key={choice.exercise.id}
                accessibilityRole="button"
                accessibilityLabel={[choice.exercise.name, numbers, note].filter(Boolean).join(', ')}
                onPress={() => onPick(choice)}
                style={({ pressed }) => [styles.row, pressed && styles.down]}
              >
                <View style={styles.grow}>
                  <Text style={styles.name}>{choice.exercise.name}</Text>
                  <Text style={styles.meta}>{numbers}</Text>
                  {note ? <Text style={styles.note}>{note}</Text> : null}
                </View>
                <Text style={styles.chevron}>+</Text>
              </Pressable>
            );
          })}
        </View>
      )}
    </Screen>
  );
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
    borderColor: p.edge,
    borderRadius: 18,
    paddingHorizontal: 14,
    paddingVertical: 12,
    minHeight: 60,
  },
  locked: { backgroundColor: p.chip },
  down: { borderBottomWidth: 2, marginTop: 3 },
  name: { fontFamily: font.bold, color: p.text, fontSize: 16 },
  meta: { fontFamily: font.regular, color: p.muted, fontSize: 14, marginTop: 2 },
  note: { fontFamily: font.semibold, color: p.text, fontSize: 13, marginTop: 2 },
  chevron: { fontFamily: font.heavy, color: p.muted, fontSize: 20 },
  actions: { flexDirection: 'row', gap: space.s },
  number: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 58 },
  numberLabel: { flex: 1, fontFamily: font.bold, color: p.text, fontSize: 16 },
  numberValue: { minWidth: 76, textAlign: 'center', fontFamily: font.heavy, color: p.text, fontSize: 20 },
  key: {
    ...chunky,
    width: 48,
    height: 48,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 14,
  },
  keyDown: { borderBottomWidth: 2, marginTop: 3, height: 45 },
  sign: { fontFamily: font.heavy, color: p.text, fontSize: 22 },
  search: {
    ...chunky,
    borderBottomWidth: 2,
    backgroundColor: p.card,
    borderColor: p.edge,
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
}));
