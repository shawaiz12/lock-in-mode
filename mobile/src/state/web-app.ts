/**
 * The web app's browser-only parts (ADR 0042). On phones there's nothing to do: these are
 * no-ops, and state/web-app.web.ts has the real ones (Metro picks it for browsers).
 */
import type { HomeScreenAsk } from '@/features/web/install';

/** Registers the offline worker (sw.js). */
export function startWebApp(): void {}

/** iPhone in a browser: ask for the Home Screen first. Phones: never. */
export function homeScreenAskHere(): HomeScreenAsk {
  return 'none';
}

/** Android Chrome's "Install app" prompt, once the browser offers it. */
export function useInstallPrompt(): { available: boolean; install: () => Promise<boolean> } {
  return { available: false, install: async () => false };
}
