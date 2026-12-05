# 0039 – The buddy celebrates: the set-tick nod and the finish screen

**Date:** 2026-12-05
**Status:** Accepted

## Context
ADR 0038 put Mr. / Ms. Locked-In on Home (pick, build stage, three moods). The rig already
has the other five states animated (character bible §8): the small nod, the fist pump,
level-up, the new-stage reveal and the comeback. This stage puts them in the app.

Shawaiz's choices (2026-12-05):
- **The nod plays after the last set of each exercise**, not every set: the workout player
  stays calm (his UI choice, ADR 0036), and the bible's fallback was "last set only".
- **A new best gets the fist pump and burst lines, no confetti.** Confetti is kept for the
  level-up, the new stage and the comeback, so each step up the ladder feels bigger. The
  new-best card's confetti from ADR 0035 goes.
- **The buddy celebrates at the top of the finish screen**, before the cards: one buddy,
  the biggest moment, once.
- **A plain finish still shows the buddy**, standing calm and proud, so the big moments
  stand out by contrast.

## Decisions

### 1. The server says what happened (`SessionResult.buddy`)
`POST /sessions/{id}/finish` adds `buddy: {buddy, path, stage_before, stage_after,
won_back, comeback}` (`training/buddy.py` `moment()`):
- **stage_before / stage_after:** the stage (ADR 0038 rules) without and with this workout,
  both as of this workout's finish time. Workouts that finished later (an older offline
  workout synced late) are left out, so it's the moment the user lived then.
- **won_back:** the stage came back with the 3rd workout after a long break: the same
  reveal, with "muscle memory" words. The drop itself is still never shown.
- **comeback:** the first trained workout after **14+ days** away (`BREAK_DAYS`, the line
  the comeback system uses, ADR 0021). Once per break. It never names the gap.
- `null` when the buddy is switched off (`BUDDY_ENABLED`), before onboarding, or when
  nothing was ticked. `buddy` inside is null until they pick on Home: then the app shows
  nothing (the pick happens on Home, not after a workout).

### 2. Only the biggest moment plays (`features/buddy/words.ts` `celebration()`)
The bible's ladder, top first:

| Moment | When | Drawn | Width | Words |
| --- | --- | --- | --- | --- |
| comeback | first workout back | wakes, laces up (her: the lace she left untied), jumps, confetti | 200 | "Welcome back. That's the hardest one done." + "Your next workouts start a little easier and build back up." |
| new stage | stage went up (incl. won back) | flash hides the body swap, jump, confetti | 200 | "Athletic · 4 kept weeks. That's consistency." / "Buff · 12 kept weeks…"; won back: "Athletic again. That's muscle memory." |
| level-up | XP level went up | jump, rays, confetti | 190 | (the level card below says it) |
| new best | 1+ new bests | fist pump, burst lines, no confetti | 150 | (the Real progress card says it) |
| plain | anything else | standing, locked-in face | 112 | none |

- It plays **once**, then holds its end pose. **A tap skips** to the end pose. It never
  holds anything up: the cards reveal underneath at their own pace and "Lock In: done"
  works at once. **Reduce motion:** the end pose, still. **Dark mode:** the sticker border.
- The firm "well done" buzz plays for a new stage and the comeback (the level card already
  buzzes for a level-up).
- A new stage is drawn **from the body before** (its flash swaps old for new: never a
  before/after side by side). From Buff there's nothing to reveal.
- Finished offline: the "saved on this phone" screen has no buddy moment (the server
  hasn't answered yet).

### 3. The nod in the player
After the last set of a main or finisher exercise (not warm-up, cool-down or practice
sets), the buddy's head and shoulders (40 px) nod next to the set count in the top bar,
then leave after 2.2 s. The top bar is always on screen (also when the next exercise
starts at once), and the nod is never over the exercise's own instructions (bible §4).

### 4. The drawings
`art/character/export_app.py` now also writes the one-shots (`nod`, `pump`, `level`,
`back`, and `stage` from slim/chubby/athletic) with `once: true` and the end pose as the
still: 62 files, about 2.8 MB. **Each drawing loads the first time it's shown** (`ART` is a
map of `() => require(…)`), so the app doesn't parse them when it starts. The player in
`ui/buddy.tsx` clamps each layer of a one-shot at its last frame and stops the clock when
it's over (nothing keeps working on a still picture).

## What we'll measure (bible §10)
- Finish-screen "Lock In: done" taps: if testers wait less or skip the moment often, the
  moment is too long.
- The nod: if testers find it repetitive, switch it off in the player (one line).
- Share of comebacks that turn into a second workout within 7 days, before and after.

## Later
Shrinking the drawings (the shading masks repeat each shape three times; `<Use>` could
share them), share cards, the buddy in squads.
