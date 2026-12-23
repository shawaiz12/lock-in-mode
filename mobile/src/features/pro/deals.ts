/**
 * What the store really offers this person, and the words for it (ADR 0054). Pure, tested
 * without a phone or a store.
 *
 * In Google Play, each plan has its normal price plus "offers" on top. The store decides who
 * may see the free trial (once per Google account). The founding members' offers are visible
 * to everybody, marked with the tag "founding": showing them only to founding members is our
 * job, and our server says who they are.
 *
 * Every price on the screen comes from the store, in the person's own currency, and only
 * what the store will really charge is shown: no offer, no promise.
 */
import type { ProPlan } from '@/api/endpoints';

export const FOUNDING_TAG = 'founding';

/** The parts of RevenueCat's SubscriptionOption that we read. */
export type StoreOption = {
  id: string;
  tags: string[];
  isBasePlan: boolean;
  isPrepaid: boolean;
  freePhase: StorePhase | null;
  introPhase: StorePhase | null;
  fullPricePhase: StorePhase | null;
};
type StorePhase = {
  billingPeriod: { unit: string; value: number };
  billingCycleCount: number | null;
  price: { formatted: string; amountMicros: number };
};

export type Deal = {
  plan: ProPlan;
  /** The normal price for a year or a month, as the store writes it: "Rs 1,999.00". */
  price: string;
  /** The same as a number (millionths), only to work out "Save 49%". */
  amount: number;
  trialDays: number;
  /** A lower price first (founding members): "Rs 999.50" for `periods` years or months. */
  first: { price: string; periods: number } | null;
};

const DAYS: Record<string, number> = { DAY: 1, WEEK: 7, MONTH: 30, YEAR: 365 };

function days(phase: StorePhase | null): number {
  if (!phase) return 0;
  return (DAYS[phase.billingPeriod.unit] ?? 0) * phase.billingPeriod.value * (phase.billingCycleCount ?? 1);
}

/** The one offer to sell: founding members get theirs, everyone else the trial if the store
 * still gives them one, else the normal price. Null: the store has nothing we can sell. */
export function pickOption<T extends StoreOption>(options: T[], founding: boolean): T | null {
  const usable = options.filter((o) => !o.isPrepaid && o.fullPricePhase !== null);
  const isFounding = (o: T) => o.tags.includes(FOUNDING_TAG);
  const normal = usable.filter((o) => !isFounding(o));
  const trial = normal.find((o) => o.freePhase !== null && o.introPhase === null);
  if (founding) {
    const theirs = usable.filter((o) => isFounding(o) && o.introPhase !== null);
    // The store lists the normal trial only for someone who can still have one. The founding
    // offers are always listed, so this is how we know which of the two to show.
    const withTrial = theirs.find((o) => o.freePhase !== null);
    const without = theirs.find((o) => o.freePhase === null);
    const best = trial ? (withTrial ?? without) : without;
    if (best) return best;
  }
  return trial ?? normal.find((o) => o.isBasePlan) ?? null;
}

/** "Rs 1,999" never breaks into "Rs" and "1,999" at the end of a line. */
const unbroken = (price: string) => price.replace(/ /g, '\u00a0');

export function dealFrom(plan: ProPlan, option: StoreOption): Deal | null {
  const full = option.fullPricePhase;
  if (!full) return null;
  return {
    plan,
    price: unbroken(full.price.formatted),
    amount: full.price.amountMicros,
    trialDays: days(option.freePhase),
    first: option.introPhase
      ? { price: unbroken(option.introPhase.price.formatted), periods: option.introPhase.billingCycleCount ?? 1 }
      : null,
  };
}

const every = (plan: ProPlan) => (plan === 'yearly' ? 'a year' : 'a month');

/** "Rs 1,999 a year" · "Rs 999 the first year, then Rs 1,999 a year" ·
 * "Rs 149 a month for 12 months, then Rs 299 a month". */
export function dealPrice(deal: Deal): string {
  const normal = `${deal.price} ${every(deal.plan)}`;
  if (!deal.first) return normal;
  const { price, periods } = deal.first;
  const now =
    deal.plan === 'yearly'
      ? `${price} the first ${periods === 1 ? 'year' : `${periods} years`}`
      : periods === 1
        ? `${price} the first month`
        : `${price} a month for ${periods} months`;
  return `${now}, then ${normal}`;
}

/** "Save 49%": a normal year against 12 normal months, rounded DOWN. */
export function dealSave(deals: Deal[]): string | null {
  const yearly = deals.find((d) => d.plan === 'yearly');
  const monthly = deals.find((d) => d.plan === 'monthly');
  if (!yearly || !monthly || monthly.amount <= 0) return null;
  const save = Math.floor((1 - yearly.amount / (monthly.amount * 12)) * 100);
  return save > 0 ? `Save ${save}%` : null;
}

/** The reminder comes this many days before the first charge. */
export const REMIND_DAYS_BEFORE = 2;

/** What happens and when, before anyone taps Buy. */
export function dealSteps(deal: Deal): [string, string][] {
  const last = deal.trialDays;
  if (last <= 0) {
    return [
      ['Today', `Pro unlocks. ${dealPrice(deal)}.`],
      [
        'Any time',
        `Cancel in Google Play. Pro runs to the end of the ${deal.plan === 'yearly' ? 'year' : 'month'} you paid for.`,
      ],
    ];
  }
  return [
    ['Today', `Pro unlocks, free for ${last} days.`],
    ...(last > REMIND_DAYS_BEFORE
      ? ([[`Day ${last - REMIND_DAYS_BEFORE}`, 'We remind you, so the charge is never a surprise.']] as [string, string][])
      : []),
    [`Day ${last}`, `Your plan starts: ${dealPrice(deal)}.`],
    ['Before then', `Cancel any time before day ${last} and pay nothing.`],
  ];
}

export function buyButton(deal: Deal): { title: string; detail: string } {
  return deal.trialDays > 0
    ? { title: `Lock In: ${deal.trialDays} days free`, detail: deal.first ? dealPrice(deal) : `Then ${dealPrice(deal)}` }
    : { title: `Lock In: get Pro ${deal.plan}`, detail: dealPrice(deal) };
}

export const RENEWS_LINE =
  'Google Play takes the payment. It renews by itself until you cancel: Settings, then Manage subscription.';
