import { buyButton, type Deal, dealFrom, dealPrice, dealSave, dealSteps, pickOption, type StoreOption } from './deals';

const phase = (formatted: string, unit = 'YEAR', cycles: number | null = null, value = 1) => ({
  billingPeriod: { unit, value },
  billingCycleCount: cycles,
  price: { formatted, amountMicros: 1_000_000 },
});
const option = (id: string, rest: Partial<StoreOption> = {}): StoreOption => ({
  id,
  tags: [],
  isBasePlan: false,
  isPrepaid: false,
  freePhase: null,
  introPhase: null,
  fullPricePhase: phase('Rs 1,999'),
  ...rest,
});

const FREE_14 = phase('Free', 'DAY', 1, 14);
const HALF = phase('Rs 999', 'YEAR', 1);
const base = option('yearly', { isBasePlan: true });
const trial = option('yearly:trial', { freePhase: FREE_14 });
const foundingTrial = option('yearly:founding-trial', { tags: ['founding', 'rc-ignore-offer'], freePhase: FREE_14, introPhase: HALF });
const founding = option('yearly:founding', { tags: ['founding', 'rc-ignore-offer'], introPhase: HALF });

describe('which offer is sold', () => {
  const all = [foundingTrial, founding, base, trial];
  it.each([
    ['everyone: the free trial', all, false, trial],
    ['trial used up: the normal price', [foundingTrial, founding, base], false, base],
    ['founding member: trial, then half price', all, true, foundingTrial],
    ['founding member who had the trial: half price now', [foundingTrial, founding, base], true, founding],
    ['founding member, only one founding offer set up', [founding, base, trial], true, founding],
    ['founding member, none set up: what everyone gets', [base, trial], true, trial],
    ['founding trial must not be given twice', [foundingTrial, base], true, base],
    ['a founding offer is never everyone’s, whatever it holds', [option('f', { tags: ['founding'], freePhase: FREE_14 }), base], false, base],
    ['nothing to sell', [], true, null],
    ['prepaid plans aren’t ours', [option('p', { isBasePlan: true, isPrepaid: true })], false, null],
  ] as const)('%s', (_, options, isFounding, expected) => {
    expect(pickOption([...options], isFounding)).toBe(expected);
  });
});

it('reads the store’s own words and lengths', () => {
  expect(dealFrom('yearly', foundingTrial)).toEqual({
    plan: 'yearly',
    price: 'Rs\u00a01,999',
    amount: 1_000_000,
    trialDays: 14,
    first: { price: 'Rs\u00a0999', periods: 1 },
  });
  expect(dealFrom('yearly', { ...trial, freePhase: phase('Free', 'WEEK', 1, 2) })?.trialDays).toBe(14);
  expect(dealFrom('yearly', { ...base, fullPricePhase: null })).toBeNull();
});

const yearly: Deal = { plan: 'yearly', price: 'Rs 1,999', amount: 1999, trialDays: 14, first: null };
const monthly: Deal = { plan: 'monthly', price: 'Rs 299', amount: 299, trialDays: 0, first: null };
const half: Deal = { ...yearly, first: { price: 'Rs 999', periods: 1 } };

it('says every price they will pay, in order', () => {
  expect(dealPrice(yearly)).toBe('Rs 1,999 a year');
  expect(dealPrice(half)).toBe('Rs 999 the first year, then Rs 1,999 a year');
  expect(dealPrice({ ...monthly, first: { price: 'Rs 149', periods: 12 } })).toBe(
    'Rs 149 a month for 12 months, then Rs 299 a month',
  );
});

it('saves are rounded down, and never invented', () => {
  expect(dealSave([yearly, monthly])).toBe('Save 44%');
  expect(dealSave([yearly])).toBeNull();
  expect(dealSave([{ ...yearly, amount: 9999 }, monthly])).toBeNull();
});

it('a trial: today, the reminder, the first charge, how to pay nothing', () => {
  expect(dealSteps(half)).toEqual([
    ['Today', 'Pro unlocks, free for 14 days.'],
    ['Day 12', 'We remind you, so the charge is never a surprise.'],
    ['Day 14', 'Your plan starts: Rs 999 the first year, then Rs 1,999 a year.'],
    ['Before then', 'Cancel any time before day 14 and pay nothing.'],
  ]);
  expect(dealSteps(monthly)[0]).toEqual(['Today', 'Pro unlocks. Rs 299 a month.']);
  expect(dealSteps({ ...yearly, trialDays: 2 }).map(([when]) => when)).toEqual(['Today', 'Day 2', 'Before then']);
});

it('the button says what it costs', () => {
  expect(buyButton(yearly)).toEqual({ title: 'Lock In: 14 days free', detail: 'Then Rs 1,999 a year' });
  expect(buyButton(half).detail).toBe('Rs 999 the first year, then Rs 1,999 a year');
  expect(buyButton(monthly)).toEqual({ title: 'Lock In: get Pro monthly', detail: 'Rs 299 a month' });
});
