/** Buttons have to look like buttons (ADR 0061): edges and words that can be seen. */
import { DARK, LIGHT } from './theme';

/** WCAG contrast of two "#RRGGBB" colours, 1 to 21. */
function contrast(a: string, b: string): number {
  const light = (hex: string) => {
    const [r, g, blue] = [1, 3, 5].map((i) => {
      const c = parseInt(hex.slice(i, i + 2), 16) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    }) as [number, number, number];
    return 0.2126 * r + 0.7152 * g + 0.0722 * blue;
  };
  const [x, y] = [light(a), light(b)].sort((m, n) => n - m) as [number, number];
  return (x + 0.05) / (y + 0.05);
}

it.each([
  ['light', LIGHT],
  ['dark', DARK],
])('%s: button edges reach 3:1, their words 4.5:1', (_, p) => {
  for (const behind of [p.card, p.ground]) {
    expect(contrast(p.keyEdge, behind)).toBeGreaterThanOrEqual(3);
    expect(contrast(p.linkText, behind)).toBeGreaterThanOrEqual(4.5);
  }
  expect(contrast(p.brand, p.ground)).toBeGreaterThanOrEqual(3); // the orange button's edge
  expect(contrast(p.chipText, p.chip)).toBeGreaterThanOrEqual(4.5); // and its words
  expect(contrast(p.onButton, p.button)).toBeGreaterThanOrEqual(4.5);
  expect(contrast(p.text, p.card)).toBeGreaterThanOrEqual(4.5);
});
