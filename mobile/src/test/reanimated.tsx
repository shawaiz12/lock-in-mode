/**
 * A fake of react-native-reanimated for tests (jest.setup.js swaps it in). Only what the
 * buddy uses (src/ui/buddy.tsx): an animated group is a plain group drawn at the pose its
 * props work out once; the clock never ticks. `reducedMotion` lets a test turn it on.
 */
import type { ComponentType } from 'react';

export const reducedMotion = { on: false };

function createAnimatedComponent<P>(Component: ComponentType<P>): ComponentType<P & { animatedProps?: object }> {
  return function Animated({ animatedProps, ...props }: P & { animatedProps?: object }) {
    const Inner = Component as ComponentType<Record<string, unknown>>;
    return <Inner {...(props as Record<string, unknown>)} {...animatedProps} />;
  };
}

export function useSharedValue<T>(value: T): { value: T; get: () => T; set: (next: T) => void } {
  const shared = {
    value,
    get: () => shared.value,
    set: (next: T) => {
      shared.value = next;
    },
  };
  return shared;
}

export function useAnimatedProps<T>(make: () => T): T {
  return make();
}

export const useFrameCallback = jest.fn((_callback: (frame: object) => void, _active?: boolean) => ({
  setActive: (_on: boolean) => {},
  isActive: false,
  callbackId: 0,
}));

export function useReducedMotion(): boolean {
  return reducedMotion.on;
}

export default { createAnimatedComponent };
