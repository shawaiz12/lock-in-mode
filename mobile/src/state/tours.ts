/**
 * Which tours this phone has shown (ADR 0061). Like "Sound and feel": of the phone, not the
 * account, and read at once from its storage. "Show the tour again" in the guide clears it.
 * .NET/Unity: a PlayerPrefs flag per tutorial.
 */
import { useSyncExternalStore } from 'react';

import type { TourName } from '@/features/tour/words';
import Storage from '@/state/kv';

export const TOURS_KEY = 'lockin.tours';

let seen: ReadonlySet<string> | null = null;
const listeners = new Set<() => void>();

function current(): ReadonlySet<string> {
  if (seen === null) {
    try {
      const saved: unknown = JSON.parse(Storage.getItemSync(TOURS_KEY) ?? '[]');
      seen = new Set(Array.isArray(saved) ? saved.filter((s) => typeof s === 'string') : []);
    } catch {
      seen = new Set(); // unreadable: at worst a tour shows twice
    }
  }
  return seen;
}

function save(next: ReadonlySet<string>) {
  seen = next;
  try {
    Storage.setItemSync(TOURS_KEY, JSON.stringify([...next]));
  } catch {
    // kept in memory for now
  }
  listeners.forEach((listener) => listener());
}

export function tourSeen(name: TourName): void {
  if (!current().has(name)) save(new Set([...current(), name]));
}

/** "again": asked for, so it shows on Home for someone who isn't new any more too. */
export function showToursAgain(): void {
  save(new Set(['again']));
}

/** Tests start from what's in the (fake) storage. */
export function forgetTours(): void {
  seen = null;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** `due`: not shown yet. `asked`: they tapped "Show the tour again". */
export function useTour(name: TourName): { due: boolean; asked: boolean } {
  const all = useSyncExternalStore(subscribe, current);
  return { due: !all.has(name), asked: all.has('again') };
}
