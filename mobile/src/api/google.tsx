/**
 * Google's own sign-in on Android (ADR 0051). The ONLY file that knows which library does
 * it, so swapping the library means changing this file and nothing else.
 *
 * It needs native code that Expo Go doesn't have, so the library is loaded only when it's
 * there (`googleHere`). In Expo Go, on iPhone (later, together with Apple sign-in) and on
 * the web (google.web.ts) there is simply no Google button.
 *
 * The phone shows Google's account picker; we get back an ID token: a note signed by
 * Google saying who this is. Our server checks it (core/identity.py) and keeps only
 * Google's id for the account: never the name, the email address or the photo.
 * .NET: like an IExternalLoginProvider with one Android implementation.
 */
import { isRunningInExpoGo } from 'expo';
import { Platform } from 'react-native';

type Library = typeof import('react-native-nitro-google-signin');

export type GoogleButtonProps = {
  onPress: () => void;
  disabled: boolean;
  dark: boolean;
};

/** Google couldn't do it, with words for the person. Not used when they just closed the picker. */
export class GoogleProblem extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'GoogleProblem';
  }
}

let library: Library | null | undefined;

function load(): Library | null {
  if (library === undefined) {
    library = null;
    if (Platform.OS === 'android' && !isRunningInExpoGo()) {
      try {
        // Not an `import`: the library looks for its native half the moment it loads, and
        // would crash the whole app where there is none.
        // eslint-disable-next-line @typescript-eslint/no-require-imports
        library = require('react-native-nitro-google-signin') as Library;
      } catch {
        // An app built before the library was added: no button until it's updated.
      }
    }
  }
  return library;
}

/** Can this app show Google's sign-in at all? */
export function googleHere(): boolean {
  return load() !== null;
}

/** Google's account picker. Returns the ID token, or null when they closed it. */
export async function askGoogle(clientId: string): Promise<string | null> {
  const google = load();
  if (!google) throw new GoogleProblem('Google sign-in isn’t in this version of the app.');
  const { GoogleOneTapSignIn, isSuccessResponse, isCancelledResponse } = google;
  try {
    GoogleOneTapSignIn.configure({ webClientId: clientId });
    await GoogleOneTapSignIn.checkPlayServices();
    const answer = await GoogleOneTapSignIn.presentExplicitSignIn();
    if (isSuccessResponse(answer)) return answer.data.idToken;
    if (isCancelledResponse(answer)) return null;
  } catch (error) {
    throw new GoogleProblem(wordsFor(google, error));
  }
  throw new GoogleProblem('No Google account on this phone. Add one in the phone’s settings, then try again.');
}

function wordsFor({ isErrorWithCode, statusCodes }: Library, error: unknown): string {
  const code = isErrorWithCode(error) ? error.code : null;
  if (code === statusCodes.PLAY_SERVICES_NOT_AVAILABLE) {
    return 'Google Play services is missing or needs an update on this phone.';
  }
  if (code === statusCodes.DEVELOPER_ERROR) return 'Google sign-in isn’t set up for this app build yet.';
  return 'Google sign-in didn’t work. Check your connection and try again.';
}

/** Forget which Google account was used here, so the next sign-in asks again. Never throws:
 * signing out of Lock In Mode must work even if Google's part doesn't. */
export async function forgetGoogle(): Promise<void> {
  try {
    await load()?.GoogleOneTapSignIn.signOut();
  } catch {
    // nothing to undo
  }
}

/** Google's official button (their rules: their logo, colours and words, untouched). */
export function GoogleButton({ onPress, disabled, dark }: GoogleButtonProps) {
  const google = load();
  if (!google) return null;
  return (
    <google.GoogleSignInButton
      size="standard"
      colorScheme={dark ? 'dark' : 'light'}
      signInBehavior="none"
      disabled={disabled}
      onPress={onPress}
    />
  );
}
