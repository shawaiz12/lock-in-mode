import { apiUrl } from './client';

it('phones use the configured API; the web app always uses its own site (ADR 0042)', () => {
  expect(apiUrl('ios', 'https://lock-in-mode-api.vercel.app/', null)).toBe('https://lock-in-mode-api.vercel.app');
  expect(apiUrl('android', undefined, null)).toBe('');
  expect(apiUrl('web', 'https://elsewhere.example', 'https://lockinmode.org')).toBe('https://lockinmode.org');
  expect(apiUrl('web', 'https://elsewhere.example', null)).toBe('https://elsewhere.example');
});
