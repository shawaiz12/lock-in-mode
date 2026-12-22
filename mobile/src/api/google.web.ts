/** The web app has no Google sign-in yet (ADR 0051): it moves accounts with a code. */
export type GoogleButtonProps = { onPress: () => void; disabled: boolean; dark: boolean };

export class GoogleProblem extends Error {}

export function googleHere(): boolean {
  return false;
}

export async function askGoogle(_clientId: string): Promise<string | null> {
  throw new GoogleProblem('Google sign-in is in the Android app.');
}

export async function forgetGoogle(): Promise<void> {}

export function GoogleButton(_props: GoogleButtonProps) {
  return null;
}
