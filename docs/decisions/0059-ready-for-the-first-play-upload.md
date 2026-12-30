# 0059 – Ready for the first Google Play upload

**Date:** 2026-12-29
**Status:** Accepted (points 1 and 5 changed by ADR 0060)

## Context
Before the first upload, the generated Android project was read line by line. It would have shown
Google and the testers:
- Expo's blue placeholder as the app icon, and its white grid as the splash screen;
- a plain square for every notification (no notification icon set);
- "display over other apps" and two old storage permissions, all from Expo's template;
- a copy of people's training data in their Google Drive backup (Android's default), which the
  privacy policy doesn't name.

## Decision
1. **One mark everywhere:** the Lock In switch, as on the website and the web app's home screen
   icon. `art/brand/export_icons.py` draws all of them, inside the part Android never cuts off.
2. **A black splash screen** in light and dark mode: the app starts on black, so there's no flash.
   It needs `expo-splash-screen`: without it Android shows the template's.
3. **`blockedPermissions`** for the three we don't use. "Download my data" uses the app's own
   folder and the share sheet.
4. **`allowBackup: false`.** Nothing useful is lost: the sign-in was never in the backup, so a
   restored phone couldn't open the account anyway. Google sign-in or the move code can.
5. **Store graphics** in `art/store/`, real screens first and the buddy last and small: Google can
   refuse an app for adults whose page looks made for children.

## Consequences
- The next build must be a new one (`eas build`): these can't be reloaded over the air.
- `app-config.test.ts` guards all of it.
- A new native package can bring permissions back: read Play's list after each upload.
