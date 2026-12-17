/**
 * Words for focus blocks (ADR 0046). Pure, tested without screens.
 *
 * Plain and honest: a focus adds sets to one area for a whole block, never instead of the
 * rest. Numbers come from the server, worked out from THEIR plan ("+6 sets a week"), so a
 * focus that doesn't fit says so instead of promising sets that won't come. No missing-out
 * words for free users: the Pro tag and one plain line.
 */
import type { Focus, FocusPicker } from '@/api/endpoints';
import { GROUP_NAMES } from '@/features/muscles/words';

type Choice = FocusPicker['choices'][number];

export const FOCUS_NAMES: Record<Focus, string> = {
  arms: 'Arms',
  shoulders: 'Shoulders',
  chest: 'Chest',
  back: 'Back',
  glutes: 'Glutes',
  legs: 'Legs',
};

export const FOCUS_INTRO =
  'Same plan, plus extra sets for one area. Every muscle is still trained, and the sets stay inside a safe weekly amount for your level.';

export const NEXT_BLOCK_LINE = 'A focus starts with your next block. This block keeps its sets.';

export const BALANCED_HINT = 'Every muscle the same, as now';

export const LOCKED_LINE = 'Focus blocks are part of Lock In Pro. You can look at every choice for free.';

export const NO_ROOM_LINE = 'No room in your plan right now';

export function focusName(focus: Focus | null | undefined): string {
  return focus ? FOCUS_NAMES[focus] : 'Balanced';
}

/** "Biceps and triceps". */
export function musclesLine(choice: Pick<Choice, 'muscles'>): string {
  const names = choice.muscles.map((m, i) => (i === 0 ? GROUP_NAMES[m] : GROUP_NAMES[m].toLowerCase()));
  return names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : (names[0] ?? '');
}

/** The hint under a choice: "+6 sets a week · Biceps and triceps", and "· Pro" when free. */
export function choiceHint(choice: Choice, pro: boolean): string {
  const sets = choice.extra_sets === 1 ? '+1 set a week' : `+${choice.extra_sets} sets a week`;
  return `${sets} · ${musclesLine(choice)}${pro ? '' : ' · Pro'}`;
}

/** Settings' row value: the focus the next blocks get. Without Pro, blocks are balanced. */
export function settingsValue(picker: Pick<FocusPicker, 'focus' | 'pro'> | undefined): string | undefined {
  if (!picker) return undefined;
  return picker.pro ? focusName(picker.focus) : 'Balanced';
}

/** Home's plan label: "block 2 · 5 weeks · Arms focus". */
export function planFocusLine(focus: Focus | null | undefined): string {
  return focus ? ` · ${FOCUS_NAMES[focus]} focus` : '';
}

/** The block-complete link: "Block 3’s focus: Arms ›" or "Pick a focus for block 3 ›". */
export function nextBlockLink(nextBlock: number, picker: Pick<FocusPicker, 'focus' | 'pro'> | undefined): string {
  if (picker?.pro && picker.focus) return `Block ${nextBlock}’s focus: ${FOCUS_NAMES[picker.focus]} ›`;
  return `Pick a focus for block ${nextBlock} ›`;
}

/** The button under the choices: what tapping it does. */
export function saveTitle(nextBlock: number | null): string {
  return nextBlock ? `Use it for block ${nextBlock}` : 'Use it for my next block';
}
