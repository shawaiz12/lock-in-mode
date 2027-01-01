import { type Box, bubbleTop, fits } from './place';

const ROOM = { top: 40, bottom: 740 };

test('under the thing where there’s room, else above it', () => {
  expect(bubbleTop({ top: 100, height: 80 }, 300, ROOM)).toBe(194);
  expect(bubbleTop({ top: 600, height: 80 }, 300, ROOM)).toBe(286);
});

test('no room on either side: whole on the screen, on the side with more', () => {
  // The week tile on his phone: the old guess (230) put the last button under the phone's own.
  expect(fits({ top: 345, height: 90 }, 330, ROOM)).toBe(false);
  expect(bubbleTop({ top: 345, height: 90 }, 330, ROOM)).toBe(410);
  expect(bubbleTop({ top: 365, height: 90 }, 330, ROOM)).toBe(40);
});

test('taller than the screen: from the top, so its words start where they can be read', () => {
  expect(bubbleTop({ top: 100, height: 80 }, 900, ROOM)).toBe(40);
});

test('wherever the thing is and however long the words: never off the screen', () => {
  for (let top = -50; top < 800; top += 17) {
    for (const height of [44, 90, 260, 500]) {
      for (const bubble of [180, 330, 560, 700]) {
        const box: Box = { top, height };
        const at = bubbleTop(box, bubble, ROOM);
        expect(at).toBeGreaterThanOrEqual(ROOM.top);
        expect(at + bubble).toBeLessThanOrEqual(ROOM.bottom);
        if (fits(box, bubble, ROOM)) expect(at >= top + height || at + bubble <= top).toBe(true);
      }
    }
  }
});
