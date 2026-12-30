/**
 * Words for Lock In Pro (ADR 0041). Pure, tested without screens.
 *
 * The trust rules (retention-knowledge.md, paywall source): yearly first with one shorter
 * plan, a plain trial timeline, "cancel anytime", no fake countdowns, and the outcome in the
 * person's own numbers. Free stays free, and the screen says so.
 */
import type { ExerciseProgress, Pro, ProPlacement, ProPlan } from '@/api/endpoints';
import { changeLine, gainOf, isBetter } from '@/features/history/words';

type Plan = Pro['plans'][number];

/** What Pro adds. `ready: false` is said as "Coming soon": promises match what's built. */
export const FEATURES: { title: string; line: string; ready: boolean }[] = [
  { title: 'Every lift over time', line: 'A graph per exercise and every new best as it happened.', ready: true },
  { title: 'Block trends', line: 'How each training block compares: workouts, sets, kg moved.', ready: true },
  { title: 'Buddy wardrobe', line: 'Every band and tee colour for Mr. and Ms. Locked-In.', ready: true },
  { title: 'Focus blocks', line: 'Extra weekly sets for the area you want to grow, picked each block.', ready: true },
  { title: 'A bigger freeze bank', line: 'Hold up to 4 of the freezes you earn, not 2.', ready: true },
  { title: 'Your own split', line: 'Pick what each day trains. The app picks the exercises and progress.', ready: true },
  { title: 'Your own workouts', line: 'Change any workout, any time, and keep it that way every week. Free: one a month.', ready: true },
  { title: 'Skill tracks', line: 'Step by step to your first pull-up, push-up or handstand push-up.', ready: true },
  { title: 'Your own finishers', line: 'A last push for the day’s muscle: push-ups after chest, pull-ups after back.', ready: true },
];

export const FREE_STAYS_FREE =
  'Free stays free: your workouts, plan, streak and freezes, XP, the muscle map and your buddy.';

/** "$29.99" (always two decimals, the same on every phone). */
export function money(usd: number): string {
  return `$${usd.toFixed(2)}`;
}

export function planName(plan: ProPlan): string {
  return plan === 'yearly' ? 'Yearly' : 'Monthly';
}

/** "$29.99 a year" / "$4.99 a month". */
export function priceLine(plan: Plan): string {
  return `${money(plan.price_usd)} ${plan.plan === 'yearly' ? 'a year' : 'a month'}`;
}

/** The yearly plan per month: "$2.50 a month". */
export function perMonthLine(plan: Plan): string | null {
  if (plan.plan !== 'yearly') return null;
  return `${money(Math.round((plan.price_usd / 12) * 100) / 100)} a month`;
}

/** "Save 49%": yearly against 12 months, rounded DOWN so it never says more than it is. */
export function saveLine(plans: Plan[]): string | null {
  const yearly = plans.find((p) => p.plan === 'yearly');
  const monthly = plans.find((p) => p.plan === 'monthly');
  if (!yearly || !monthly) return null;
  const save = Math.floor((1 - yearly.price_usd / (monthly.price_usd * 12)) * 100);
  return save > 0 ? `Save ${save}%` : null;
}

/** The trial, step by step: what happens today, when the first charge comes, how to stop it. */
export function trialSteps(plan: Plan): [string, string][] {
  if (plan.trial_days <= 0) {
    return [
      ['Today', `Pro unlocks. ${priceLine(plan)}.`],
      ['Any time', 'Cancel in your store’s subscriptions. Pro runs to the end of the month you paid for.'],
    ];
  }
  const day = plan.trial_days;
  return [
    ['Today', `Pro unlocks, free for ${day} days.`],
    [`Day ${day}`, `Your yearly plan starts: ${money(plan.price_usd)}.`],
    ['Before then', `Cancel any time before day ${day} and pay nothing.`],
  ];
}

/** The button's second line while buying isn't open yet. */
export function launchDetail(pro: Pick<Pro, 'founding_discount_percent'>): string {
  return pro.founding_discount_percent > 0
    ? `Founding members get ${pro.founding_discount_percent}% off`
    : 'Buying opens when the app launches';
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const NEARLY_A_YEAR_MS = 300 * 24 * 60 * 60 * 1000;

/** "3 Jan", or "3 Jan 2028" when it's so far off that the year isn't obvious (a yearly
 * plan's next charge). */
export function dayMonth(iso: string, now: Date = new Date()): string {
  const day = new Date(iso);
  const year = day.getTime() - now.getTime() > NEARLY_A_YEAR_MS ? ` ${day.getFullYear()}` : '';
  return `${day.getDate()} ${MONTHS[day.getMonth()]}${year}`;
}

/** Settings' row value: "Free", "Pro", "Pro · until 3 Jan" (it stops then), "Pro · renews
 * 3 Jan", "Free trial · until 3 Jan". */
export function passLine(pro: Pick<Pro, 'pro' | 'ends_at' | 'subscription'>, now: Date = new Date()): string {
  if (!pro.pro) return 'Free';
  if (!pro.ends_at) return 'Pro';
  const day = dayMonth(pro.ends_at, now);
  const sub = pro.subscription;
  if (sub?.source === 'trial') return `Free trial · until ${day}`;
  return sub?.renews ? `Pro · renews ${day}` : `Pro · until ${day}`;
}

/** What they bought, in one plain sentence for the Pro screen. */
export function subscriptionLine(sub: NonNullable<Pro['subscription']>, now: Date = new Date()): string {
  const day = dayMonth(sub.ends_at, now);
  if (sub.payment_failed) {
    return `Google Play couldn’t take your payment and is trying again. Pro stays on until ${day}.`;
  }
  if (sub.source === 'trial') {
    return sub.renews
      ? `Your free trial runs until ${day}. Then your ${sub.plan} plan starts.`
      : `Your free trial runs until ${day}. You cancelled, so you won’t be charged.`;
  }
  return sub.renews
    ? `Your ${sub.plan} plan renews on ${day}.`
    : `You cancelled. Pro runs until ${day}, then you’re back on free with all your progress.`;
}

/** Founding members (ADR 0054): the words around the 50% the waitlist was promised. */
export const FOUNDING = {
  tag: 'Founding member',
  thanks: 'You locked in before anyone else. Thank you.',
  inPrices: (percent: number) => `Your ${percent}% off the first year is in the prices below.`,
  waiting: (percent: number) => `Your ${percent}% off the first year is saved for the day buying opens.`,
  ask: 'Joined the waitlist?',
  how: (percent: number) =>
    `Sign in with the Google account you joined with, and ${percent}% off your first year is yours.`,
  check: (percent: number) =>
    `Pick the Google account you’re signed in with, and we’ll look for its email on the waitlist: ${percent}% off your first year.`,
  notFound: 'That Google account’s email isn’t on the waitlist. Joined with another email? Write to us from it.',
  write: 'Write to us ›',
} as const;

/** An email from the address they joined with, with the account number already in it. */
export function claimByEmail(userId: string): string {
  const subject = encodeURIComponent('Founding member');
  const body = encodeURIComponent(`I joined the waitlist with this email address.\nMy account number: ${userId}\n`);
  return `mailto:modelockin18@gmail.com?subject=${subject}&body=${body}`;
}

/** The outcome in their own numbers: the lift that grew most, "Push-up: 8 → 14 reps".
 * null until something has grown (a first workout has nothing to show yet). */
export function outcomeLine(exercises: ExerciseProgress[]): string | null {
  const grown = exercises.filter((e) => isBetter(e.best, e.first, e.measure));
  if (grown.length === 0) return null;
  const top = grown.reduce((a, b) => (gainOf(b) > gainOf(a) ? b : a));
  return `${top.exercise.name}: ${changeLine(top)}`;
}

const PLACEMENTS: ProPlacement[] = ['first_workout', 'pro_feature', 'block_complete', 'settings'];

/** The Pro screen's `?from=`: where it was opened, so each placement can be measured. */
export function placementFrom(from: string | string[] | undefined): ProPlacement {
  const value = Array.isArray(from) ? from[0] : from;
  return PLACEMENTS.find((p) => p === value) ?? 'pro_feature';
}
