/**
 * "Sign in with Google" wherever it's offered (ADR 0051): Settings, the finish screen's
 * offer, onboarding's first screen. The button, the "you already have an account" sheet
 * and the errors live here, so every place behaves the same. Shows nothing where Google's
 * sign-in can't run (Expo Go, iPhone, web) or is switched off on the server.
 */
import { useQuery } from '@tanstack/react-query';
import { View } from 'react-native';

import { getPro } from '@/api/endpoints';
import { GoogleButton } from '@/api/google';
import { signInError, SWITCH } from '@/features/sign-in/words';
import { useOnline } from '@/state/online';
import { useGoogleClientId, useSignIn, useSwitchAccount } from '@/state/sign-in';
import { keys } from '@/state/startup';
import { Body, LockInButton, Sheet, TextButton, Title } from '@/ui/kit';
import { makeStyles, space, usePalette } from '@/ui/theme';

export function SignInWithGoogle({
  nothingToLose = false,
  onLinked,
}: {
  /** Onboarding's first screen: no training on this phone yet, so an existing account
   * opens without asking. */
  nothingToLose?: boolean;
  /** This phone's account is saved to that Google account now (or was already). */
  onLinked?: () => void;
}) {
  const styles = useStyles();
  const palette = usePalette();
  const online = useOnline();
  const clientId = useGoogleClientId();
  const signIn = useSignIn(clientId);
  const change = useSwitchAccount();
  // Already known from Settings or the Pro screen: no extra request.
  const subscribed = !!useQuery({ queryKey: keys.pro, queryFn: getPro, enabled: false }).data?.subscription;
  if (clientId === null) return null;

  const taken = signIn.data?.is === 'taken' ? signIn.data : null;
  const busy = signIn.isPending || change.isPending;
  const start = () => {
    change.reset();
    signIn.mutate(undefined, {
      onSuccess: (result) => {
        if (nothingToLose && result.is === 'taken') change.mutate(result.idToken);
        if (result.is === 'linked') onLinked?.();
      },
    });
  };
  const error = signIn.error ?? change.error;

  return (
    <View style={styles.box}>
      <GoogleButton onPress={start} disabled={busy || !online} dark={palette.dark} />
      {!online ? <Body muted>Connect to the internet to sign in.</Body> : null}
      {error && !(taken && !nothingToLose) ? <Body>{signInError(error)}</Body> : null}
      {taken && !nothingToLose ? (
        <Sheet visible onClose={change.isPending ? () => {} : signIn.reset}>
          <Title>{SWITCH.title}</Title>
          <Body>{SWITCH.body}</Body>
          <Body>{SWITCH.warning}</Body>
          {subscribed ? <Body>{SWITCH.subscription}</Body> : null}
          {change.isError ? <Body>{signInError(change.error)}</Body> : null}
          <LockInButton title={SWITCH.yes} busy={change.isPending} onPress={() => change.mutate(taken.idToken)} />
          <TextButton title={SWITCH.no} onPress={signIn.reset} />
        </Sheet>
      ) : null}
    </View>
  );
}

const useStyles = makeStyles(() => ({
  box: { gap: space.s, alignItems: 'center' },
}));
