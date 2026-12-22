# 0051 · The Android build and Google sign-in

Date: 2026-12-22 · Status: accepted · Builds on 0005 and 0006 (tokens, linking), 0024
(deleting), 0026 (the sign-in offer), 0042 (move codes)

## Context
The server has checked Google ID tokens since ADR 0005, but the app never had a button: Expo
Go can't run native code it wasn't built with, and Google's sign-in is native code. Buying Pro
needs the same step. So the app gets its own Android build now, with sign-in first and billing
as the next stage.

## Decision round (2026-12-22)
- **Order:** sign-in first, then billing (recommended).
- **Buying Pro:** guests can buy too (his pick over "sign in first"). Built with billing; the
  risk he accepted: a guest who loses the phone keeps the subscription but not the progress.
- **Play account:** a new personal one. It needs 12 testers for 14 days before launch.
- **App id:** `org.lockinmode.app`. It can never change after the first upload to Play.

## Decision
### 1. The build
- EAS Build (`mobile/eas.json`): `development` (our app plus Expo's developer menu, replaces
  Expo Go on Android), `preview` (an APK like the real one), `production` (for Play).
- Native folders stay generated from app.json, never committed.
- `.easignore` keeps secrets, waitlist exports and everything outside `mobile/` out of the
  upload. With it, EAS stops reading `.gitignore`, so it repeats what matters.
- iPhone and the web app keep working as before; Expo Go still runs the app, without Google.

### 2. The library: `react-native-nitro-google-signin`, in one file
- Expo's docs name two. The better-known one is free only on Google's old, deprecated Android
  sign-in; this one uses the current Credential Manager and ships Google's official button.
- Risk: it's young (June 2026), has one maintainer, and lists React Native up to 0.87 (we're on
  0.88). Its native core, `react-native-nitro-modules` 0.37.2, is built against 0.88. The first
  EAS build is the real check. Versions are exact, and only `src/api/google.tsx` knows the
  library, so swapping it means one file.
- Its config plugin stays OUT of app.json: without Firebase or an iPhone client id it stops the
  build. Android doesn't need it (a test guards this).

### 3. The client id comes from the server
`GET /auth/providers` → `{"google_client_id": "…" | null}`, the first of `GOOGLE_CLIENT_IDS`
(the WEB client's id). One place to set it, app and server can't disagree, and Google sign-in
can be switched off without an app update. The id is public, not a secret.

### 4. Linking first, switching only when needed
"Sign in with Google" links the Google account to the account on the phone: same account,
nothing lost. If it already has a Lock In Mode account (409 `provider_account_in_use`):
- with training on this phone, a sheet says the guest progress stays behind: "Switch to that
  account" or "Stay here";
- on onboarding's first screen there is nothing to lose, so it opens straight away.
The two accounts are never merged (ADR 0006).

Where the button is: Settings, the finish screen's offer (ADR 0026), and onboarding's first
screen, below the question. Never a wall, never before workout 1 is possible.

### 5. Signing out
- Settings → "Sign out", only for a Google account and only where this app can sign back in.
  A guest who signed out could never return.
- The account stays; the phone forgets the sign-in, Google's last account, the reminders and
  every saved copy, and starts as a new guest.
- Switching and signing out wait for a workout that hasn't been sent, so no training is lost.

### 6. Fixed on the way
- "Delete account" told everyone "right away". True for guests only: a Google account is erased
  after 30 days and signing in cancels it (ADR 0024). The sheet now says which.
- "A workout hasn't been sent yet" could show as "Can't reach Lock In Mode": the words now live
  with the other errors (`api/problem.ts`).

### Privacy
The server keeps Google's id for the account and nothing else: no name, email or photo. The
library keeps the last Google profile on the phone, encrypted, until they sign out.

## Not in this stage
- Billing (next). Google on iPhone (needs Sign in with Apple too). Google on the web app.
- Google Play also needs, before the closed test: a privacy policy page, a web page for
  deleting an account, and the data safety form.

## .NET equivalent
EAS Build ≈ a hosted build agent that signs the package. `google.tsx` ≈ one implementation of
an external login provider. Link vs switch ≈ `AddLoginAsync` vs `ExternalLoginSignInAsync`.
