/**
 * Android's "launchMode" for our one screen: singleTop, not Expo's default singleTask
 * (ADR 0054). Google Play may send someone to their bank's app to approve a payment. With
 * singleTask, coming back throws the purchase away; with singleTop it carries on.
 * EAS runs this while it makes the Android project (`expo prebuild`); it changes one word
 * in AndroidManifest.xml. .NET MAUI: LaunchMode on the [Activity] attribute.
 */
const { AndroidConfig, withAndroidManifest } = require('expo/config-plugins');

module.exports = function singleTop(config) {
  return withAndroidManifest(config, (android) => {
    const activity = AndroidConfig.Manifest.getMainActivityOrThrow(android.modResults);
    activity.$['android:launchMode'] = 'singleTop';
    return android;
  });
};
