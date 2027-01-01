# 0063: No code shrinking in Android release builds

- **Status:** accepted
- **Date:** 2027-01-01

## Context
The first `preview` build with the ad library (ADR 0062) closed the moment it was opened on a
real phone. Development builds never showed it.

Expo SDK 58's Android template turns R8 on for release builds
(`android.enableMinifyInReleaseBuilds=true`). R8 throws away code that nothing seems to call.
Google's ad library brings Android's WorkManager along, which starts before our app does and
creates its database by name, so R8 sees no caller, removes the constructor, and the app dies
before any of our code runs. Reported for several libraries, among them Google's ads:
expo/expo#52173, expo/expo#51337, googleads/googleads-mobile-flutter#1532.

We matched this by the library, the setting and the symptom. The phone's own crash log was not
read, and no Android build can be made in the workspace: the next build on a phone is the proof.

## Decision
`mobile/plugins/no-shrinking.js` sets `android.enableMinifyInReleaseBuilds=false` for every
build. Our own small plugin, like `single-top.js`: no new package.

## Alternatives
- **Keep R8 on and add keep rules for WorkManager.** Smaller download. But sign-in, billing and
  ads all bring native code that was never tried with R8, and each missed rule is another app
  that closes on people's phones. Worth trying later, with a phone at hand.
- **Take the ad library out.** Hides it until the next library that uses WorkManager.

## Consequences
- A bigger download than with R8. Google Play doesn't ask for R8.
- `production` had the same problem: that build would have closed on every phone.
- Before each store upload: install a `preview` build on a real phone and open it
  (docs/deploy.md §9). Tests, the web app and development builds can't show this kind of crash.
