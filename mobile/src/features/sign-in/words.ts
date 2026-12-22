/**
 * Words for signing in with Google and out again (ADR 0051). Pure, so they're tested
 * without a screen. Rules: say what happens to their progress, no fear, no pressure.
 */
import { GoogleProblem } from '@/api/google';
import { describeError, isApiError } from '@/api/problem';

export type AccountLine = { title: string; line: string };

/** Settings' account card. `canGoogle`: this app can show Google's sign-in right now. */
export function accountLine(guest: boolean, name: string | null, canGoogle: boolean): AccountLine {
  if (!guest) {
    return {
      title: name ?? 'Your account',
      line: 'Signed in with Google. New phone? Sign in there and carry on.',
    };
  }
  return {
    title: name ? `${name} · guest account` : 'Guest account',
    line: canGoogle
      ? 'Your progress is on this phone only. Sign in to have it on any phone.'
      : 'Your progress is on this phone only. New phone? Use “Move to another phone”.',
  };
}

/** The finish screen's offer (ADR 0026), where the Google button can't be shown. */
export const OFFER_ELSEWHERE = 'It’s on this phone only. New phone? Settings → Move to another phone.';

export const OFFER_LINE = 'Sign in once and all of this is there on any phone.';

export const SAVED_LINE = 'Saved to your Google account.';

/** "That Google account already has a Lock In Mode account": what switching means here. */
export const SWITCH = {
  title: 'You already have an account',
  body: 'This Google account has its own Lock In Mode account. You can switch to it now.',
  warning: 'The guest progress on this phone stays behind and can’t be added to it.',
  subscription: 'Your Lock In Pro subscription comes with you.',
  yes: 'Switch to that account',
  no: 'Stay here',
} as const;

export const SIGN_OUT = {
  title: 'Sign out?',
  body: 'Your plan, workouts and streak stay saved. Sign in with the same Google account to get them back.',
  yes: 'Sign out',
  no: 'Stay signed in',
} as const;

/** The delete sheet: a guest is erased at once, a Google account after 30 days (ADR 0024). */
export function deleteWords(guest: boolean): { body: string; button: string } {
  return guest
    ? {
        body: 'Everything goes, right away: your plan, every workout and set, your bests, XP and streak. This can’t be undone.',
        button: 'Delete for good',
      }
    : {
        body: 'Your account closes now, and everything in it is erased after 30 days: your plan, every workout and set, your bests, XP and streak. Sign in with Google before then to keep it.',
        button: 'Delete my account',
      };
}

/** Google keeps charging someone who only deletes the account (ADR 0054). */
export const STILL_CHARGED =
  'Deleting your account doesn’t cancel Lock In Pro. Cancel it in Google Play first, or Google keeps charging you.';

export const WELCOME_BACK = {
  title: 'Welcome back',
  body: 'Your account won’t be deleted. Everything is still here.',
} as const;

export function signInError(error: unknown): string {
  if (error instanceof GoogleProblem) return error.message;
  if (isApiError(error, 'invalid_id_token')) return 'Google sign-in didn’t work. Try again.';
  if (isApiError(error, 'provider_unavailable')) return 'Google sign-in is off right now. Try again later.';
  return describeError(error);
}
