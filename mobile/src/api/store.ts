/**
 * Google Play's checkout, through RevenueCat (ADR 0054). The ONLY file that knows the
 * library, like google.tsx for signing in.
 *
 * It needs native code that Expo Go, the iPhone (later) and the web don't have: there,
 * `storeHere()` is false and nothing is for sale.
 *
 * Buying here never makes anyone Pro by itself. The app says "I bought something" and OUR
 * server asks RevenueCat what's true (services/store.py). RevenueCat knows the person only
 * by our random account number, and only once they open the Pro screen while buying is open.
 * .NET: an IStore interface with one Android implementation.
 */
import { isRunningInExpoGo } from 'expo';
import { NativeModules, Platform } from 'react-native';

import type { ProPlan } from '@/api/endpoints';
import { type Deal, dealFrom, pickOption } from '@/features/pro/deals';

type Library = typeof import('react-native-purchases');
type Purchases = Library['default'];
type StorePackage = Parameters<Purchases['purchasePackage']>[0];
type Option = Parameters<Purchases['purchaseSubscriptionOption']>[0];

/** The store couldn't do it, with words for the person. Not used when they closed it. */
export class StoreProblem extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'StoreProblem';
  }
}

/** `closed`: they changed their mind. `pending`: paid in cash or waiting for the bank. */
export type Bought = 'bought' | 'closed' | 'pending';

let library: Library | null | undefined;
let openFor: string | null = null;
const forSale = new Map<ProPlan, { pack: StorePackage; option: Option | null }>();

function load(): Library | null {
  if (library === undefined) {
    library = null;
    if (Platform.OS === 'android' && !isRunningInExpoGo() && NativeModules.RNPurchases) {
      try {
        // Not an `import`: loaded only in an app that has its native half.
        // eslint-disable-next-line @typescript-eslint/no-require-imports
        library = require('react-native-purchases') as Library;
      } catch {
        // An app built before the library was added: nothing for sale until it's updated.
      }
    }
  }
  return library;
}

export function storeHere(): boolean {
  return load() !== null;
}

function shop(): Library {
  const found = load();
  if (!found) throw new StoreProblem('Buying isn’t in this version of the app.');
  return found;
}

/** Tell the store who is here. Safe to call again; another account switches it over. */
export async function openStore(key: string, userId: string): Promise<void> {
  const { default: store } = shop();
  if (openFor === userId) return;
  try {
    if (openFor === null) store.configure({ apiKey: key, appUserID: userId });
    else await store.logIn(userId);
  } catch (error) {
    throw new StoreProblem(wordsFor(error));
  }
  openFor = userId;
  forSale.clear();
}

/** What this person can buy now, yearly first, in their own currency. */
export async function getDeals(founding: boolean): Promise<Deal[]> {
  const { default: store } = shop();
  let current;
  try {
    current = (await store.getOfferings()).current;
  } catch (error) {
    throw new StoreProblem(wordsFor(error));
  }
  forSale.clear();
  const deals: Deal[] = [];
  for (const [plan, pack] of [
    ['yearly', current?.annual],
    ['monthly', current?.monthly],
  ] as const) {
    if (!pack) continue;
    const { subscriptionOptions: options, priceString, price } = pack.product;
    const option = options?.length ? pickOption(options, founding) : null;
    if (options?.length && !option) continue;
    const deal = option
      ? dealFrom(plan, option)
      : // RevenueCat's Test Store has plain products, without Google's offers.
        { plan, price: priceString, amount: Math.round(price * 1_000_000), trialDays: 0, first: null };
    if (!deal) continue;
    forSale.set(plan, { pack, option });
    deals.push(deal);
  }
  if (deals.length === 0) throw new StoreProblem('Google Play has nothing to show right now. Try again later.');
  return deals;
}

/** Google's own payment sheet for the deal that was on the screen. */
export async function buy(plan: ProPlan): Promise<Bought> {
  const { default: store } = shop();
  const chosen = forSale.get(plan);
  if (!chosen) throw new StoreProblem('That plan isn’t ready yet. Try again in a moment.');
  try {
    // The exact offer whose price they saw, never one the library picks for us.
    if (chosen.option) await store.purchaseSubscriptionOption(chosen.option);
    else await store.purchasePackage(chosen.pack);
    return 'bought';
  } catch (error) {
    if (codeOf(error) === CODES.cancelled) return 'closed';
    if (codeOf(error) === CODES.pending) return 'pending';
    // Bought already (another phone, or the app closed halfway): our server will know.
    if (codeOf(error) === CODES.alreadyBought) return restore().then(() => 'bought' as const);
    throw new StoreProblem(wordsFor(error));
  }
}

/** Bring what this Google account bought to the Lock In Mode account that's open here. */
export async function restore(): Promise<void> {
  try {
    await shop().default.restorePurchases();
  } catch (error) {
    throw error instanceof StoreProblem ? error : new StoreProblem(wordsFor(error));
  }
}

// RevenueCat's numbers (PURCHASES_ERROR_CODE). Written out, so this file can be read (and
// tested) without the library.
const CODES = {
  cancelled: '1',
  store: '2',
  notAllowed: '3',
  notForSale: '5',
  alreadyBought: '6',
  network: '10',
  busy: '15',
  pending: '20',
  offline: '35',
} as const;

function codeOf(error: unknown): string | null {
  const code = (error as { code?: unknown } | null)?.code;
  return code === undefined || code === null ? null : String(code);
}

function wordsFor(error: unknown): string {
  switch (codeOf(error)) {
    case CODES.network:
    case CODES.offline:
      return 'Can’t reach Google Play. Check your connection and try again.';
    case CODES.notAllowed:
      return 'This phone or Google account isn’t allowed to buy. Check the Play Store’s settings.';
    case CODES.notForSale:
      return 'Google Play doesn’t sell this here yet.';
    case CODES.busy:
      return 'A purchase is already open. Finish it, or wait a moment.';
    case CODES.store:
      return 'Google Play had a problem. Try again in a moment.';
    default:
      return 'That didn’t work. If Google Play says you paid, tap “Restore purchases”.';
  }
}
