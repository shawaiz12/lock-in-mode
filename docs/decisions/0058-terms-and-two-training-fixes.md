# 0058 – Terms of service, help on assisted machines, cardio days that hurt

**Date:** 2026-12-29
**Status:** Accepted

## Context
Google Play asks traders for a terms of service link for each app, and the site had none. Two
training bugs turned up while checking 0057:
- On the assisted pull-up machine the kg is **help**, but it was treated like a weight: a good
  workout suggested 5 kg **more** help, the most help was the "best", and it was added to "kg
  lifted". Progress went backwards.
- Swapping out the one move of a cardio day again and again ("this hurts") could leave an empty
  workout.

## Decisions

### 1. `/terms`
Same look and security headers as `/privacy`, linked in every page's footer, in Settings and on
the Pro screen. Plain English: health first (not medical advice), 13+ and a parent's yes under
18, how Lock In Pro renews, is cancelled and refunded (through Google Play), fair use, law.
- It only promises what the code or Google Play does. The trial length comes from the settings.
- `TERMS_UPDATED` in `web/site.py` changes with the words.
- Written by Claude, not a lawyer: have one read it before a big launch. His to confirm: the law
  of Pakistan, and the age rules.

### 2. Less help is harder
`exercise_rules.ASSISTED` names the machines (one today). For those:
- **Next time:** the top on every set → one pin **less** help (`less_help`). A step back or a
  comeback → more help (`more_help`). At the last pin: an extra set, then it stays. The base is
  the most help used, like the lightest weight elsewhere.
- **Bests and graphs:** a measure of its own, `help`: the least help. The graph climbs as the kg
  goes down. Never in "kg lifted" or "kg moved".
- The API says it with `assisted` on every exercise; the app writes "35 kg help".
- Nothing is rewritten: sets are stored as before, so old workouts are right at once. A
  suggestion that already went the wrong way corrects itself after the next good workout.

### 3. A cardio day is never empty
- Its swaps ("this hurts" and "show another") pick only from moves you can keep up for long.
- When the usual ones are gone: march in place, shadow boxing, side steps, step jacks. When all
  of those hurt too: the day becomes gentle stretches, called Mobility.
- When walking hurts, the plan no longer asks to jog.

## Consequences
- No migration. API: `ExerciseRef.assisted`; `help` in the measures and bests; `less_help` and
  `more_help` in the changes.
- A new assisted machine needs its slug in `ASSISTED`; a test finds one that's forgotten.
