# 0064: A smooth buddy, and popups that fit the screen

- **Status:** accepted
- **Date:** 2027-01-01

## Context
The first build that opened on a real Android phone (ADR 0063) lagged everywhere, most on Home,
and the tour's first popup ran off the bottom of the screen. Neither shows in a browser on a
computer, which is where the screens had been looked at.

- **The lag.** The buddy was one SVG: about 450 shapes with 19 to 23 masks. react-native-svg
  paints an SVG into one bitmap in the phone's main thread, and throws the bitmap away when
  anything in it changes. An arm moved 60 to 120 times a second, so everything was painted
  again 60 to 120 times a second, also behind other screens: Home stays there underneath.
- **The popup.** The tour assumed its bubble is 230 high. It is 290 to 314, more with big letters.

## Decision
**The buddy.** `art/character/parts.py` cuts every drawing wherever something moves: on Home, 19
small pictures. Each is painted once. Then only the finished pictures move:
- on phones with React Native's Animated and its native driver (`ui/buddy-motion.tsx`): the
  curves go to the phone's animation engine once, and no JavaScript runs while it plays;
- in the web app with the browser's CSS animations (`ui/buddy-motion.web.tsx`), because there
  Animated has no engine and would run in JavaScript (measured: worse than before).

It stops while another screen is on top of Home. The drawings, colours, looks and movements are
the same: 114 moments compared pixel by pixel differ only in the smoothing of edges.

**The tour.** The bubble is measured, then placed under or above the thing in the light, always
whole between the clock and the phone's own buttons (`features/tour/place.ts`). With no room on
either side, the screen scrolls first. With huge letters the words scroll, never the buttons.

**Narrow phones and big letters.** The top bar says "Level 7" (screen readers still hear "Lock In
level 7") and stays one line high; the week tile is wider, so its words don't break.

## Alternatives
- **Fewer frames a second** (12 instead of 60): less work, still a stutter at each one.
- **Ready-made images per frame:** nothing to paint, but 36 looks × 8 bodies × 8 states.
- **No animation on Home:** the cheapest. The buddy is the reason the card is there.

## How it was measured
Home in a browser slowed down six times, share of the time the main thread is busy: light 37% →
14%, dark 68% → 25%. That is the web. On Android the gain can't be measured in the workspace: the
number that matters there is how often the drawing is painted, from every frame to once.

## Consequences
- A new layer in the rig needs nothing special: the exporter cuts it. It refuses a mask or a fade
  around moving parts.
- New moving things on a screen: move finished pictures (Animated with `useNativeDriver`), never
  change an SVG frame by frame.
- Still to check on a real phone: the lag itself, and any other button that sits wrong.
