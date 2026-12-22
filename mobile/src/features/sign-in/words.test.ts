import { GoogleProblem } from '@/api/google';
import { ApiError } from '@/api/problem';

import { accountLine, deleteWords, SIGN_OUT, signInError, SWITCH } from './words';

it('a guest hears where their progress is, and only what this app can do about it', () => {
  expect(accountLine(true, null, true)).toEqual({
    title: 'Guest account',
    line: 'Your progress is on this phone only. Sign in to have it on any phone.',
  });
  expect(accountLine(true, 'Sam', false).title).toBe('Sam · guest account');
  expect(accountLine(true, 'Sam', false).line).toMatch(/Move to another phone/);
  expect(accountLine(true, 'Sam', false).line).not.toMatch(/Sign in/);
});

it('a Google account is never called a guest', () => {
  expect(accountLine(false, 'Sam', true)).toEqual({
    title: 'Sam',
    line: 'Signed in with Google. New phone? Sign in there and carry on.',
  });
  expect(accountLine(false, null, true).title).toBe('Your account');
});

it('deleting says when it really happens: a guest now, a Google account after 30 days', () => {
  expect(deleteWords(true).body).toMatch(/right away.*can’t be undone/);
  expect(deleteWords(false).body).toMatch(/after 30 days.*Sign in with Google before then/);
  expect(deleteWords(false).body).not.toMatch(/right away/);
});

it('switching warns about this phone’s progress; signing out promises it stays', () => {
  expect(SWITCH.warning).toMatch(/stays behind/);
  expect(SIGN_OUT.body).toMatch(/stay saved/);
});

it('errors say what to do', () => {
  expect(signInError(new GoogleProblem('Play services…'))).toBe('Play services…');
  expect(signInError(new ApiError(401, 'invalid_id_token', 'Invalid ID token'))).toMatch(/Try again/);
  expect(signInError(new ApiError(503, 'provider_unavailable'))).toMatch(/off right now/);
  expect(signInError(new TypeError('Network request failed'))).toMatch(/Check your connection/);
});
