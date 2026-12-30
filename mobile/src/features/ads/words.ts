/** Words around ads (ADR 0062). Pure, tested without screens. No pity ("ads keep us alive"),
 * no pressure: what it is, what they get, how to have none. */
import type { Watched } from '@/api/ads';

export const AD_TAG = 'Ad';

export const VIDEO = {
  button: 'Watch an ad: change this one too',
  busy: 'Getting the video…',
  /** Under the button: what they give, what they get. */
  line: (left: number) => `One short video opens this workout for changes. ${left} left this month.`,
  retry: 'Try again',
} as const;

/** After a video that didn't open the workout. */
export function videoProblem(how: Watched): string | null {
  if (how === 'none') return 'There’s no video to show right now. Try again later.';
  return how === 'closed' ? 'The video has to play to the end. You can try again.' : null;
}

/** On the Pro screen, only while free accounts really get ads. */
export const NO_ADS = { title: 'No ads', line: 'Not one, anywhere in the app.', ready: true } as const;

export const SETTINGS = {
  personal: 'Personalized ads',
  form: 'Ad privacy choices',
  line: 'Google shows the ads in the free app. It never gets your training, your goal or your answers. Personalized ads use what Google already knows about you.',
} as const;
