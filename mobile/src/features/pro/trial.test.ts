import { homeNotice, trialReminderAt, trialReminderText } from './trial';

const NOW = new Date(2027, 0, 1, 15, 0);
const at = (days: number, hour = 15) => new Date(2027, 0, 1 + days, hour, 30).toISOString();
const sub = (days: number, rest: object = {}, hour = 15) => ({
  plan: 'yearly' as const,
  source: 'trial' as const,
  ends_at: at(days, hour),
  renews: true,
  payment_failed: false,
  ...rest,
});

it('reminds two days before the first charge, never at night', () => {
  expect(trialReminderAt(sub(14), NOW)).toEqual(new Date(2027, 0, 13, 15, 30));
  expect(trialReminderAt(sub(14, {}, 3), NOW)).toEqual(new Date(2027, 0, 13, 9, 0));
  expect(trialReminderAt(sub(14, {}, 23), NOW)).toEqual(new Date(2027, 0, 13, 20, 0));
});

it.each([
  ['cancelled: nothing will be charged', sub(14, { renews: false })],
  ['paid already', sub(14, { source: 'store' })],
  ['too late', sub(1)],
  ['no subscription', null],
])('no reminder: %s', (_, subscription) => {
  expect(trialReminderAt(subscription, NOW)).toBeNull();
});

it('the reminder says the day and the way out', () => {
  expect(trialReminderText(sub(14)).body).toMatch(/starts on 15 Jan.*cancel before then and pay nothing/);
});

describe('Home’s card', () => {
  it('shows in the last three days of a trial that will charge', () => {
    expect(homeNotice(sub(4), NOW)).toBeNull();
    expect(homeNotice(sub(2), NOW)?.label).toMatch(/^Free trial until 3 Jan/);
    expect(homeNotice(sub(2, { renews: false }), NOW)).toBeNull();
    expect(homeNotice(sub(-1), NOW)).toBeNull();
    expect(homeNotice(null, NOW)).toBeNull();
  });
  it('a failed payment always shows, with how long Pro stays', () => {
    const notice = homeNotice(sub(20, { source: 'store', payment_failed: true }), NOW);
    expect(notice?.label).toBe('Payment problem');
    expect(notice?.line).toMatch(/until 21 Jan/);
  });
  it('a paid plan that just renews says nothing', () => {
    expect(homeNotice(sub(2, { source: 'store' }), NOW)).toBeNull();
  });
});
