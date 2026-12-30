# 0060 – The store listing after the ASO research

**Date:** 2026-12-30
**Status:** Accepted

## Context
Before anything goes to Google Play, the name, texts and pictures were checked against Google's
own rules, what people type in Play search, and the pages and one-star reviews of the big workout
apps. In "lock in" searches almost every result is an app locker or a focus timer, and our icon, a
plain switch, looked like one of them. Most people see only the icon, the name and the first two
or three screenshots.

## Decision
1. **Name:** "Lock In Mode: Workout Planner" (29 of 30 characters). Play suggests "workout
   planner" before "workout plan". The app's name on the phone stays "Lock In Mode".
2. **Icon:** the switch became the handle of a dumbbell, white on orange. It still says "Lock In",
   and now also "gym". `art/brand/export_icons.py` draws it for the store, the launcher, the
   splash and notifications. The launcher's orange is `adaptiveIcon.backgroundColor` in app.json.
3. **The first message is "made for you"** (goal, level, place, time, sore areas), not only the
   schedule. Screenshots: made for you, your level, one step at a time, home or gym, busy week,
   change it, muscles, weekly streak. `art/store/make_store.py` builds them from `raw/`.

## Consequences
- A new build is needed: icons can't be reloaded over the air.
- The website and the web app keep the plain switch for now.
- Texts, forms and the rating plan live in the Google Play answer sheet, not in the repo.
- After launch, Play's own A/B tests decide between pictures, one change at a time.
