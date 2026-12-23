/**
 * A fake of src/api/store.ts for whole-app tests: a shop with these deals, where buying
 * answers with `result` (or fails with `problem`). `here` false = Expo Go, iPhone, web.
 */
import type { ProPlan } from '@/api/endpoints';
import type { Deal } from '@/features/pro/deals';

export class StoreProblem extends Error {}

const YEARLY: Deal = { plan: 'yearly', price: 'Rs 1,999', amount: 1_999_000_000, trialDays: 14, first: null };
const MONTHLY: Deal = { plan: 'monthly', price: 'Rs 299', amount: 299_000_000, trialDays: 0, first: null };
export const DEALS: Deal[] = [YEARLY, MONTHLY];
export const FOUNDING_DEALS: Deal[] = [
  { ...YEARLY, first: { price: 'Rs 999', periods: 1 } },
  { ...MONTHLY, first: { price: 'Rs 149', periods: 12 } },
];

export const store = {
  here: true,
  result: 'bought' as 'bought' | 'closed' | 'pending',
  problem: null as Error | null,
  opened: [] as [string, string][],
  bought: [] as ProPlan[],
  restored: 0,
};

export function resetStore(): void {
  Object.assign(store, { here: true, result: 'bought', problem: null, opened: [], bought: [], restored: 0 });
}

export const storeHere = () => store.here;

export async function openStore(key: string, userId: string): Promise<void> {
  store.opened.push([key, userId]);
}

export async function getDeals(founding: boolean): Promise<Deal[]> {
  return founding ? FOUNDING_DEALS : DEALS;
}

export async function buy(plan: ProPlan) {
  if (store.problem) throw store.problem;
  store.bought.push(plan);
  return store.result;
}

export async function restore(): Promise<void> {
  if (store.problem) throw store.problem;
  store.restored += 1;
}
