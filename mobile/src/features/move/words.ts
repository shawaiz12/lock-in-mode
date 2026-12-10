/**
 * Moving to another phone (ADR 0042): the code's shape and the words around it. Pure,
 * tested without screens. The server decides what's valid; this only helps typing.
 */

/** The letters codes use: no 0/O, 1/I/L (server: services/move.py ALPHABET). */
export const CODE_ALPHABET = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
export const CODE_LENGTH = 8;

/** What's been typed, tidied as they type: capitals, the dash after 4, nothing else.
 * "k7qf 3m" → "K7QF-3M". Letters codes never use are dropped. */
export function tidyCode(typed: string): string {
  const chars = [...typed.toUpperCase()].filter((ch) => CODE_ALPHABET.includes(ch)).slice(0, CODE_LENGTH);
  const code = chars.join('');
  return code.length > 4 ? `${code.slice(0, 4)}-${code.slice(4)}` : code;
}

export function isWholeCode(tidied: string): boolean {
  return tidied.replace('-', '').length === CODE_LENGTH;
}

/** "Works for 9 more minutes" / "Works for 1 more minute" / "This code has run out". */
export function timeLeftLine(expiresAt: string, now: number): string {
  const ms = new Date(expiresAt).getTime() - now;
  if (ms <= 0) return 'This code has run out. Make a new one.';
  // Rounded down: it never promises more time than is left (a phone clock a little
  // behind the server still says "10", not "11").
  const minutes = Math.max(1, Math.floor(ms / 60_000));
  return `Works once, for ${minutes} more ${minutes === 1 ? 'minute' : 'minutes'}.`;
}

export const MOVE_STEPS: string[] = [
  'Open Lock In Mode on the other phone (or from your Home Screen).',
  'On the first screen tap “I have a code”, or go to Settings → I have a code.',
  'Type this code. That phone opens your account, with all your progress.',
];
