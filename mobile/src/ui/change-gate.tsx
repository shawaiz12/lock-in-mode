/**
 * The month's free change, asked in one place (ADR 0061): Pro just does it; free uses the
 * month's change (asked once, for the whole workout), or hears when the next one comes, which
 * ways are always free, and (ADR 0062, where the app has ads) that a video opens this one too. .NET: like an authorization handler with its own dialog.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { type ReactNode, useEffect, useRef, useState } from 'react';

import { type Watched, watchVideo } from '@/api/ads';
import { type Customizing, getCustomizing, openByVideo } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { VIDEO, videoProblem } from '@/features/ads/words';
import { afterUse, ASK, localDay, type Right, rightTo, tagFor, USED } from '@/features/customize/words';
import { useAds, usePersonalAds } from '@/state/ads';
import { useOnline } from '@/state/online';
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
  const [refused, setRefused] = useState<{ action: () => void } | null>(null);
  const video = useVideo(workoutId, () => {
    refused?.action();
    setRefused(null);
  });
  const left = read.data?.videos_left ?? 0;
  const refuse = () => {
    video.stop();
    setRefused(null);
  };

  function use() {
    // Theirs from this tap on: the next change in this workout doesn't ask again, and an
    // extra set added without signal counts too. The server has the last word when it's back.
    queryClient.setQueryData<Customizing>(keys.customizing, (now) => afterUse(now, workoutId));
    asking?.action();
    setAsking(null);
  }

  return {
    right,
    tag: tagFor(right),
    ask: (action, { confirm = true } = {}) => {
      if (right === 'used') {
        video.reset();
        setRefused({ action });
      }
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
        <Sheet visible={refused !== null} onClose={refuse}>
          <Title>{USED.title}</Title>
          <Body>{USED.next(read.data?.next_on ?? '')}</Body>
          <Body muted>{USED.free}</Body>
          {video.can && left > 0 ? (
            <>
              <OutlineButton title={video.title} disabled={video.busy} onPress={video.watch} />
              <Body muted>{video.problem ?? VIDEO.line(left)}</Body>
            </>
          ) : null}
          <OutlineButton
            title={USED.pro}
            onPress={() => {
              refuse();
              router.push('/lock-in-pro?from=pro_feature' as Href);
            }}
          />
          <TextButton title={USED.no} onPress={refuse} />
        </Sheet>
      </>
    ),
  };
}

/** Watch a video, tell the server, then do what they wanted (ADR 0062). */
function useVideo(workoutId: string, onOpened: () => void) {
  const queryClient = useQueryClient();
  const unit = useAds().units?.video ?? null;
  const personal = usePersonalAds();
  const online = useOnline();
  // Watched to the end, but telling the server failed: the next try only tells it again.
  const earned = useRef(false);
  // Closed the question, or left the screen, while it was loading: then it doesn't start.
  const wanted = useRef(false);
  useEffect(() => () => void (wanted.current = false), []);
  const run = useMutation({
    mutationFn: async (): Promise<Watched> => {
      if (!earned.current) {
        const how = unit ? await watchVideo(unit, personal, () => wanted.current) : 'none';
        if (how !== 'earned') return how;
        earned.current = true;
      }
      queryClient.setQueryData(keys.customizing, await openByVideo(workoutId));
      earned.current = false;
      return 'earned';
    },
    onSuccess: (how) => {
      if (how === 'earned') onOpened();
    },
  });
  const problem = run.isError ? describeError(run.error) : run.data ? videoProblem(run.data) : null;
  return {
    can: unit !== null && online,
    busy: run.isPending,
    title: run.isPending ? VIDEO.busy : problem ? VIDEO.retry : VIDEO.button,
    problem,
    watch: () => {
      wanted.current = true;
      run.mutate();
    },
    stop: () => {
      wanted.current = false;
    },
    reset: run.reset,
  };
}
