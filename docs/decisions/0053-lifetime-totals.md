# 0053 · Lifetime totals

Date: 2026-12-22 · Status: accepted · Builds on 0034 (weeks), 0036 (Home), 0039 (finish screen)

## Context
Streaks and blocks end. People stay longer when something has no finish line and can't be lost.
We had the counts already but showed them only to guests, on the sign-in offer.

## His picks (2026-12-22, all recommended)
A slim row on Home (not a big card: Home is full already) · workouts, sets, weeks kept (kilos
would be 0 for home users, minutes count long pauses) · the finish screen says the count, and
round numbers get a gold card without confetti.

## Decision
- `GET /me/totals` → `{workouts, sets, weeks_kept}`. Counted from stored workouts on each read:
  no new table, no counter that could drift. Finished workouts only, so nothing is taken back.
  Weeks kept are in total, not in a row: the same number the buddy grows with.
- Home: "All time · 23 workouts · 1,412 sets · 9 weeks kept", under the tiles; tap opens Your
  progress. Hidden before the first workout. A workout still on the phone (offline) joins once
  it's sent, so the three numbers always belong together.
- Finish screen: `SessionResult.lifetime` `{workout_number, milestone}`. "23 workouts locked in
  so far." On 10, 25, 50 and then every 50: a gold card. A workout sent late keeps its own
  place in the count.
- Free for everyone. Nothing about it warns, resets or ranks.

## .NET equivalent
A read-only query service over existing tables, like a LINQ `Count()` behind a GET endpoint.
