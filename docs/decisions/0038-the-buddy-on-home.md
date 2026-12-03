# 0038 – The buddy on Home: pick, build stage, three moods

**Date:** 2026-12-03
**Status:** Accepted

## Context
The character work is done: two buddies, **Mr. Locked-In** and **Ms. Locked-In**, a full
model sheet and seven animated states, all drawn from one rig in code
(`lock-in-mode/character-bible.md`, canvas "Lock In Mode — Character model sheet"). This
stage puts them in the app. The retention rule "add game layers one at a time" (ADR 0034,
retention Flag 2) says ship a small piece, measure it, then add the next one.

Shawaiz's choices for this stage (2026-12-03):
- **Scope: the Home card first.** Pick your buddy, the build stage on the server, and the
  world card's three moods (ready, week kept, asleep), behind an on/off switch. The finish
  screen celebrations (nod, fist pump, level-up, new stage, comeback) come next.
- **The pick is on Home's world card**, not a new onboarding screen: onboarding stays 8
  screens (every extra screen loses people before workout 1).
- **Testers who already trained keep their history:** the stage counts their past kept weeks.
- **Animation: Reanimated + react-native-svg**, driven by the rig's own layers and
  keyframes, not Lottie.

## Decisions

### 1. Who you train with
- `profiles.buddy`: `him` | `her` | null (not picked). Set by `PUT /me/buddy`; never by
  `PUT /me/profile`, so changing the onboarding answers keeps it.
- **Picked, never assigned by gender:** no gender question anywhere; anyone can pick either.
- Switching (Settings → "Training with") keeps the stage: the progress is the user's.
- Event `buddy_picked {buddy, changed}`, once per real change.

### 2. The build stage (`training/buddy.py`, bible §3.9)
| Stage | Drawn as | Reached at |
| --- | --- | --- |
| 1 | Slim, or Chubby for the fat-loss goal | workout 1 |
| 2 | Athletic (both starts meet here) | 4 kept weeks |
| 3 | Buff | 12 kept weeks |

- A **kept week** is the streak's rule (2+ trained workouts in the user's Monday-to-Sunday
  week, ADR 0034), counted **in total**: a gap pauses the count, never resets it. The week
  in progress counts once it's kept.
- **A long break** (more than 28 days since the last trained workout, the comeback system's
  3-week-ramp band, ADR 0021) shows the buddy **one stage down, never below 1**. **Three
  trained workouts** after the break win it back. Only the latest break counts, so it's
  one stage at most. The count itself is never touched, and nothing in the app names the
  drop (no animation, no copy: bible rule 2).
- The stage-1 body comes from the **current goal** (`lose_fat` → Chubby). From stage 2 the
  two starts are the same body.
- `GET /me/buddy` → `{enabled, buddy, stage, path, kept_weeks, next_stage_at,
  win_back_left}`; 404 `profile_not_found` before onboarding. It reads the same trained
  workouts and weeks as `GET /me/week`, so the stage and the streak always agree.

### 3. The switch
`BUDDY_ENABLED` (default true). Off: `enabled: false`, Home draws the plain world card
again and Settings hides the row. No app update needed, so if testers' numbers say the
buddy hurts, it goes away the same day.

### 4. The three moods on Home (`features/buddy/words.ts`)
Worked out on the phone from the same week the ring shows (offline workouts included):
| Mood | When | Drawn | Bubble |
| --- | --- | --- | --- |
| kept | this week has 2+ workouts | sipping the mug (his reward, bible rule 2) | "This week counts!" |
| asleep | last week missed or frozen, nothing trained yet this week | the cosy nap on the cushion | "Locked-In's resting. Ready when you are." |
| ready | everything else | idle, breathing | the usual next-step line |

Name rules (bible §9): the name only in calm rest copy and celebrations; never "misses
you", "is sad", "is waiting"; no body or weight words. A test checks every line.

### 5. How the drawing gets into the app
- The rig (`art/character/chibi*.py`, the code behind the model sheet) lives in the repo
  now. `art/character/export_app.py` turns each state into data: the drawing as a tree of
  `[tag, props, children]`, each moving group tagged with its layer name and pivot, plus
  its keyframes and a still pose. 24 files (him/her × 4 bodies × 3 moods), about 740 KB
  raw, about 5 KB each zipped. Never edited by hand: change the rig, run the exporter.
- `ui/buddy.tsx` draws the tree with react-native-svg. **One clock** (seconds since the
  buddy appeared, `useFrameCallback`) runs on the UI thread; every layer works out its pose
  from its keyframes (`features/buddy/motion.ts`, the rig's own `sample()` maths, checked
  against Python values in a test) and gets a matrix through `useAnimatedProps`. React
  never redraws the picture while it plays, which matters on cheap Android phones.
- **Reduce motion** on the phone shows the still pose. **Dark mode** adds the cream sticker
  border (bible Sheet 7: the ink outline vanishes on black).
- Reanimated and worklets come from `npx expo install` (versions bundled with SDK 58).
  Jest uses a small fake (`src/test/reanimated.tsx`), because expo-router's test helpers
  load Reanimated's own mock, which doesn't load under jest-expo.

## What we'll measure (bible §10)
- Weekly retention and the comeback rate (trained again within 7 days of a missed week)
  before and after the buddy ships. No change: keep him small; worse: switch him off.
- Share of kept weeks that get a 3rd workout (the mug must not read as "done, stop").
- Share of users who pick her; week-4 retention of fat-loss users who picked her vs
  everyone else (the Chubby start flag). Lower: let people pick the starting body too.
- Comeback rate of users with a long-break drop vs without. Lower: "never shrinks".

## Not in this stage
The finish-screen celebrations (small nod on set tick, fist pump, level-up, new stage, the
comeback), the stage win-back reveal, share cards, the buddy in squads. Next stage.
