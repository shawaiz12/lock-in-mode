# 0061 – Changing a workout while you train, one free a month, and a tour

**Date:** 2026-12-30
**Status:** Accepted. Changes ADR 0057 (decision 1: every single workout was free to change).

## Context
Using the app himself, he found: "Change this workout" looked like text, an exercise of his own
choice couldn't be put in once the workout had started, "Stop early" in the warm-up needed 3 to
5 taps, and nothing told a new person where things are.

**The stop button, measured:** it stopped one move, and "Start" for the next move came up in the
same place. A second tap started that one. A three-move warm-up took five taps to leave. The
whole screen was also drawn again 4 times a second while a timer ran.

## Decisions

### 1. Free: one changed workout a month. Pro: no limit (his choice, Claude's number)
A calendar month on their own calendar (`users.time_zone`). The limit counts workouts, not
taps: in the month's workout anything goes, before, during and at the end. Asked once before
it's used. Undone before the workout starts: given back.
- **Never asked for:** "This hurts: swap it", "Show another", skipping, correcting a set's
  numbers. Someone standing at a taken machine, or in pain, must have a free way on. A paywall
  there loses the person, and pain is safety (retention notes; ADR 0020).
- What's paid for is choosing: picking the exercise, adding exercises and sets, other numbers.
- ❌ One change (not one workout) a month: a second thought about the same workout would cost
  the month.
- Before launch is the time to do this. Taking it away later would break "nothing free becomes
  Pro" (ADR 0041) for real users. From launch on, that rule holds again.

### 2. A set they did is never refused
An extra set past the month's limit is saved, also when it comes later from a phone that was
offline. It only counts as the month's change. The app asks first; the server never throws
training away.

### 3. Changing it while they train
Under the sets: "+ Add a set", "Swap exercise", "+ Add an exercise". On the last screen too.
- **Another exercise:** the sets done stay with the old one, the new one gets the sets left with
  the plan's numbers. Not for the strength test, skill tracks, finishers, or days on a timer.
- **One more exercise:** at the end of the main block; in a circuit it joins the rounds. Its
  numbers are shown as saved and never move its progress (done tired, at the end). It pays no
  XP and never makes up for sets left out. Added and never started: gone at the finish.
- For today only. Needs a connection: the server works out the sets left.

### 4. The same muscles first, always (his rule)
Taking a place opens on that exercise's own muscle: same movement first, then the most shared
muscle parts, with the closest one marked. Adding opens on today's muscles. Other muscles are
one tap further; a search looks everywhere. "Show another" now stays with the same main muscle
while there is one, and "This hurts" prefers it right after "not harder".

### 5. One tap ends a part
"End warm-up" (HIIT, cool-down) leaves the whole part, with "Go back" for a slip. "Next move"
goes on by itself. A second tap within half a second of Start or Stop is the same tap. Only the
digits of a clock redraw now. A warm-up that was ended stays behind once a set is done, also
after leaving and coming back.
- A HIIT move left early isn't saved: a short one would make the next workout easier (ADR 0023).

### 6. Buttons look like buttons
Second actions are orange with an orange edge. Quiet ones (Cancel, Skip) have an edge of at
least 3:1 against what's behind them, tested. Rows that open something end in a chevron.

### 7. A short tour, then help where it's used
Four stops on Home for someone new, one before the first workout, three at the first exercise,
each shown once and skippable with one tap. Everything else is in Settings → "How the app
works": every feature, where it is, what it does, what's Pro, and "Show the tour again".
- ❌ A long tutorial up front: it stands between a new person and workout 1, the moment that
  matters most (retention notes, activation).

## Consequences
- **Migration:** `planned_workouts.free_change_at` (timestamptz, nullable),
  `planned_exercises.added` (boolean, default false).
- New: `GET /me/customizing`, `GET /workouts/{id}/choices`,
  `POST /workouts/{id}/exercises/{planned_exercise_id}/pick`, `POST /workouts/{id}/exercises`;
  error `free_change_used`; event `workout_changed_live`; `EditChoice.heads`,
  `WorkoutEditRead.trains`.
- The two "free" buttons also count toward what we can learn: how many use the month's change,
  and how many then look at Pro (`workout_edited`, `workout_changed_live`, `pro_interest`).
- Not yet: exercises that aren't in the library, and changing cardio days.
