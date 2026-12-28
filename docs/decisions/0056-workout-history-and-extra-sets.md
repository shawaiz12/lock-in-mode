# 0056 – Workout history and extra sets

**Date:** 2026-12-28
**Status:** Accepted

## Context
A tester who tracks everything asked for more: "sets/reps and other workout tracking metrics
should be there as well". The app already saved every set, but never showed a finished workout
again, a typo stayed for good, and a set beyond the plan had nowhere to go.

The retention notes ask for real progress as the headline, one tap per set, and nothing that
shames (principles 1, 2, 4). So: more to look at and more freedom, no more to fill in.

## Decisions

### 1. Workout history, and extra sets (his choice)
- ❌ Notes and "how hard was it" per set: more to fill in on every set, for everyone.

### 2. Every past workout, set by set, free
Home's "All time" row and Your progress → the list → one workout: time, sets, kg lifted, the
bests made in it, every set. Nothing new is stored: it's read from the sets, so it always agrees
with the bests, graphs and totals. Free, because looking at your own work keeps you training;
graphs over time stay Pro (ADR 0041).
- No time is shown past 4 hours: that workout was left open, and "23 h" would mean nothing.

### 3. A wrong number can be fixed later
Tap a set, change it. **What follows:** bests, graphs, kg, totals, and the next suggested weight
when it came from this workout, so 100 typed instead of 10 never comes back as "102.5 kg next
time". It moves to the weight really lifted, never a step up. **What stays:** XP, level, streak
and week: they were earned by training.
- A fix changes a set, never adds or removes one: those would rewrite the week and the streak.
- When the set was done stays too, or an old set would become "last time".
- It needs a connection. The set lives on the server by then.

### 4. Extra sets
"+ Add a set" under the sets, "+ One more set of Bench press" while resting after its last set
(that's when people want one), and from More or the last screen for anything already done. A pair
or a circuit gets a round. It starts from the numbers just lifted, stays one tap, and works
offline like any set.
- Only strength work. Not warm-ups, cardio or HIIT; not the strength test (one honest try) or a
  finisher (already all they have). Up to 5 per exercise.
- In a recovery week or a comeback one line says the planned sets are enough. It never blocks.

### 5. Real work, but the plan doesn't chase it
Extra sets count in the history, bests, totals and muscles. They don't:
- **pay XP**, or make up for planned sets left out: more isn't the goal, showing up is;
- **move the next weight**: a light set to finish would pull it down;
- **become "last time"**.

### 6. Fixed on the way: what a workout asked for is kept
Progress and comebacks can ask for fewer or more sets than the plan's own number (ADR 0019,
0021), and XP was still counted against the plan's. Someone who did everything on the screen
could get 78 XP of 100. Finishing now saves the number that was asked for: doing all of it is
the whole workout, and a set past it is an extra one.

## Consequences
- **No migration.** Extra sets are set numbers the API already accepted (up to 20).
- New: `GET /me/workouts`, `GET /me/workouts/{id}`, `PUT /me/workouts/{id}/sets/{…}/{n}`, error
  `past_workout_not_found`.
- An older app keeps working: it just has no button for extra sets.
- Not yet: adding a set someone forgot to tick, or removing one. Known: on an assisted pull-up
  machine the kg is help, not weight lifted, and it's counted like any other (as in the block
  trends since ADR 0041).
