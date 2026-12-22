/**
 * Buying Lock In Pro (ADR 0054), as the screens use it.
 *
 *   Buy → Google's sheet → "bought" → our server asks RevenueCat → Pro
 *
 * The answer that counts is always our server's (GET/POST /me/pro). If it can't confirm
 * yet, the purchase is safe with Google: we remember that something is unfinished and ask
 * again the next time the app opens, for two weeks (a cash payment can take days).
 * .NET: an application service over IStore and an HTTP client, with a small outbox.
 */
import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect } from 'react';

import { getMe, getPro, type Pro, type ProPlan, refreshPro } from '@/api/endpoints';
import { type Bought, buy, getDeals, openStore, restore, storeHere } from '@/api/store';
import { trialReminderAt, trialReminderText, TRIAL_TEXT } from '@/features/pro/trial';
import Storage from '@/state/kv';
import { useOnline } from '@/state/online';
import { allowNotifications, scheduleTrialReminder, useMe } from '@/state/reminders';
import { keys } from '@/state/startup';

export const MANAGE_URL =
  'https://play.google.com/store/account/subscriptions?sku=lock_in_pro&package=org.lockinmode.app';

/** How often and how long to wait for our server right after buying. */
export const CONFIRM_TRIES = 5;
export const CONFIRM_WAIT_MS = 2000;

const UNFINISHED_KEY = 'lockin.unfinished-purchase';
const UNFINISHED_MS = 14 * 24 * 60 * 60 * 1000;

/** `waiting`: Google has it, our server doesn't yet. */
export type Outcome = 'pro' | 'waiting' | 'closed' | 'pending' | 'nothing';

/** The key to open the shop with, or null: nothing can be bought in this app now. */
export function storeKey(pro: Pro | undefined): string | null {
  return pro?.buying_open && pro.store_key && storeHere() ? pro.store_key : null;
}

export function useDeals(pro: Pro | undefined) {
  const me = useMe();
  const key = storeKey(pro);
  const userId = me.data?.id;
  const founding = pro?.founding_offer ?? false;
  return useQuery({
    // Not under 'me', so prices are never kept on the phone: they'd be out of date.
    queryKey: ['store', 'deals', userId, founding],
    queryFn: async () => {
      await openStore(key ?? '', userId ?? '');
      return getDeals(founding);
    },
    enabled: key !== null && userId !== undefined && !pro?.pro,
    retry: 1,
  });
}

export function useBuy(pro: Pro | undefined) {
  const queryClient = useQueryClient();
  const me = useMe();
  return useMutation({
    mutationFn: async (plan: ProPlan): Promise<Outcome> => {
      const key = storeKey(pro);
      if (!key || !me.data) return 'nothing';
      await openStore(key, me.data.id);
      rememberUnfinished(me.data.id);
      const result: Bought = await buy(plan);
      if (result === 'closed') {
        forgetUnfinished();
        return 'closed';
      }
      if (result === 'pending') return 'pending';
      if (!(await confirm(queryClient))) return 'waiting';
      // The trial's reminder is part of what the screen promised: ask for permission now.
      await allowNotifications().catch(() => false);
      await syncTrialReminder(queryClient.getQueryData<Pro>(keys.pro)).catch(() => {});
      return 'pro';
    },
  });
}

/** "Restore purchases": a new phone, a reinstall, or another account on the same phone. */
export function useRestore(pro: Pro | undefined) {
  const queryClient = useQueryClient();
  const me = useMe();
  return useMutation({
    mutationFn: async (): Promise<Outcome> => {
      const key = storeKey(pro);
      if (!key || !me.data) return 'nothing';
      await openStore(key, me.data.id);
      await restore();
      return (await confirm(queryClient, 2)) ? 'pro' : 'nothing';
    },
  });
}

/** Ask our server until it sees the subscription. RevenueCat can be a few seconds behind. */
async function confirm(queryClient: QueryClient, tries = CONFIRM_TRIES): Promise<boolean> {
  for (let i = 0; i < tries; i += 1) {
    if (i > 0) await new Promise((done) => setTimeout(done, CONFIRM_WAIT_MS));
    let answer: Pro;
    try {
      answer = await refreshPro();
    } catch {
      continue; // no connection, or RevenueCat didn't answer: the purchase itself is safe
    }
    queryClient.setQueryData(keys.pro, answer);
    if (answer.subscription) {
      forgetUnfinished();
      // Everything Pro opens up (focus, tracks, wardrobe, history) asks again.
      void queryClient.invalidateQueries({
        queryKey: keys.me,
        predicate: (q) => q.queryKey.length > 1 && q.queryKey[1] !== 'pro',
      });
      return true;
    }
  }
  return false;
}

/** Home, once per opening: finish what was left unfinished, and keep the trial's reminder
 * right (cancelled in Google Play: no reminder). Does nothing where nothing is sold. */
export function useStoreCatchUp(): Pro | undefined {
  const queryClient = useQueryClient();
  const online = useOnline();
  const me = useMe();
  const here = storeHere();
  const pro = useQuery({ queryKey: keys.pro, queryFn: getPro, enabled: here }).data;
  const key = storeKey(pro);
  const userId = me.data?.id;

  useEffect(() => {
    if (!online || !key || !userId || !isUnfinished(userId)) return;
    void (async () => {
      await openStore(key, userId);
      await restore(); // hands in what Google finished meanwhile; asks the person nothing
      await confirm(queryClient, 1);
    })().catch(() => {}); // tried again the next time the app opens
  }, [online, key, userId, queryClient]);

  const sub = pro?.subscription;
  const reminderKey = pro ? `${sub?.source}/${sub?.ends_at}/${sub?.renews}` : null;
  useEffect(() => {
    if (!here || reminderKey === null) return;
    void syncTrialReminder(queryClient.getQueryData<Pro>(keys.pro)).catch(() => {});
  }, [here, reminderKey, queryClient]);
  return pro;
}

async function syncTrialReminder(pro: Pro | undefined): Promise<void> {
  const sub = pro?.subscription;
  const at = trialReminderAt(sub, new Date());
  await scheduleTrialReminder(at, sub ? trialReminderText(sub) : TRIAL_TEXT);
}

/** A guest with a subscription switches to their Google account (ADR 0051): the
 * subscription should come along. Call it before the switch; run the answer after it. */
export async function carrySubscription(queryClient: QueryClient): Promise<() => Promise<void>> {
  const pro = queryClient.getQueryData<Pro>(keys.pro);
  const key = storeKey(pro);
  if (!key || !pro?.subscription) return async () => {};
  return async () => {
    const me = await queryClient.fetchQuery({ queryKey: keys.me, queryFn: getMe });
    rememberUnfinished(me.id);
    await openStore(key, me.id);
    await restore();
    await confirm(queryClient);
  };
}

function rememberUnfinished(userId: string): void {
  try {
    Storage.setItemSync(UNFINISHED_KEY, JSON.stringify({ userId, at: Date.now() }));
  } catch {
    // Not remembered: "Restore purchases" still finds it.
  }
}

export function forgetUnfinished(): void {
  try {
    Storage.removeItemSync(UNFINISHED_KEY);
  } catch {
    // checked once more next time, harmless
  }
}

function isUnfinished(userId: string): boolean {
  try {
    const saved = JSON.parse(Storage.getItemSync(UNFINISHED_KEY) ?? 'null') as { userId?: string; at?: number } | null;
    return saved?.userId === userId && Date.now() - (saved.at ?? 0) < UNFINISHED_MS;
  } catch {
    return false;
  }
}
