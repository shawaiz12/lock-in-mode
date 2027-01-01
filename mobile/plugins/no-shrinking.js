/**
 * Release builds keep all their Android code: no "R8" shrinking (ADR 0063).
 *
 * Expo SDK 58 switched R8 on for release builds. It throws away code that nothing seems to
 * call, and so it also threw away the start of WorkManager, which Google's ad library brings
 * along: the installed app closed the moment it was opened, before any of our code ran
 * (https://github.com/expo/expo/issues/52173). Development builds are never shrunk, so they
 * don't show it. The price of "off" is a somewhat bigger download.
 * EAS runs this while it makes the Android project (`expo prebuild`); it changes one line in
 * gradle.properties. .NET: PublishTrimmed=false, for the same reason (reflection).
 */
const { withGradleProperties } = require('expo/config-plugins');

const KEY = 'android.enableMinifyInReleaseBuilds';

module.exports = function noShrinking(config) {
  return withGradleProperties(config, (android) => {
    android.modResults = [
      ...android.modResults.filter((line) => line.type !== 'property' || line.key !== KEY),
      { type: 'property', key: KEY, value: 'false' },
    ];
    return android;
  });
};
