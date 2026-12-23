/** The one file that talks to RevenueCat's library (ADR 0054), with the library faked. */
const mockCalls = {
  configure: jest.fn(),
  logIn: jest.fn(),
  getOfferings: jest.fn(),
  purchaseSubscriptionOption: jest.fn(),
  purchasePackage: jest.fn(),
  restorePurchases: jest.fn(),
};
let mockExpoGo = false;
let mockOs = 'android';
let mockNative: object = { RNPurchases: {} };
const mockLoaded = jest.fn();

jest.mock('expo', () => ({ isRunningInExpoGo: () => mockExpoGo }));
jest.mock('react-native', () => ({
  Platform: { get OS() { return mockOs; } },
  get NativeModules() { return mockNative; },
}));
jest.mock('react-native-purchases', () => {
  mockLoaded();
  return { __esModule: true, default: mockCalls };
});

type File = typeof import('./store');
function fresh(): File {
  let file: File | undefined;
  jest.isolateModules(() => {
    file = jest.requireActual<File>('./store');
    file.storeHere();
  });
  if (!file) throw new Error('not loaded');
  return file;
}

const phase = (formatted: string, unit: string, value = 1) => ({
  billingPeriod: { unit, value, iso8601: '' },
  billingCycleCount: 1,
  price: { formatted, amountMicros: 1_999_000_000, currencyCode: 'PKR' },
});
const option = (id: string, rest: object = {}) => ({
  id, tags: [], isBasePlan: false, isPrepaid: false, freePhase: null, introPhase: null,
  fullPricePhase: phase('Rs 1,999', 'YEAR'), ...rest,
});
const TRIAL = option('trial', { freePhase: phase('Free', 'DAY', 14) });
const FOUNDING = option('founding', { tags: ['founding'], freePhase: phase('Free', 'DAY', 14), introPhase: phase('Rs 999', 'YEAR') });
const pack = (options: object[] | null) => ({ product: { subscriptionOptions: options, priceString: '$29.99', price: 29.99 } });
const sells = (annual: object | null, monthly: object | null = null) =>
  mockCalls.getOfferings.mockResolvedValue({ current: { annual, monthly } });

beforeEach(() => {
  jest.resetAllMocks();
  mockExpoGo = false;
  mockOs = 'android';
  mockNative = { RNPurchases: {} };
});

it.each([
  ['Expo Go', () => { mockExpoGo = true; }],
  ['an iPhone', () => { mockOs = 'ios'; }],
  ['an app built before it', () => { mockNative = {}; }],
])('%s: no shop, and the library is never loaded', async (_, set) => {
  set();
  const store = fresh();
  expect(store.storeHere()).toBe(false);
  expect(mockLoaded).not.toHaveBeenCalled();
  await expect(store.restore()).rejects.toThrow('Buying isn’t in this version of the app.');
});

it('opens once per account, and switches when another account signs in', async () => {
  const store = fresh();
  await store.openStore('goog_1', 'u1');
  await store.openStore('goog_1', 'u1');
  expect(mockCalls.configure).toHaveBeenCalledTimes(1);
  expect(mockCalls.configure).toHaveBeenCalledWith({ apiKey: 'goog_1', appUserID: 'u1' });
  await store.openStore('goog_1', 'u2');
  expect(mockCalls.logIn).toHaveBeenCalledWith('u2');
  expect(mockCalls.configure).toHaveBeenCalledTimes(1);
});

it('buys exactly the offer whose price was shown', async () => {
  const store = fresh();
  sells(pack([FOUNDING, TRIAL]));
  expect((await store.getDeals(false))[0]).toMatchObject({ trialDays: 14, first: null });
  expect(await store.buy('yearly')).toBe('bought');
  expect(mockCalls.purchaseSubscriptionOption).toHaveBeenLastCalledWith(TRIAL);

  expect((await store.getDeals(true))[0]?.first).toEqual({ price: 'Rs\u00a0999', periods: 1 });
  await store.buy('yearly');
  expect(mockCalls.purchaseSubscriptionOption).toHaveBeenLastCalledWith(FOUNDING);
  await expect(store.buy('monthly')).rejects.toThrow(/isn’t ready yet/);
});

it('RevenueCat’s Test Store has no Google offers: the plain product', async () => {
  const store = fresh();
  const plain = pack(null);
  sells(plain);
  expect(await store.getDeals(true)).toEqual([
    { plan: 'yearly', price: '$29.99', amount: 29_990_000, trialDays: 0, first: null },
  ]);
  await store.buy('yearly');
  expect(mockCalls.purchasePackage).toHaveBeenCalledWith(plain);
});

it('nothing for sale says so', async () => {
  const store = fresh();
  mockCalls.getOfferings.mockResolvedValue({ current: null });
  await expect(store.getDeals(false)).rejects.toThrow(/nothing to show/);
});

it.each([
  ['1', 'closed'],
  ['20', 'pending'],
])('code %s is an answer, not an error: %s', async (code, answer) => {
  const store = fresh();
  sells(pack([TRIAL]));
  await store.getDeals(false);
  mockCalls.purchaseSubscriptionOption.mockRejectedValue(Object.assign(new Error('x'), { code }));
  expect(await store.buy('yearly')).toBe(answer);
});

it('bought already: it’s restored instead of an error', async () => {
  const store = fresh();
  sells(pack([TRIAL]));
  await store.getDeals(false);
  mockCalls.purchaseSubscriptionOption.mockRejectedValue({ code: '6' });
  expect(await store.buy('yearly')).toBe('bought');
  expect(mockCalls.restorePurchases).toHaveBeenCalledTimes(1);
});

it.each([
  ['10', /Check your connection/],
  ['3', /isn’t allowed to buy/],
  ['999', /tap “Restore purchases”/],
])('code %s has words, never the library’s own', async (code, words) => {
  const store = fresh();
  mockCalls.restorePurchases.mockRejectedValue(Object.assign(new Error('BILLING_UNAVAILABLE'), { code }));
  await expect(store.restore()).rejects.toThrow(words);
});
