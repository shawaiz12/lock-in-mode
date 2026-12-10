/**
 * "I have a code" (ADR 0042): type a move code made on another phone (or in the web app)
 * and this phone opens that account, with all its progress.
 *
 * Reached from onboarding's first screen and from Settings. On success the startup runs
 * again with the new sign-in: the spinner, then that account's Home. Whatever this phone
 * had (a fresh guest, usually) is left behind; a workout still waiting to send blocks it.
 */
import { router } from 'expo-router';
import { useState } from 'react';
import { TextInput, View } from 'react-native';

import { describeError, isApiError } from '@/api/problem';
import { isWholeCode, tidyCode } from '@/features/move/words';
import { useOnline } from '@/state/online';
import { UnsentWorkoutError, useMoveIn } from '@/state/startup';
import { BackButton, Body, Card, Label, LockInButton, Screen, Title } from '@/ui/kit';
import { chunky, font, makeStyles, space, usePalette } from '@/ui/theme';

export default function HaveACodeScreen() {
  const styles = useStyles();
  const palette = usePalette();
  const online = useOnline();
  const [code, setCode] = useState('');
  const move = useMoveIn();
  const ready = isWholeCode(code) && online && !move.isPending;

  const header = (
    <View style={styles.header}>
      <BackButton onPress={() => router.back()} />
      <Label>Move your account here</Label>
    </View>
  );
  const footer = (
    <LockInButton title="Move here" disabled={!ready} busy={move.isPending} onPress={() => move.mutate(code)} />
  );

  return (
    <Screen header={header} footer={footer}>
      <Title>I have a code</Title>
      <Body muted>Make it on your other phone, or in the web app: Settings → Move to another phone.</Body>
      <TextInput
        style={styles.input}
        value={code}
        onChangeText={(typed) => {
          setCode(tidyCode(typed));
          move.reset();
        }}
        placeholder="K7QF-3MXA"
        placeholderTextColor={palette.muted}
        autoCapitalize="characters"
        autoCorrect={false}
        autoComplete="off"
        spellCheck={false}
        maxLength={9}
        returnKeyType="go"
        onSubmitEditing={() => (ready ? move.mutate(code) : undefined)}
        accessibilityLabel="Move code"
      />
      {move.isError ? (
        <Card style={styles.problem}>
          <Body>{moveError(move.error)}</Body>
        </Card>
      ) : null}
      {!online ? <Body muted>Connect to the internet to move your account.</Body> : null}
      <Body muted>
        This phone switches to that account. Anything set up on this phone so far stays behind.
      </Body>
    </Screen>
  );
}

function moveError(error: unknown): string {
  if (error instanceof UnsentWorkoutError) return error.message;
  if (isApiError(error, 'invalid_move_code')) {
    return 'That code didn’t work. Codes work once, for 10 minutes: make a new one and try again.';
  }
  return describeError(error);
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  input: {
    ...chunky,
    borderColor: p.edge,
    backgroundColor: p.card,
    borderRadius: 16,
    color: p.text,
    fontFamily: font.heavy,
    fontSize: 30,
    letterSpacing: 4,
    textAlign: 'center',
    paddingVertical: 16,
    paddingHorizontal: space.m,
  },
  problem: { borderColor: p.danger },
}));
