/** The web app sells nothing (ADR 0054): Pro is bought in the Android app and works here too. */
import type { ProPlan } from '@/api/endpoints';
import type { Deal } from '@/features/pro/deals';

export class StoreProblem extends Error {}
export type Bought = 'bought' | 'closed' | 'pending';

const NOT_HERE = 'Pro is sold in the Android app.';

export function storeHere(): boolean {
  return false;
}

export async function openStore(_key: string, _userId: string): Promise<void> {
  throw new StoreProblem(NOT_HERE);
}

export async function getDeals(_founding: boolean): Promise<Deal[]> {
  throw new StoreProblem(NOT_HERE);
}

export async function buy(_plan: ProPlan): Promise<Bought> {
  throw new StoreProblem(NOT_HERE);
}

export async function restore(): Promise<void> {
  throw new StoreProblem(NOT_HERE);
}
