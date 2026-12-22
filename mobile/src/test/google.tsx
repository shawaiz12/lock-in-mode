/**
 * A fake of src/api/google.tsx for whole-app tests: Google's picker answers with `token`
 * (null: they closed it), or fails with `problem`. `here` false = Expo Go, iPhone, web.
 */
import { Pressable, Text } from 'react-native';

import type { GoogleButtonProps } from '@/api/google';

export class GoogleProblem extends Error {}

export const google = {
  here: true,
  token: 'google-id-token' as string | null,
  problem: null as Error | null,
  askedWith: [] as string[],
  forgotten: 0,
};

export function resetGoogle(): void {
  Object.assign(google, { here: true, token: 'google-id-token', problem: null, askedWith: [], forgotten: 0 });
}

export const googleHere = () => google.here;

export async function askGoogle(clientId: string): Promise<string | null> {
  google.askedWith.push(clientId);
  if (google.problem) throw google.problem;
  return google.token;
}

export async function forgetGoogle(): Promise<void> {
  google.forgotten += 1;
}

export function GoogleButton({ onPress, disabled }: GoogleButtonProps) {
  return (
    <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress}>
      <Text>Sign in with Google</Text>
    </Pressable>
  );
}
