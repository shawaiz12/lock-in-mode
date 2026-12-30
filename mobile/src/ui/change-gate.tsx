/**
 * The month's free change, asked in one place (ADR 0061): Pro just does it; free uses the
 * month's change (asked once, for the whole workout), or hears when the next one comes and
 * which ways are always free. .NET: like an authorization handler with its own dialog.
 */
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { type ReactNode, useState } from 'react';

import { type Customizing, getCustomizing } from '@/api/endpoints';
import { ASK, localDay, type Right, rightTo, tagFor, USED } from '@/features/customize/words';
import { keys } from '@/state/startup';
import { Body, LockInButton, OutlineButton, Sheet, TextButton, Title } from '@/ui/kit';

export type ChangeGate = {
  right: Right;
  /** Beside a button: "Pro", "1 free", or nothing. */
  tag: string | undefined;
  /** Do it, once they may. `confirm: false`: a screen that says it itself (the edit screen). */
  ask: (action: () => void, options?: { confirm?: boolean }) => void;
  /** Put it at the end of the screen: the questions show here. */
  sheets: ReactNode;
};

export function useChangeGate(workoutId: string): ChangeGate {
  const queryClient = useQueryClient();
  const read = useQuery({ queryKey: keys.customizing, queryFn: getCustomizing });
  const right = rightTo(read.data, workoutId, localDay(new Date()));
  const [asking, setAsking] = useState<{ action: () => void } | null>(null);
  const [refused, setRefused] = useState(false);

  function use() {
    // Theirs from this tap on: the next change in this workout doesn't ask again, and an
    // extra set added without signal counts too. The server has the last word when it's back.
    queryClient.setQueryData<Customizing>(keys.customizing, (now) =>
      now && !now.pro && !now.workout_ids.includes(workoutId) ? { ...now, workout_ids: [...now.workout_ids, workoutId] } : now,
    );
    asking?.action();
    setAsking(null);
  }

  return {
    right,
    tag: tagFor(right),
    ask: (action, { confirm = true } = {}) => {
      if (right === 'used') setRefused(true);
      else if (right === 'left' && confirm) setAsking({ action });
      else action();
    },
    sheets: (
      <>
        <Sheet visible={asking !== null} onClose={() => setAsking(null)}>
          <Title>{ASK.title}</Title>
          <Body>{ASK.line}</Body>
          <LockInButton title={ASK.yes} onPress={use} />
          <TextButton title={ASK.no} onPress={() => setAsking(null)} />
        </Sheet>
        <Sheet visible={refused} onClose={() => setRefused(false)}>
          <Title>{USED.title}</Title>
          <Body>{USED.next(read.data?.next_on ?? '')}</Body>
          <Body muted>{USED.free}</Body>
          <OutlineButton
            title={USED.pro}
            onPress={() => {
              setRefused(false);
              router.push('/lock-in-pro?from=pro_feature' as Href);
            }}
          />
          <TextButton title={USED.no} onPress={() => setRefused(false)} />
        </Sheet>
      </>
    ),
  };
}
