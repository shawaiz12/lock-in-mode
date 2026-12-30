/** Where something is on the phone's screen right now. On its own so tests can say where
 * things are: Jest draws nothing. */
import type { LayoutRectangle } from 'react-native';

import type { SpotView } from '@/ui/stage';

export const measure = (view: SpotView) =>
  new Promise<LayoutRectangle>((resolve) => view.measureInWindow((x, y, width, height) => resolve({ x, y, width, height })));
