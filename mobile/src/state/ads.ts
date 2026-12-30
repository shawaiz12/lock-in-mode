/**
 * Ads for free accounts (ADR 0062): which ones may show here, and when.
 *
 * The server hands out the ad units (none with Pro, none while ads are switched off), and
 * src/api/ads.ts talks to Google. The places:
 *   - full screen: after a finished workout, on the way Home, at most once a day;
 *   - a card: Your progress and Your workouts;
 *   - a video: only when they tap it, to change one more workout (ui/change-gate.tsx).
 * Never while they train, never before "Lock In", never over what they tapped next.
 *
 * "Personalized ads" is a setting of THIS phone, like the beep (state/feel.ts).
 */
import { useQuery } from '@tanstack/react-query';
import { useEffect, useSyncExternalStore } from 'react';

import { adsHere, dropPrepared, prepareFullScreen, showFullScreen, startAds } from '@/api/ads';
import { type Ads, getAds } from '@/api/endpoints';
import { localDay } from '@/features/customize/words';
import Storage from '@/state/kv';
import { keys } from '@/state/startup';

export const ADS_KEY = 'lockin.ads';
type Saved = { personal: boolean; lastFull: string | null };

let current: Saved | null = null;
const listeners = new Set<() => void>();

function read(): Saved {
  if (current === null) {
    current = { personal: true, lastFull: null };
    try {
      const saved = JSON.parse(Storage.getItemSync(ADS_KEY) ?? '{}') as Partial<Saved>;
      current = {
        personal: saved.personal !== false,
        lastFull: typeof saved.lastFull === 'string' ? saved.lastFull : null,
      };
    } catch {
      // Unreadable: maybe they had said no. Ask for the plain ads until they say yes.
      current.personal = false;
    }
  }
  return current;
}

function save(change: Partial<Saved>): void {
  current = { ...read(), ...change };
  try {
    Storage.setItemSync(ADS_KEY, JSON.stringify(current));
  } catch {
    // kept in memory for now
  }
  listeners.forEach((listener) => listener());
}

/** Tests start from what's in the (fake) storage. */
export function forgetAds(): void {
  current = null;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function usePersonalAds(): boolean {
  return useSyncExternalStore(subscribe, read).personal;
}

export function setPersonalAds(on: boolean): void {
  save({ personal: on });
  dropPrepared();
}

const NONE: Ads = { running: false, units: null };

/** What the server says, in an app that can show ads at all. */
export function useAds(): Ads {
  return useQuery({ queryKey: keys.ads, queryFn: getAds, enabled: adsHere() }).data ?? NONE;
}

/** Home: get Google's consent form (where there is one) out of the way here, not at the end
 * of a workout. */
export function useAdStart(): void {
  const on = useAds().units !== null;
  useEffect(() => {
    if (on) void startAds();
  }, [on]);
}

/** The one after a workout. `ending`: they're on its last screens, so load it now. */
export function useAfterWorkoutAd(ending: boolean): () => void {
  const unit = useAds().units?.full_screen ?? null;
  const personal = usePersonalAds();
  useEffect(() => {
    if (ending && unit && read().lastFull !== localDay(new Date())) void prepareFullScreen(unit, personal);
  }, [ending, unit, personal]);

  // Nothing was loaded if today's has been: then this shows nothing.
  return () => {
    void showFullScreen().then((shown) => {
      if (shown) save({ lastFull: localDay(new Date()) });
    });
  };
}
