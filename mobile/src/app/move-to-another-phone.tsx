/**
 * Settings → Move to another phone (ADR 0042): a one-time code that opens this account on
 * another device. For the web app it's the way into the store app later, and on iPhone
 * from a Safari tab to the Home Screen app (they don't share storage).
 *
 * Nothing is made until they tap: a code is a key to the account, so it only exists when
 * asked for, for 10 minutes, once. A new one replaces the last.
 */
import { useMutation } from '@tanstack/react-query';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { Text, View } from 'react-native';

import { makeMoveCode } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { MOVE_STEPS, timeLeftLine } from '@/features/move/words';
import { useOnline } from '@/state/online';
import { BackButton, Body, Card, Label, LockInButton, OutlineButton, Screen, Title } from '@/ui/kit';
import { chunky, font, makeStyles } from '@/ui/theme';

export default function MoveScreen() {
  const styles = useStyles();
  const online = useOnline();
  const make = useMutation({ mutationFn: makeMoveCode });
  const now = useMinuteClock(make.data !== undefined);
  const expired = make.data ? new Date(make.data.expires_at).getTime() <= now : false;

  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
      <Label>Move to another phone</Label>
    </View>
  );
  const footer = make.data ? (
    <OutlineButton title="Make a new code" disabled={!online || make.isPending} onPress={() => make.mutate()} />
  ) : (
    <LockInButton title="Show my code" disabled={!online} busy={make.isPending} onPress={() => make.mutate()} />
  );

  return (
    <Screen header={header} footer={footer}>
      <Title>Take your progress with you</Title>
      <Body muted>Your workouts, streak, XP and buddy come along. Nothing to sign up for.</Body>
      {make.data ? (
        <Card style={[styles.codeCard, expired && styles.expired]}>
          <Text style={styles.code} selectable accessibilityLabel={`Your code: ${make.data.code.split('').join(' ')}`}>
            {make.data.code}
          </Text>
          <Body muted>{timeLeftLine(make.data.expires_at, now)}</Body>
        </Card>
      ) : null}
      {make.isError ? <Body>{describeError(make.error)}</Body> : null}
      {!online ? <Body muted>Connect to the internet to make a code.</Body> : null}
      <Card>
        {MOVE_STEPS.map((step, i) => (
          <View key={step} style={styles.step}>
            <Text style={styles.stepNumber}>{i + 1}</Text>
            <Body>{step}</Body>
          </View>
        ))}
      </Card>
      <Body muted>Only show this code to yourself: it opens your account.</Body>
    </Screen>
  );
}

/** Now, every 15 seconds while a code is on screen: the "minutes left" line moves. */
function useMinuteClock(running: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(timer);
  }, [running]);
  return now;
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  codeCard: { ...chunky, borderColor: p.brand, alignItems: 'center', gap: 6 },
  expired: { borderColor: p.edge, opacity: 0.6 },
  code: { fontFamily: font.heavy, color: p.text, fontSize: 40, letterSpacing: 6 },
  step: { flexDirection: 'row', gap: 12, alignItems: 'flex-start', paddingVertical: 4 },
  stepNumber: { fontFamily: font.heavy, color: p.brand, fontSize: 18, width: 20 },
}));
