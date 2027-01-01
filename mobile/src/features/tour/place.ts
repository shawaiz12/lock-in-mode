/** Where the tour's bubble goes (ADR 0064): under the thing in the light, or above it, and
 * always whole on the screen. Pure. All in phone units, from the top of the screen. */

/** Between the thing in the light and the bubble. */
const GAP = 14;

export type Box = { top: number; height: number };
/** What's free: below the clock and above the phone's own buttons. */
export type Room = { top: number; bottom: number };

const under = (box: Box, room: Room) => Math.max(box.top + box.height + GAP, room.top);
const above = (box: Box, bubble: number, room: Room) => Math.min(box.top - GAP, room.bottom) - bubble;

export function fits(box: Box, bubble: number, room: Room): boolean {
  return under(box, room) + bubble <= room.bottom || above(box, bubble, room) >= room.top;
}

/** The bubble's top edge. Where neither side has the room, it covers part of the thing
 * rather than leave the screen: its buttons are the only way on. */
export function bubbleTop(box: Box, bubble: number, room: Room): number {
  if (under(box, room) + bubble <= room.bottom) return under(box, room);
  if (above(box, bubble, room) >= room.top) return above(box, bubble, room);
  const more = room.bottom - (box.top + box.height) >= box.top - room.top ? room.bottom - bubble : room.top;
  return Math.max(room.top, more);
}
