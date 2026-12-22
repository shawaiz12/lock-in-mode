/**
 * The Android build's settings (ADR 0051). Mistakes here cost a cloud build, or can't be
 * taken back once the app is on Google Play, so they're checked like code.
 */
import app from '../app.json';
import eas from '../eas.json';

const fs = jest.requireActual<{ readFileSync(path: string, encoding: 'utf8'): string }>('fs');
const path = jest.requireActual<{ join(...parts: string[]): string }>('path');
declare const __dirname: string;

it('the app id is the one on Google Play: it can never change after the first upload', () => {
  expect(app.expo.android.package).toBe('org.lockinmode.app');
});

it('the Google library’s plugin stays out: without Firebase or an iPhone client id it stops the build', () => {
  const names = (app.expo.plugins as (string | unknown[])[]).map((p) => (Array.isArray(p) ? p[0] : p));
  expect(names).not.toContain('react-native-nitro-google-signin');
});

it('every kind of build talks to the hosted API, over https', () => {
  const { base, ...builds } = eas.build;
  expect(base.env.EXPO_PUBLIC_API_URL).toMatch(/^https:\/\//);
  for (const build of Object.values(builds)) expect(build.extends).toBe('base');
});

it('only the development build carries the developer menu', () => {
  expect(eas.build.development.developmentClient).toBe(true);
  expect(eas.build.preview).not.toHaveProperty('developmentClient');
  expect(eas.build.production).not.toHaveProperty('developmentClient');
});

it('a build upload leaves out secrets and people’s emails (.easignore replaces .gitignore)', () => {
  const lines = fs.readFileSync(path.join(__dirname, '..', '..', '.easignore'), 'utf8').split('\n');
  for (const secret of ['.env', '.env.*', 'waitlist*.csv']) expect(lines).toContain(secret);
  expect(lines).not.toContain('/mobile');
});
