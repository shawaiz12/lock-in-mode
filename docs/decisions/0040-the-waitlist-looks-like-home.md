# 0040 – The waitlist page looks like Home

**Date:** 2026-12-08
**Status:** Accepted (changes the page from ADR 0037; the API, the line and the offer stay)

## Context
The first page (ADR 0037) explained the app in words: a lead paragraph, a drawn "peek at
Home", three numbered steps, a "for you if…" list, a perks section and five questions.
Since then the buddy shipped (ADR 0038, 0039), and Home is now the most recognisable
thing about the app. Shawaiz (2026-12-08): the page has too much text, and it should look
like our Home screen with the character. He also didn't want a launch month on the page
any more: sign-in, store builds, Pro and billing, the privacy policy and the launch email
are still to come, and "Launching December 2026" might not hold.

The checks (marketing knowledge Source 12, retention knowledge):
- Plain, short copy converts better (11.1% vs 5.3% at a 5th–7th grade level), so cutting
  text is in line with the research.
- "Sell the feeling, show the character" (marketing Source 11): the buddy is the part
  nobody else has.
- A vaguer date creates less urgency, so the founding offer ("before launch") must stay in
  sight: it now carries the urgency, honestly.
- Things the page can't lose: the offer, the email box near the top, and the referral
  line + sharing after joining.

## Decisions
1. **Home, on the page.** Under the headline: the HUD (level chip, gold XP bar, streak
   chip, example numbers) and the world card (sky, sun, clouds, hills, the strip), with
   **both buddies** standing ready and Home's real pick line in the bubble ("Who's
   training with you?"). The strip says what's true: "Your buddy grows with every week
   you keep." (stages come from kept weeks, ADR 0038). Then the form.
2. **The buddies are the rig's own drawing.** `art/character/export_site.py` writes
   `static/buddy-him.svg` and `buddy-her.svg` from `chibi_anim.idle()` at the Athletic
   stage: the same animated SVG the canvas shows, CSS keyframes inside, the still pose
   with "reduce motion". Loaded with `<img>`, so its classes and ids can't clash with the
   page and the page's strict CSP stays as it is. ~31 KB and ~35 KB. Dark mode adds the
   cream sticker border round them (drop-shadows, bible Sheet 7), like the app. A test
   re-runs the exporter and compares, so nobody edits the files by hand.
3. **Less text.** Gone: the lead paragraph, the "peek at Home" phone, the three steps, the
   shoulders section, the "for you if…" list, the perks section and the "Who's building
   this?" question. In their place: three tiles in Home's style (plans every set · a
   weekly streak, not daily · built to train every muscle head) and four short questions.
   The offer is one line at the top of the form: "Join before launch: 50% off your first
   year of Pro, plus a Founding badge." The status card after joining doesn't change.
4. **"Launching soon".** `WAITLIST_LAUNCH_LABEL` now defaults to `soon` (the chip reads
   "Launching soon · Android & iPhone"; the FAQ "Launching soon, on Android and iPhone at
   the same time."). When the date is firm, set the variable to the month and redeploy.
   "Is it free?" now says what's decided: workouts and plans are free, Pro adds extras.
5. Still guarded by tests: no em dashes, no inline script or style, nothing from other
   sites, "built to train every one", "weekly streak", both stores at once, no month
   ("December") by default.

## Consequences
- The page is about half as long on a phone; the form starts right under the world card,
  and the sticky "Lock me in" button covers the rest.
- A change to the buddy's idle loop shows on the page after `python3
  art/character/export_site.py` (the test fails until it's re-run).
- If `WAITLIST_LAUNCH_LABEL` was set in Vercel's environment variables, it overrides the
  new default: delete it there (or set it to `soon`).

.NET: like swapping a Razor Page's markup for one that reuses the app's components, with
the component's art exported to `wwwroot` by a build step.
