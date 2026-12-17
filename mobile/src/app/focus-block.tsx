/**
 * Focus blocks (ADR 0046), from "Block complete" on Home and Settings → Your plan. The
 * same plan plus extra weekly sets for one area, picked for the NEXT block only: the block
 * in progress keeps its sets (no rebuild mid-block).
 *
 * Everyone sees every choice with what it adds to THEIR plan ("+6 sets a week"), worked out
 * by the server. Saving is Lock In Pro: a free user can tap through the choices, each says
 * "Pro", and the button opens the Pro screen. A focus with no room in their plan is listed
 * as such, never offered.
 * .NET: a page bound to a draft selection; Save sends it, Back drops it.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { type Focus, getFocus, getOrCreatePlan, pickFocus } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import {
  BALANCED_HINT,
  choiceHint,
  FOCUS_INTRO,
  FOCUS_NAMES,
  focusName,
  LOCKED_LINE,
  NEXT_BLOCK_LINE,
  NO_ROOM_LINE,
  saveTitle,
} from '@/features/focus/words';
import { placementFrom } from '@/features/pro/words';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BackButton, Body, Choice, ErrorView, Label, Loading, LockInButton, Screen, Title } from '@/ui/kit';
import { makeStyles } from '@/ui/theme';

export default function FocusBlock() {
  const styles = useStyles();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const online = useOnline();
  const queryClient = useQueryClient();
  const picker = useQuery({ queryKey: keys.focus, queryFn: getFocus });
  const plan = useQuery({ queryKey: keys.plan, queryFn: getOrCreatePlan });
  const [draft, setDraft] = useState<Focus | null | undefined>(undefined);
  const save = useMutation({
    mutationFn: (focus: Focus | null) => pickFocus(focus),
    onSuccess: (updated) => {
      queryClient.setQueryData(keys.focus, updated);
      router.back();
    },
  });

  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
      <Title>Focus block</Title>
    </View>
  );
  if (picker.isPending) return <Loading message="Working out what fits your plan…" />;
  if (picker.data === undefined) {
    return <ErrorView message={describeError(picker.error)} onRetry={() => picker.refetch()} />;
  }
  const data = picker.data;
  const saved = data.pro ? data.focus : null;
  const chosen = draft === undefined ? saved : draft;
  const fitting = data.choices.filter((c) => c.fits);
  const noRoom = data.choices.filter((c) => !c.fits);
  const nextBlock = plan.data ? plan.data.plan.block_number + 1 : null;

  let footer;
  if (!data.pro && chosen !== null) {
    footer = (
      <LockInButton
        title="See Lock In Pro ›"
        onPress={() => router.push(`/lock-in-pro?from=${placementFrom(from)}` as Href)}
      />
    );
  } else if (data.pro) {
    footer = (
      <LockInButton
        title={saveTitle(nextBlock)}
        busy={save.isPending}
        disabled={!online || chosen === saved}
        onPress={() => save.mutate(chosen)}
      />
    );
  }

  return (
    <Screen header={header} footer={footer}>
      <Body>{FOCUS_INTRO}</Body>
      <Body muted>{NEXT_BLOCK_LINE}</Body>
      {data.current ? <Body muted>{`This block: ${FOCUS_NAMES[data.current]} focus.`}</Body> : null}

      <Label>Your next block</Label>
      <Choice label="Balanced" hint={BALANCED_HINT} selected={chosen === null} onPress={() => setDraft(null)} />
      {fitting.map((choice) => (
        <Choice
          key={choice.focus}
          label={FOCUS_NAMES[choice.focus]}
          hint={choiceHint(choice, data.pro)}
          selected={chosen === choice.focus}
          onPress={() => setDraft(choice.focus)}
        />
      ))}

      {noRoom.length > 0 ? (
        <>
          <Label>{NO_ROOM_LINE}</Label>
          <Body muted>{noRoom.map((c) => focusName(c.focus)).join(' · ')}</Body>
        </>
      ) : null}

      {!data.pro && chosen !== null ? <Body muted>{LOCKED_LINE}</Body> : null}
      {data.pro && !online ? <Body muted>Saving a focus needs a connection.</Body> : null}
      {save.isError ? <Body>{describeError(save.error)}</Body> : null}
    </Screen>
  );
}

const useStyles = makeStyles(() => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
}));
