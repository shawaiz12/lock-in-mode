/**
 * Before the first charge (ADR 0054): a trial must never turn into a payment nobody
 * expected. One notification two days before, and a card on Home for the last three days
 * (for phones with notifications off). Pure, tested without a phone.
 */
import type { Pro } from '@/api/endpoints';
import { REMIND_DAYS_BEFORE } from '@/features/pro/deals';
import { dayMonth } from '@/features/pro/words';

type Subscription = NonNullable<Pro['subscription']>;

const DAY_MS = 24 * 60 * 60 * 1000;
const CARD_DAYS = 3;
/** Nobody wants this at 3 in the morning. */
const EARLIEST = 9;
const LATEST = 20;

/** Will Google really charge them when this period ends? */
function chargesNext(sub: Subscription | null | undefined): sub is Subscription {
  return !!sub && sub.source === 'trial' && sub.renews;
}

/** When the phone should remind them; null: no trial, cancelled already, or too late. */
export function trialReminderAt(sub: Subscription | null | undefined, now: Date): Date | null {
  if (!chargesNext(sub)) return null;
  const at = new Date(Date.parse(sub.ends_at) - REMIND_DAYS_BEFORE * DAY_MS);
  if (at.getHours() < EARLIEST) at.setHours(EARLIEST, 0, 0, 0);
  else if (at.getHours() >= LATEST) at.setHours(LATEST, 0, 0, 0);
  return at.getTime() > now.getTime() ? at : null;
}

export function trialReminderText(sub: Pick<Subscription, 'ends_at' | 'plan'>): { title: string; body: string } {
  return {
    title: 'Your free trial ends soon',
    body: `Your ${sub.plan} Lock In Pro starts on ${dayMonth(sub.ends_at)}. Keep it, or cancel before then and pay nothing.`,
  };
}

/** For cancelling the reminder: the words don't matter then. */
export const TRIAL_TEXT = { title: '', body: '' };

/** Home's card about their subscription, only when there's something they should know. */
export function homeNotice(
  sub: Subscription | null | undefined,
  now: Date,
): { label: string; line: string; action: string } | null {
  if (!sub) return null;
  if (sub.payment_failed) {
    return {
      label: 'Payment problem',
      line: `Google Play couldn’t take your Lock In Pro payment. Pro stays on until ${dayMonth(sub.ends_at)} while it tries again.`,
      action: 'Fix it in Google Play ›',
    };
  }
  const left = Date.parse(sub.ends_at) - now.getTime();
  if (!chargesNext(sub) || left <= 0 || left > CARD_DAYS * DAY_MS) return null;
  return {
    label: `Free trial until ${dayMonth(sub.ends_at)}`,
    line: `Then your ${sub.plan} Lock In Pro starts. To stop it, cancel before that day and pay nothing.`,
    action: 'Manage subscription ›',
  };
}
