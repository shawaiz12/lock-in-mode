/**
 * Signing in with Google, and out again (ADR 0006, 0051).
 *
 *   "Sign in with Google" → Google's picker → an ID token
 *     1. LINK it to the account on this phone: same account, nothing lost. Almost always.
 *     2. If that Google account already has a Lock In Mode account (a new phone, a
 *        reinstall), the server says 409 and nothing changes. With training on this phone
 *        we ask first ("taken"); on onboarding's first screen there's nothing to lose, so
 *        we switch straight away.
 *
 * Switching and signing out leave this phone's account behind, so both wait for a workout
 * that hasn't been sent yet. .NET: an account service over SignInManager.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert } from 'react-native';

import { auth } from '@/api/client';
import { getGoogleClientId, linkGoogle } from '@/api/endpoints';
import { askGoogle, googleHere } from '@/api/google';
import { isApiError } from '@/api/problem';
import { WELCOME_BACK } from '@/features/sign-in/words';
import { leaveNothingOnThePhone } from '@/state/account';
import { useJournalStore } from '@/state/journal';
import { keys, refuseIfUnsent, startFresh } from '@/state/startup';
import { carrySubscription } from '@/state/store';

/** Google's client id when the button can be shown: this app has Google's sign-in AND the
 * server has it switched on. Otherwise null. */
export function useGoogleClientId(): string | null {
  const here = googleHere();
  const id = useQuery({ queryKey: keys.googleClientId, queryFn: getGoogleClientId, enabled: here });
  return here ? (id.data ?? null) : null;
}

export type SignInResult =
  | { is: 'closed' }
  | { is: 'linked' }
  /** That Google account has its own account: ask, then `useSwitchAccount(idToken)`. */
  | { is: 'taken'; idToken: string };

export function useSignIn(clientId: string | null) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (): Promise<SignInResult> => {
      if (clientId === null) return { is: 'closed' };
      const idToken = await askGoogle(clientId);
      if (idToken === null) return { is: 'closed' };
      try {
        queryClient.setQueryData(keys.me, await linkGoogle(idToken));
        // Their email may be on the waitlist: founding member (ADR 0054).
        await queryClient.invalidateQueries({ queryKey: keys.pro });
        return { is: 'linked' };
      } catch (error) {
        if (isApiError(error, 'provider_account_in_use')) return { is: 'taken', idToken };
        throw error;
      }
    },
  });
}

/** This phone becomes the Google account's own account, exactly like a move (ADR 0042). */
export function useSwitchAccount() {
  const queryClient = useQueryClient();
  const journal = useJournalStore();
  return useMutation({
    mutationFn: async (idToken: string) => {
      refuseIfUnsent(journal);
      const bringSubscription = await carrySubscription(queryClient);
      const deletionCancelled = await auth.signInWithGoogle(idToken);
      startFresh(queryClient, journal);
      if (deletionCancelled) Alert.alert(WELCOME_BACK.title, WELCOME_BACK.body);
      await queryClient.resetQueries({ queryKey: keys.session });
      // Not awaited: the account is open already. If it fails, the next opening tries again
      // (state/store.ts), and "Restore purchases" always works.
      void bringSubscription().catch(() => {});
    },
  });
}

/** The account stays on the server; this phone starts again as a new guest. */
export function useSignOut() {
  const queryClient = useQueryClient();
  const journal = useJournalStore();
  return useMutation({
    mutationFn: async () => {
      refuseIfUnsent(journal);
      await auth.signOut();
      await leaveNothingOnThePhone();
      startFresh(queryClient, journal);
      // Not awaited: the screen follows the sign-in check by itself (see useStartOver).
      void queryClient.resetQueries({ queryKey: keys.session });
    },
  });
}
