/**
 * The wardrobe's paint and words (ADR 0045): the usual look is the rig's own colours, every
 * tee keeps the cream logo readable, every band stands apart from the skin in greyscale
 * (bible §3.1), every drawn layer is either the buddy (takes the look) or an effect (keeps
 * its colours), and the words never talk about missing out.
 */
import { ART } from './art';
import {
  ART_BAND,
  ART_TEE,
  BANDS,
  BODY_LAYER,
  EFFECT_LAYER,
  itemTag,
  lockedLine,
  lookLine,
  swapFor,
  TEES,
  USUAL,
} from './look';
import type { ArtNode } from './types';
import { wardrobe } from '@/test/fixtures';

const LOGO = '#FFF1D6'; // the tee's logo and trim (chibi.py COL["trim"])
const SKIN = '#E2AE85';

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

test('the usual look is exactly how the rig draws him, so it swaps nothing', () => {
  expect(BANDS.gold).toMatchObject(ART_BAND);
  expect(TEES.orange).toMatchObject(ART_TEE);
  expect(swapFor(USUAL)).toBeNull();
  expect(swapFor(undefined)).toBeNull(); // an older saved copy without `look`
});

test('a look swaps only its own colours, main and shade', () => {
  expect(swapFor({ band: 'mint', tee: 'orange' })).toEqual({
    [ART_BAND.main]: BANDS.mint.main,
    [ART_BAND.shade]: BANDS.mint.shade,
  });
  expect(swapFor({ band: 'gold', tee: 'navy' })).toEqual({
    [ART_TEE.main]: TEES.navy.main,
    [ART_TEE.shade]: TEES.navy.shade,
  });
});

test('every tee keeps the cream logo readable', () => {
  for (const [id, tee] of Object.entries(TEES)) {
    expect({ id, readable: contrast(tee.main, LOGO) >= 3 }).toEqual({ id, readable: true });
  }
});

test('every band stands apart from the skin in greyscale, and no two colours repeat', () => {
  for (const [id, band] of Object.entries(BANDS)) {
    const apart = Math.abs(luminance(band.main) - luminance(SKIN)) >= 0.05 || contrast(band.main, SKIN) >= 1.3;
    expect({ id, apart }).toEqual({ id, apart: true });
  }
  const all = [...Object.values(BANDS), ...Object.values(TEES)].map((p) => p.main);
  expect(new Set(all).size).toBe(all.length);
});

test('every layer drawn in the band or tee colours is the buddy or an effect, never both', () => {
  const swapped = new Set<string>([ART_BAND.main, ART_BAND.shade, ART_TEE.main, ART_TEE.shade]);
  const found = new Set<string>();
  const walk = (node: ArtNode, layer: string | null) => {
    const props = node[1];
    const here = typeof props.layer === 'string' ? props.layer : layer;
    for (const key of ['fill', 'stroke']) {
      const colour = props[key];
      if (typeof colour === 'string' && swapped.has(colour.toUpperCase()) && here) found.add(here);
    }
    node[2]?.forEach((child) => walk(child, here));
  };
  for (const load of Object.values(ART)) load().tree.forEach((node) => walk(node, null));
  expect(found.size).toBeGreaterThan(10);
  const unsorted = [...found].filter((l) => EFFECT_LAYER.test(l) === BODY_LAYER.test(l));
  expect(unsorted).toEqual([]);
});

test('tags say how to get a colour, plainly', () => {
  const free = wardrobe(0);
  const tags = [...free.bands, ...free.tees].map(itemTag);
  expect(tags).toEqual(['Usual', '4 kept weeks', 'Pro', 'Pro', 'Pro', 'Pro', 'Usual', '12 kept weeks', 'Pro', 'Pro', 'Pro', 'Pro']);
  expect(itemTag(wardrobe(4).bands[1]!)).toBe('Earned');
  expect(itemTag(wardrobe(0, true).bands[2]!)).toBeNull();
});

test('what a locked try-on says: free later, or Pro; nothing when it can be worn', () => {
  expect(lockedLine({ wardrobe: wardrobe(0) }, { band: 'mint', tee: 'orange' })).toBe(
    'Free at 4 kept weeks, or with Lock In Pro.',
  );
  expect(lockedLine({ wardrobe: wardrobe(0) }, { band: 'mint', tee: 'charcoal' })).toBe(
    'Free at 12 kept weeks, or with Lock In Pro.',
  );
  expect(lockedLine({ wardrobe: wardrobe(0) }, { band: 'sky', tee: 'orange' })).toBe(
    'This look comes with Lock In Pro.',
  );
  expect(lockedLine({ wardrobe: wardrobe(4) }, { band: 'mint', tee: 'orange' })).toBeNull();
  expect(lockedLine({ wardrobe: wardrobe(0, true) }, { band: 'white', tee: 'plum' })).toBeNull();
});

test('no missing-out, loss or countdown words anywhere in the wardrobe', () => {
  const words = [
    lockedLine({ wardrobe: wardrobe(0) }, { band: 'mint', tee: 'orange' }),
    lockedLine({ wardrobe: wardrobe(0) }, { band: 'sky', tee: 'orange' }),
    ...[...wardrobe(0).bands, ...wardrobe(0).tees].map(itemTag),
    lookLine('her', { band: 'mint', tee: 'navy' }),
  ].join(' ');
  expect(words).not.toMatch(/miss|lose|lost|only|hurry|left|last chance|don.t/i);
  expect(lookLine('her', { band: 'mint', tee: 'navy' })).toBe('Mint scrunchie · Navy tee');
  expect(lookLine('him', USUAL)).toBe('Usual look');
});
