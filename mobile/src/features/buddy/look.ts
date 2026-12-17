/**
 * The buddy's wardrobe (ADR 0045). Pure: the paint for each colour, which parts of a drawing
 * take it, and the words. The server decides what's unlocked (GET /me/buddy `wardrobe`);
 * the app only paints.
 *
 * How it paints: the rig draws the band in the accent gold and the tee in brand orange, each
 * with one shadow tone. A look swaps those four colours while the drawing renders, so no
 * drawing is added and the app doesn't grow. Effects drawn in the same colours (the sparkle,
 * rays, confetti, burst lines, the mug) keep theirs.
 * .NET/Unity: a material colour override on the prefab, not a new prefab.
 */
import type { Buddy, BuddyChoice } from '@/api/endpoints';

export type Look = Buddy['look'];
export type BandId = Look['band'];
export type TeeId = Look['tee'];
export type WardrobeItem = Buddy['wardrobe']['bands'][number] | Buddy['wardrobe']['tees'][number];

type Paint = { name: string; main: string; shade: string };

/** The colours as the rig draws them (art/character/chibi.py COL / SHADE). */
export const ART_BAND = { main: '#FFB800', shade: '#D49A00' } as const;
export const ART_TEE = { main: '#E14705', shade: '#B33A05' } as const;

/** The usual look first. A new id on the server fails the type check here until it's painted. */
export const BANDS: Record<BandId, Paint> = {
  gold: { name: 'Gold', ...ART_BAND },
  mint: { name: 'Mint', main: '#2FBF98', shade: '#1F9577' },
  sky: { name: 'Sky', main: '#4AA8E8', shade: '#2F86C2' },
  pink: { name: 'Pink', main: '#FF6FA8', shade: '#D94C86' },
  violet: { name: 'Violet', main: '#9B7BEA', shade: '#7A5AC8' },
  white: { name: 'White', main: '#FBF7EE', shade: '#DCD3C2' },
};

/** Every tee keeps the cream logo readable (a test checks the contrast). */
export const TEES: Record<TeeId, Paint> = {
  orange: { name: 'Orange', ...ART_TEE },
  charcoal: { name: 'Charcoal', main: '#3D4148', shade: '#2A2D33' },
  navy: { name: 'Navy', main: '#26365E', shade: '#1A2544' },
  forest: { name: 'Forest', main: '#2E6B4A', shade: '#214F36' },
  plum: { name: 'Plum', main: '#6B3A6E', shade: '#4E2950' },
  teal: { name: 'Teal', main: '#11727A', shade: '#0B5459' },
};

export const USUAL: Look = { band: 'gold', tee: 'orange' };

/** Layers that are effects, not clothes: they keep their own colours under any look. */
export const EFFECT_LAYER = /^(spark|rays|flash|burst|ticks|mug|steam|wisp\d+|cf\d+)$/;

/** Layers that are the buddy himself: they take the look. (A test checks every layer drawn
 * in the band or tee colours is in one list or the other, so a new layer needs a decision.) */
export const BODY_LAYER =
  /^(head|tails|armL|armR|fore|upper|jump|knArmN|knHead|knUpper|kneelBody|nahead|napBody|naupper|newBody|oldBody|standBody)$/;

/** The colour swaps for a look; null for the usual look (draw the art as it is). A missing
 * look (an older saved copy of GET /me/buddy) is the usual one. */
export function swapFor(look: Look | undefined): Record<string, string> | null {
  if (!look) return null;
  const band = BANDS[look.band] ?? BANDS.gold;
  const tee = TEES[look.tee] ?? TEES.orange;
  const swap: Record<string, string> = {};
  if (band !== BANDS.gold) Object.assign(swap, { [ART_BAND.main]: band.main, [ART_BAND.shade]: band.shade });
  if (tee !== TEES.orange) Object.assign(swap, { [ART_TEE.main]: tee.main, [ART_TEE.shade]: tee.shade });
  return Object.keys(swap).length ? swap : null;
}

export function sameLook(a: Look, b: Look): boolean {
  return a.band === b.band && a.tee === b.tee;
}

/** His headband or her scrunchie. */
export function bandWord(who: BuddyChoice): string {
  return who === 'her' ? 'Scrunchie' : 'Headband';
}

/** "Mint headband · Navy tee"; "Usual look". */
export function lookLine(who: BuddyChoice, look: Look | undefined): string {
  if (!look || sameLook(look, USUAL)) return 'Usual look';
  return `${BANDS[look.band].name} ${bandWord(who).toLowerCase()} · ${TEES[look.tee].name} tee`;
}

/** The small tag under a colour. Never about missing out: it says how to get it, plainly. */
export function itemTag(item: WardrobeItem): string | null {
  if (item.how === 'usual') return 'Usual';
  if (item.how === 'earned') return item.unlocked ? 'Earned' : `${item.earned_at} kept weeks`;
  return item.unlocked ? null : 'Pro';
}

/** What the sheet says when the look being tried on can't be saved yet; null: it can. */
export function lockedLine(buddy: Pick<Buddy, 'wardrobe'>, look: Look): string | null {
  const band = buddy.wardrobe.bands.find((i) => i.id === look.band);
  const tee = buddy.wardrobe.tees.find((i) => i.id === look.tee);
  const locked = [band, tee].filter((i): i is WardrobeItem => !!i && !i.unlocked);
  if (!locked.length) return null;
  const earnable = locked.filter((i) => i.how === 'earned');
  if (earnable.length === locked.length) {
    const at = Math.max(...earnable.map((i) => i.earned_at ?? 0));
    return `Free at ${at} kept weeks, or with Lock In Pro.`;
  }
  return 'This look comes with Lock In Pro.';
}
