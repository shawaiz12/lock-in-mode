/**
 * "/workout/<id>/play": doing the workout (ADR 0032). Opening it starts the workout, or
 * continues it. Leaving keeps it open: the plan screen then says "continue". The screen
 * stays on while it's open. Works offline once the workout is on the phone (ADR 0033).
 *
 *   playing  ->  "How did that feel?"  ->  what changed  ->  back to the plan
 *                                      ->  (offline) saved on this phone
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useKeepAwake } from 'expo-keep-awake';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import {
  type BodyLimit,
  type EditChoice,
  getLiveChoices,
  getProfileOrNull,
  type PlannedExercise,
  type WorkoutDetail,
} from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { useAfterWorkoutAd } from '@/state/ads';
import { JournalLostError, NeedsConnectionError, usePlayer } from '@/state/player';
import { saveProfileChanges } from '@/state/profile';
import { keys } from '@/state/startup';
import { useAlerts } from '@/ui/alerts';
import { useChangeGate } from '@/ui/change-gate';
import { ExercisePicker } from '@/ui/exercise-picker';
import { ErrorView, Loading } from '@/ui/kit';
import { FeedbackView, PlayerView, ResultView, SavedView } from '@/ui/player';

/** Words for what stops a workout from opening. */
function openMessage(error: unknown): string | null {
  if (error instanceof JournalLostError) {
    return error.why === 'signed_out'
      ? 'Your sign-in has ended, so this workout can’t be saved.'
      : 'This workout isn’t the next one any more: your plan has moved on.';
  }
  if (!(error instanceof NeedsConnectionError)) return null;
  switch (error.why) {
    case 'missing':
      return 'This workout isn’t on your phone yet. Connect once to get it ready.';
    case 'stale':
      return 'It’s been a while. Connect once so your next workout fits where you are now.';
    case 'waiting':
      return 'Your last workout is still on this phone. Connect once to sync it, then this one is ready.';
    default:
      return 'This needs a connection.';
  }
}

export default function PlayScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  useKeepAwake();
  const alerts = useAlerts();
  const player = usePlayer(id, alerts);
  const [finishing, setFinishing] = useState(false);
  const limit = useLimitOffer(player.suggestLimit);
  const gate = useChangeGate(id);
  /** Picking from the library (ADR 0061): instead of this row, or one more. The workout and
   * its rest keep running underneath. */
  const [picking, setPicking] = useState<{ row: PlannedExercise | null } | null>(null);

  const showAd = useAfterWorkoutAd(finishing || player.finished);

  if (player.loading) return <Loading message="Getting your workout ready…" />;
  if (player.error) {
    const message = openMessage(player.error);
    if (message) {
      return (
        <ErrorView
          message={message}
          retryTitle="Back to my plan"
          onRetry={() => {
            player.dropLost();
            router.dismissTo('/plan');
          }}
        />
      );
    }
    return <ErrorView message={describeError(player.error)} onRetry={player.retryLoading} />;
  }
  const close = () => {
    player.close();
    router.dismissTo('/plan');
  };
  if (player.result) {
    return (
      <ResultView
        result={player.result}
        position={player.workout?.position ?? null}
        limit={limit.offer}
        onLimit={limit.answer}
        limitSaving={limit.saving}
        onDone={() => {
          close();
          showAd(); // Home is already underneath when they close it
        }}
      />
    );
  }
  if (player.finished && !player.finishing) {
    // Not sent yet (offline): the plan screen shows the results once it is. Sent, but
    // its answer lost on the way: nothing more to show.
    return (
      <SavedView
        position={player.workout?.position ?? null}
        sent={player.done}
        online={player.online}
        onDone={player.done ? close : () => router.dismissTo('/plan')}
      />
    );
  }
  if (picking && !player.finished) {
    return (
      <PickLive
        workoutId={id}
        workout={player.workout}
        row={picking.row}
        onClose={() => setPicking(null)}
        onPick={(choice) => {
          player.change(picking.row, choice);
          setPicking(null);
          setFinishing(false); // added at the end: back into the workout, to do it
        }}
      />
    );
  }
  const onPick = (row: PlannedExercise | null) => setPicking({ row });
  if (finishing || player.finished || player.position === null) {
    const back = player.position === null ? null : () => setFinishing(false);
    return <FeedbackView player={player} gate={gate} onBack={back} onPick={onPick} />;
  }
  return (
    <PlayerView player={player} gate={gate} onLeave={() => router.back()} onFinishNow={() => setFinishing(true)} onPick={onPick} />
  );
}

/** The library while they train. Read when it opens, kept while the workout lasts. */
function PickLive({
  workoutId,
  workout,
  row,
  onPick,
  onClose,
}: {
  workoutId: string;
  workout: WorkoutDetail | undefined;
  row: PlannedExercise | null;
  onPick: (choice: EditChoice) => void;
  onClose: () => void;
}) {
  const live = useQuery({ queryKey: keys.liveChoices(workoutId), queryFn: () => getLiveChoices(workoutId) });
  if (live.data === undefined) {
    if (live.isPending) return <Loading message="Getting your exercises…" />;
    return <ErrorView message={describeError(live.error)} retryTitle="Back to my workout" onRetry={onClose} />;
  }
  const inIt = (workout?.main ?? []).filter((r) => !r.swapped_out).map((r) => r.exercise.id);
  return (
    <ExercisePicker
      choices={live.data.choices}
      trains={live.data.trains}
      used={new Set(inIt)}
      circuit={live.data.circuit}
      instead={row ? { exerciseId: row.exercise.id, name: row.exercise.name } : null}
      onPick={onPick}
      onClose={onClose}
    />
  );
}

/** "Go easy on your knees in every workout?" after a "this hurts" swap (ADR 0020
 * decision 3). Only after the workout: saving the profile rebuilds the plan, which
 * would end a workout still in progress. */
function useLimitOffer(suggested: BodyLimit | null) {
  const queryClient = useQueryClient();
  const profile = useQuery({ queryKey: keys.profile, queryFn: getProfileOrNull, staleTime: Infinity });
  const [answered, setAnswered] = useState(false);
  const save = useMutation({
    // Read fresh and add to the limits saved now (ADR 0043), never an old copy's.
    mutationFn: (limit: BodyLimit) =>
      saveProfileChanges((current) => ({
        limits: current.limits.includes(limit) ? current.limits : [...current.limits, limit],
      })),
    onSuccess: (saved) => {
      queryClient.setQueryData(keys.profile, saved);
      void queryClient.invalidateQueries({ queryKey: keys.plan });
      setAnswered(true);
    },
  });
  const already = suggested !== null && (profile.data?.limits.includes(suggested) ?? true);
  const offer = !answered && !already ? suggested : null;
  return {
    offer,
    saving: save.isPending,
    answer: (yes: boolean) => {
      if (yes && suggested) save.mutate(suggested);
      else setAnswered(true);
    },
  };
}
