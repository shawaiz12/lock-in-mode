/**
 * The web app's browser-only parts (ADR 0042):
 *
 * - the offline worker (/app/sw.js): keeps the app's files so it opens with no signal,
 *   like the phone app does (ADR 0033); the API is never cached by it;
 * - Android Chrome's install prompt, kept until the person taps "Install the app";
 * - where it runs, for the iPhone Home Screen ask (features/web/install.ts).
 */
import { useEffect, useState } from 'react';

import { type HomeScreenAsk, homeScreenAsk } from '@/features/web/install';

type InstallPrompt = Event & { prompt(): Promise<void>; userChoice: Promise<{ outcome: string }> };

let waiting: InstallPrompt | null = null;
const listeners = new Set<() => void>();

export function startWebApp(): void {
  if (typeof window === 'undefined') return;
  if ('serviceWorker' in navigator) {
    const register = () => {
      navigator.serviceWorker.register('/app/sw.js', { scope: '/app/' }).catch(() => {
        // No offline worker (private mode, old browser): the app still works online.
      });
    };
    // This code arrives in a chunk loaded after the page: "load" has usually fired already,
    // and waiting for it would wait forever.
    if (document.readyState === 'complete') register();
    else window.addEventListener('load', register, { once: true });
  }
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault(); // shown from our own button instead of Chrome's mini bar
    waiting = event as InstallPrompt;
    for (const listener of listeners) listener();
  });
  window.addEventListener('appinstalled', () => {
    waiting = null;
    for (const listener of listeners) listener();
  });
}

export function homeScreenAskHere(): HomeScreenAsk {
  if (typeof window === 'undefined') return 'none';
  const nav = window.navigator as Navigator & { standalone?: boolean };
  return homeScreenAsk({
    userAgent: nav.userAgent,
    standalone: nav.standalone,
    displayStandalone: window.matchMedia?.('(display-mode: standalone)').matches ?? false,
    maxTouchPoints: nav.maxTouchPoints ?? 0,
  });
}

export function useInstallPrompt(): { available: boolean; install: () => Promise<boolean> } {
  const [available, setAvailable] = useState(waiting !== null);
  useEffect(() => {
    const update = () => setAvailable(waiting !== null);
    listeners.add(update);
    update();
    return () => {
      listeners.delete(update);
    };
  }, []);
  return {
    available,
    install: async () => {
      const prompt = waiting;
      if (!prompt) return false;
      await prompt.prompt();
      const { outcome } = await prompt.userChoice;
      waiting = null;
      setAvailable(false);
      return outcome === 'accepted';
    },
  };
}
