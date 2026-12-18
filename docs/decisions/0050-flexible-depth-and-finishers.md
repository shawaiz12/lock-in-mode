# 0050 · Flexible depth by goal and level, and build-your-own finishers

Date: 2026-12-18 · Status: accepted · Builds on 0049 (split depth), 0023 (intervals),
0019 (progression), 0046 (focus), 0048 (skill tracks)

## Context
After 0049 he asked for two things:
1. **Flexible depth.** 5 + 3 shouldn't be fixed: 4 + 3, 5 + 2 or 4 + 2 are fine too,
   "depending on intensity".
2. **Build-your-own finishers** (the last Pro program style from the 2026-12-08 plan). In his
   words from 0049: at the gym, push-ups and pull-ups belong in finishers and warm-ups.

## Decision round (his picks, all recommended)
- Depth: **goal + level**. Finisher: **a burnout for the day's muscle**. Build: **per day,
  on/off and the move**. Time: **counted in the day's length**.

## Decision
### 1. Depth (split.base_depth)
A deep day (one big area, legs/chest/back/shoulders, with or without arms):

| Goal and level | Big area | Triceps / biceps |
|---|---|---|
| Strength, any level (heavier, longer rests) | 4 | 2 |
| Build muscle, beginner | 4 | 2 |
| Build muscle, some experience | 5 | 2 |
| Build muscle, experienced | 5 | 3 |

Two big areas on a day: 3 each + arms 2. Three or more: 2 each + arms 2. A day of only triceps
and biceps (bro arms day): 3 each, at any goal and level. Moving up a level adds moves.
Sets are unchanged from 0049 (4 on a big area's first move, 3 on every other; 2 on a
low-intensity plan). This replaces 0049's "same for every level" rule.

### 2. Finishers: a burnout (training/finishers.py)
- **What:** one bodyweight move for the day's muscle, as many good reps (or seconds, for a
  hang) as they can. 1 set for beginners, 2 for others; beginners stop 2 reps short, some
  experience 1, experienced at the end; 60 s rest.
- **Moves per area** (offered only if their kit and safety allow it, and at most one step
  past their level): chest wall/incline/knee/push-up/close-grip/decline push-up; back dead
  hang, negative/band-assisted pull-up, table row, chin-up, pull-up; shoulders pike and
  feet-elevated pike push-up; legs bodyweight squat, reverse/walking lunge, 1½ squat;
  triceps bench dip, close-grip push-up, bodyweight triceps extension; biceps underhand table
  row, chin-up, band curl. The day's main area first.
- **The app's pick:** at home, the step the strength test placed them on; else one step under
  their level's hardest (a push-up for some experience, a decline push-up for experienced).
- **Days are matched by what they train** (`day_key`): "chest+triceps" for their own split,
  else the session kind ("push", "upper", "full_body"; full body A and B share one). A pick
  they can no longer do (kit changed) becomes the app's pick for that day.
- **Where:** last in the main block, its own group, `PlannedExercise.burnout` /
  `planned_exercises.is_burnout`. Never on the strength test, in the recovery week, in a
  circuit (stamina, 10-minute workouts) or on a low-intensity plan. On a fat-loss day it takes
  the intervals' place (one finisher a day).
- **Time:** it counts in the day: the main block's budget loses `seconds_for(level)` (sets ×
  (45 s + 60 s)), so the plan still never runs past their minutes, and the split builder's day
  lengths (0049) include it.
- **Never progressed:** not in `progresses`, the plan-wide feedback step, focus extra sets
  or interval timing. Bests still count its reps.

### 3. Pro and storage
- `profiles.finishers` (JSONB, day key → slug), built in only while Pro
  (`plans.finishers_for_build`, every build and rebuild); kept when Pro ends.
- `GET /me/finishers` (free): each strength day once (key, title, weekdays, move, app_pick,
  choices with `hold`), sets, minutes, `available` / `why_not` (low intensity; no strength
  days). `PUT /me/finishers` (Pro, in `test_only_what_pro_adds_needs_pro`): the full map; 409
  `finisher_not_available` for a day not in their week or a move not offered; the workouts
  still to do are rebuilt. Event `finishers_set {days}`.
- App: Settings → Your plan → "Finishers" → `/my-finishers` (a card per day: None + the moves,
  "The app's pick: Push-up"; Pro "Save my finishers", free "See Lock In Pro ›"; blocked
  offline or with a workout waiting to send). Player: "Finisher: as many good reps as you can,
  stop with 1 rep left." / "hold as long as you can"; target "Finisher: 2 sets, as many as
  you can". Pro features: "Your own finishers".

### 4. Picker
Unchanged from 0049, which already lets a slot take its fallback movement when every
right pick is used.

## Migration
His autogenerate "finishers": `add_column profiles.finishers` (JSONB, nullable) and
`add_column planned_exercises.is_burnout` (boolean, server default false). Nothing else.

## Tests
`tests/training/test_split.py` (depth by goal and level, shared days, arms day),
`tests/training/test_finishers.py`, `tests/api/test_finishers.py`, `tests/api/test_split.py`
(day lengths count finishers), mobile `features/finishers/words.test.ts`,
`finishers.test.tsx`, player and format tests. 29/29 mutation checks caught.
