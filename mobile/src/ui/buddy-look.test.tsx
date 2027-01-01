/**
 * The buddy wears his look (ADR 0045): the band and tee colours change on him, while the
 * effects drawn in the same colours (the sparkle, the level-up rays) keep theirs.
 */
import { render, screen } from '@testing-library/react-native';

import { ART } from '@/features/buddy/art';
import { ART_BAND, BANDS, EFFECT_LAYER, TEES } from '@/features/buddy/look';
import type { Part } from '@/features/buddy/types';
import { eachNode } from '@/test/art';
import { BuddyFigure } from '@/ui/buddy';

/** Shapes drawn in `colour` (react-native-svg passes colours on as ARGB numbers). */
function painted(colour: string): number {
  const argb = (0xff000000 | parseInt(colour.slice(1), 16)) >>> 0;
  const json = JSON.stringify(screen.toJSON());
  return json.split(`"payload":${argb}}`).length - 1 + json.split(`"payload":${argb | 0}}`).length - 1;
}

/** How many shapes the drawing paints `colour` inside effect layers. */
function inEffects(name: string, colour: string): number {
  let count = 0;
  eachNode(ART[name]!().parts, ([, props], layers) => {
    if (layers.some((l) => EFFECT_LAYER.test(l)) && (props.fill === colour || props.stroke === colour)) count += 1;
  });
  return count;
}

test.each(['her-athletic-ready', 'her-athletic-level'])(
  '%s: the band takes the new colour; the sparkle and rays stay gold',
  async (name) => {
    const effectsGold = inEffects(name, ART_BAND.main);
    expect(effectsGold).toBeGreaterThan(0);
    await render(<BuddyFigure art={name} width={100} look={{ band: 'pink', tee: 'orange' }} />);
    expect(painted(BANDS.pink.main)).toBeGreaterThan(0);
    expect(painted(ART_BAND.main)).toBe(effectsGold);
  },
);

test('the usual look draws the art exactly as exported', async () => {
  await render(<BuddyFigure art="him-buff-ready" width={100} />);
  const usual = painted(TEES.orange.main);
  await render(<BuddyFigure art="him-buff-ready" width={100} look={{ band: 'gold', tee: 'navy' }} />);
  expect(usual).toBeGreaterThan(0);
  expect(painted(TEES.navy.main)).toBeGreaterThan(0);
  expect(painted(TEES.orange.main)).toBeLessThan(usual);
});

test('on dark screens: a cream border round the ink outline, and nothing else drawn twice', async () => {
  const pictures = () => JSON.stringify(screen.toJSON()).split('"type":"RNSVGSvgView').length - 1;
  const drawn = (parts: Part[], outline: boolean): number =>
    parts.reduce((n, p) => n + ('draw' in p ? Number(!outline || p.outline === true) : drawn(p.parts, outline)), 0);
  const { parts } = ART['him-slim-ready']!();
  await render(<BuddyFigure art="him-slim-ready" width={100} />);
  expect(pictures()).toBe(drawn(parts, false));
  await render(<BuddyFigure art="him-slim-ready" width={100} sticker />);
  expect(drawn(parts, true)).toBeGreaterThan(3);
  expect(pictures()).toBe(drawn(parts, false) + drawn(parts, true));
});
