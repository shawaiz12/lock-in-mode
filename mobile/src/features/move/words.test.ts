import { isWholeCode, tidyCode, timeLeftLine } from './words';

it('tidies a code as it’s typed: capitals, one dash, only letters codes use', () => {
  expect(tidyCode('k7qf')).toBe('K7QF');
  expect(tidyCode('k7qf3')).toBe('K7QF-3');
  expect(tidyCode('k7qf 3mxa')).toBe('K7QF-3MXA');
  expect(tidyCode('K7QF-3MXA')).toBe('K7QF-3MXA'); // already tidy: stays
  expect(tidyCode('k7qf-3mxa-extra')).toBe('K7QF-3MXA'); // never longer than a code
  expect(tidyCode('O0I1L')).toBe(''); // letters that read as others are never in codes
  expect(isWholeCode('K7QF-3MXA')).toBe(true);
  expect(isWholeCode('K7QF-3MX')).toBe(false);
});

it('says how long a code still works, never more than is left', () => {
  const now = Date.parse('2026-12-10T10:00:00Z');
  expect(timeLeftLine('2026-12-10T10:10:00Z', now)).toBe('Works once, for 10 more minutes.');
  expect(timeLeftLine('2026-12-10T10:09:59Z', now)).toBe('Works once, for 9 more minutes.');
  expect(timeLeftLine('2026-12-10T10:00:30Z', now)).toBe('Works once, for 1 more minute.');
  expect(timeLeftLine('2026-12-10T10:00:00Z', now)).toBe('This code has run out. Make a new one.');
});
