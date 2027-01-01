/**
 * The Android build's settings (ADR 0051). Mistakes here cost a cloud build, or can't be
 * taken back once the app is on Google Play, so they're checked like code.
 */
import app from '../app.json';
import eas from '../eas.json';

const fs = jest.requireActual<{ readFileSync(path: string, encoding: 'utf8' | 'latin1'): string }>('fs');
const path = jest.requireActual<{ join(...parts: string[]): string }>('path');
declare const __dirname: string;

it('the app id is the one on Google Play: it can never change after the first upload', () => {
  expect(app.expo.android.package).toBe('org.lockinmode.app');
});

it('the Google library’s plugin stays out: without Firebase or an iPhone client id it stops the build', () => {
  const names = (app.expo.plugins as (string | unknown[])[]).map((p) => (Array.isArray(p) ? p[0] : p));
  expect(names).not.toContain('react-native-nitro-google-signin');
});

it('asks for nothing it doesn’t use: people see the list on Google Play (ADR 0059)', () => {
  // Expo's template adds all three. Drawing over other apps is only for the developer's red
  // error box; the storage ones are for old ways of saving files, and we use the share sheet.
  for (const extra of ['SYSTEM_ALERT_WINDOW', 'READ_EXTERNAL_STORAGE', 'WRITE_EXTERNAL_STORAGE']) {
    expect(app.expo.android.blockedPermissions).toContain(`android.permission.${extra}`);
  }
});

it('the ad library has an app id (without one the app crashes at start) and measures nothing before consent', () => {
  const ads = (app.expo.plugins as (string | [string, Record<string, unknown>])[]).find(
    (p): p is [string, Record<string, unknown>] => p[0] === 'react-native-google-mobile-ads',
  )?.[1];
  // The app id has a ~; an ad unit, with a /, belongs in Vercel (docs/deploy.md §12).
  // Ours, not Google's sample one: with that, our real ads would never load.
  expect(ads?.androidAppId).toBe('ca-app-pub-2013715398105489~3250935434');
  expect(ads?.delayAppMeasurementInit).toBe(true);
});

it('an installed app isn’t shrunk: that took out code the ad library starts with, and the app closed at once (ADR 0063)', () => {
  expect(app.expo.plugins).toContain('./plugins/no-shrinking');
  type Line = { type: string; key?: string; value: string };
  type Config = { mods: { android: { gradleProperties: (config: object) => Promise<{ modResults: Line[] }> } } };
  const plugin = jest.requireActual<(config: object) => Config>('../plugins/no-shrinking');
  const key = 'android.enableMinifyInReleaseBuilds';
  // What Expo's template says today, and the line that has to win.
  const template: Line[] = [
    { type: 'property', key, value: 'true' },
    { type: 'property', key: 'hermesEnabled', value: 'true' },
  ];
  const made = plugin({ name: 'x', slug: 'x' });
  return made.mods.android
    .gradleProperties({ ...made, modRequest: {}, modResults: template })
    .then(({ modResults }) => {
      expect(modResults.filter((line) => line.key === key).map((line) => line.value)).toEqual(['false']);
      expect(modResults).toContainEqual(template[1]);
    });
});

it('Android doesn’t copy the training data to Google Drive: the privacy policy names every copy', () => {
  expect(app.expo.android.allowBackup).toBe(false);
});

it('every icon is there, in the size Android and iPhone want (art/brand/export_icons.py)', () => {
  const plugin = <T,>(name: string) =>
    (app.expo.plugins as (string | [string, T])[]).find((p): p is [string, T] => Array.isArray(p) && p[0] === name)?.[1];
  const { android } = app.expo;
  // Without its own, a notification shows a plain square and the splash Expo's white grid.
  const icons: [string | undefined, number][] = [
    [app.expo.icon, 1024],
    [android.adaptiveIcon.foregroundImage, 1024],
    [android.adaptiveIcon.monochromeImage, 1024],
    [plugin<{ image: string }>('expo-splash-screen')?.image, 1024],
    [plugin<{ icon: string }>('expo-notifications')?.icon, 96],
  ];
  for (const [file, size] of icons) {
    const png = fs.readFileSync(path.join(__dirname, '..', file ?? 'not set'), 'latin1');
    const side = (at: number) => [0, 1, 2, 3].reduce((n, i) => n * 256 + png.charCodeAt(at + i), 0);
    expect([file, side(16), side(20)]).toEqual([file, size, size]);
  }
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
