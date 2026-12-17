# 0045 · The buddy wardrobe (Lock In Pro)

Date: 2026-12-17 · Status: accepted · Builds on 0038 (the buddy), 0041 (Lock In Pro)

## Context
The free vs Pro split (2026-12-08) puts a buddy wardrobe in Pro. The rule from that split:
nothing that's free today becomes Pro, and the buddy stays free. The character bible says the
tee colour is the brand colour (§3.5), allows no customisation of body or face (§2 rule 8),
modest everyday clothing only (§2 rule 6), and the stage story (taped sneakers at Slim, new
ones and the towel at Buff) belongs to the build.

The buddy's 62 drawings are exported data with plain colour values. New shapes (a cap,
glasses, a hoodie) would mean drawing them into the rig and baking them into every drawing
(2 buddies × 4 bodies × 8 moods/moments; today 2.9 MB). Colours can be swapped while drawing,
for no new data at all.

## Decision (Shawaiz's picks, all recommended)
1. **Colours first: the band and the tee.** The band colour is his headband or her
   scrunchie, and with it the wristband, the sneaker stripe and her earrings (all drawn in the
   accent gold). Tees keep the cream logo readable. Six of each:
   - bands: **gold** (usual), **mint** (earned), sky, pink, violet, white;
   - tees: **orange** (usual: the brand colour stays the default), **charcoal** (earned),
     navy, forest, plum, teal.
   No new drawings, so the app doesn't grow. Accessories and outfits are later stages.
2. **Where:** tap the buddy on Home's world card, or Settings → "Buddy’s look" (under
   "Training with"). Both open the same sheet.
3. **Free users try everything on.** The preview wears any colour at once. A locked colour
   can't be saved: the sheet says how to get it ("This look comes with Lock In Pro." or "Free
   at 4 kept weeks, or with Lock In Pro.") and offers "See Lock In Pro ›" (placement
   `pro_feature`). Tags under each colour: Usual · Earned · "4 kept weeks" · Pro. No
   missing-out words, no countdowns (a test checks the words).
4. **Earned colours, free, kept for good:** Athletic (4 kept weeks) earns the mint band, Buff
   (12 kept weeks) the charcoal tee. They follow kept weeks in total, which never go down, so
   a long-break stage drop never takes one away (retention Flag 6: no loss-based progression).

When Pro ends, a saved Pro colour is drawn as the usual one, quietly (no copy, no animation),
and the choice stays saved: it comes back with Pro. Earned colours stay worn.

## How it works
- Server: `profiles.buddy_band`, `profiles.buddy_tee` (nullable text enums, None = the usual
  look; one migration, add_column × 2). Pure rules in `training/wardrobe.py`; GET /me/buddy
  gains `look` (what to draw now) and `wardrobe` (every colour: `how` usual/earned/pro,
  `earned_at`, `unlocked`). **PUT /me/buddy/look `{band, tee}`** saves; 403 `pro_required`
  for a locked colour (nothing saved). The route itself is free (earned colours need no Pro),
  so `test_only_what_pro_adds_needs_pro` is unchanged; the check is per colour. Event
  `buddy_dressed {band, tee}` when the saved look changes. The export carries both columns.
- App: `features/buddy/look.ts` holds the paint (main + shadow tone per colour) and the swap;
  `BuddyFigure` takes `look` and swaps the rig's four colours (gold, gold shade, orange,
  orange shade) except inside effect layers (sparkle, rays, flash, confetti, burst lines,
  ticks, mug, steam). Home's world card, the player's nod, the finish screen and the sheet's
  preview all wear the look. `ui/wardrobe.tsx` is the sheet. Pro's feature list: "Buddy
  wardrobe · Every band and tee colour for Mr. and Ms. Locked-In." is now ready.
- .NET/Unity: a material colour override on the prefab, not a new prefab.

## Checks
- Backend: `tests/training/test_wardrobe.py` (rules) and the wardrobe part of
  `tests/api/test_buddy.py` (free refused, usual saved as nothing, Athletic's mint, a long
  break keeps it, Pro wears anything and the choice waits for Pro, switching buddy keeps the
  look, bad colours 422, before onboarding 404). 1212 passed; ruff, format, mypy clean.
- App: `features/buddy/look.test.ts` (the usual look = the rig's colours; every tee keeps the
  logo at 3:1 contrast; every band stands apart from the skin in greyscale (this caught the
  first mint and sky: both darkened); every layer drawn in band/tee colours is either the
  buddy or an effect; the words), `ui/buddy-look.test.tsx` (the band changes, sparkle and rays
  stay gold), `home.test.tsx` (tap the buddy, try on Pro, wear an earned colour, a later one
  says when and opens Pro, the Settings row). 40 suites / 430 tests.
- 14/14 mutation checks caught (earned boundary, locked colour still worn, server saving a
  locked colour, event on every save, usual saved as a value, earned from the dropped stage,
  effects recoloured, look ignored, shade not swapped, world card ignoring the look, a locked
  look saveable, a new layer unsorted, a fear word, wardrobe still "Coming soon").
- Playwright on the web build, 390×844: Home, the sheet, a Pro try-on (light), her with mint
  (dark). Six colours fit one row; dark tees got a light edge on black.

## Not done
- Accessories and outfits (new rig parts, size budget to decide).
- Founding-member or Pro-only exclusive colours; seasonal colours.
- Showing the look on the waitlist page (it keeps the usual look).
