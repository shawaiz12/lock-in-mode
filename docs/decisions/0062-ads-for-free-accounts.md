# 0062: Ads for free accounts

- **Status:** accepted
- **Date:** 2026-12-30

## Context
Shawaiz wants the free app to earn something: ads from day one, at their natural places, personalized.
The research (project doc `ads-knowledge.md`) says ads pay little per free user and cost
retention when there are many, so the places are few and never inside the training itself.

Claude's advice was to wait for the public launch and to start after six workouts; he decided
on now and day one. What makes that safe is a switch on the server.

## Decision
**Three places, Android app only, free accounts only:**

| Ad | Where | How often |
|---|---|---|
| Full screen | After a finished workout, when they tap the button that goes Home | At most once a day, from workout 1 |
| Card, marked "Ad" | Your progress and Your workouts, below something of theirs | One per screen |
| Video | In "You changed a workout this month": opens this workout for changes too | Only when they tap it; opens at most 2 workouts a month |

Never: before or during a workout, in a rest, over the finish screen, on Home, when the app
opens or closes. No banners. Pro has none, and "No ads" is on the Pro screen while free
accounts really get them. The web app has none.

**The switch:** `ADS_MODE` = `off` (default), `test` (Google's own test ads) or `real` (the AdMob
units in `ADMOB_FULL_SCREEN_UNIT`, `ADMOB_CARD_UNIT`, `ADMOB_VIDEO_UNIT`; a missing one is just off).
`GET /me/ads` says which units this person's app may use. No app update needed to stop them.

**Late means none.** The full-screen ad loads while they're on the last screens and shows only if
it's ready at that tap. A video they stopped waiting for never starts. Every failure is "no ad".

**The video's reward** is `planned_workouts.ad_change_at`. That workout stays open for changes,
also after an undo and into the next month. The app says the video was watched and the server
believes it: a made-up claim wins two changed workouts a month, not worth asking Google to confirm.

**Privacy.** Google gets the ad unit and "personalized: yes or no" from us, never anything about
the person or their training. Google's consent form comes first where the law asks for one, on
Home, not at the end of a workout. Settings has "Personalized ads" (on by default) and, where the
law gives one, the form again. The library's own measuring waits until ads start. Nothing rated
above PG. The privacy policy says all of it.

`/app-ads.txt` names our AdMob account, read from the units.

## How
- **Migration:** `planned_workouts.ad_change_at` (timestamptz, nullable).
- New: `GET /me/ads`, `POST /workouts/{id}/watched-video`, error `no_video_left`, event `video_watched`;
  `GET /me/customizing` gains `free_used` and `videos_left`.
- App: `react-native-google-mobile-ads`; `src/api/ads.ts` is the only file that knows it.
  `state/ads.ts` (when), `ui/ad-card.tsx`, `ui/change-gate.tsx` (the video).
- `app.json` holds Google's sample AdMob app id until ours exists: without any id the app would
  crash at start. Real units need our own id there, and a new build.

## Not done
- The iPhone (needs Apple's tracking question), ads from other networks.
- A group without ads to measure what they cost in retention.
- Tested with a stand-in for Google and in the browser, not on a phone.
