# 0057 – Change a workout yourself

**Date:** 2026-12-28
**Status:** Accepted. One workout a month is free since [ADR 0061](0061-changing-a-workout-while-you-train.md); it can also be changed after it's started.

## Context
A tester wanted to customize his workouts, not only the split. Until now an exercise could only
be swapped inside a started workout, for one the app picked.

Freedom keeps people training, but an empty builder asks a beginner to be a coach (retention
notes, sources 1 and 3). So the ready-made plan stays the default, and everything in it can be
changed.

## Decisions

### 1. This workout free, every week Pro (his choice)
Any strength workout still to do in the block: pick another exercise, add, take out, move, and
change sets, reps, time and rest. Saving asks one question: "Just this workout" (free) or
"Every Push day" (Lock In Pro).
- Kept per day of the plan ("push", "upper:A", "custom:Chest and triceps"), in every week and
  block. It waits on the profile when Pro ends and comes back with Pro, like finishers (0050).
- Undo goes one step back: this workout's change first, then the kept day.

### 2. The app keeps doing its part
Minutes are counted while they edit, the warm-up and cool-down follow when the muscles change,
the recovery week of a kept day stays lighter, and an exercise that hurts gets a stand-in.
- Notes are friendly and never stop a save: longer than they asked for, or more sets for one
  muscle in a workout than their level needs in a week. Only for what their change added.
- **They can pick anything their kit allows.** Sore areas and hard moves are said, not hidden.
  Not offered: jumping after a "yes" on the safety check, and what they swapped out for pain.
- Up to 12 exercises and 10 sets each.

### 3. What stays as it is
- The strength test (it places them), skill track practice and finishers (each has its own
  screen). The rest of those workouts can change.
- Cardio, HIIT and mobility days: they run on a timer with rules of their own.
- A started workout: there it's swapping and extra sets (0020, 0056).
- "Every week" isn't offered from a lighter week, a comeback, the strength test or a changed
  week (0055): those numbers aren't normal ones.

### 4. What they type is what they see, and progress is safe
Plans hold base numbers and each exercise's progress goes on top (0019). So an edit is compared
with what the screen showed:
- **Untouched:** keeps following progress.
- **Only the sets changed:** the plan's own number moves; progress stays on top.
- **Other reps or seconds, this workout:** marked `typed`: shown exactly like that, and no step
  in their progress. Or 3-5 heavy reps today would set the weight for next week's 8-12.
- **Other numbers, every week:** they are the new start: the extra set, rep nudge and longer hold
  on top of the old ones go, the suggested weight stays, and progress goes on.
- An exercise they chose (`own_pick`) still gets heavier, but never turns into a harder one.

A rebuild (a swap for pain, a new skill step) leaves a workout they changed by hand alone,
except what hurts.

### 5. XP
A workout pays for the share done of what it asks for (0056). One they made shorter counts as a
whole one: showing up is the point.

## Consequences
- **Migration:** `planned_workouts.edited`, `planned_exercises.typed` and `own_pick` (boolean,
  default false), `profiles.kept_workouts` (JSONB, nullable).
- New: `GET/PUT/DELETE /workouts/{id}/edit`, `POST /workouts/{id}/edit/check`, error
  `edit_not_possible`, event `workout_edited`.
- Not yet: making your own pairs (a pair stays one while both halves are next to each other),
  changing cardio days, and editing a workout after it's started.
