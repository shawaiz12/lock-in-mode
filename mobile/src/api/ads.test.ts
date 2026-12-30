/** The one file that talks to Google's ad library (ADR 0062), with the library faked. */
type Listener = (payload?: unknown) => void;
class FakeAd {
  static made: FakeAd[] = [];
  listeners: Record<string, Listener> = {};
  load = jest.fn();
  destroy = jest.fn();
  show = jest.fn(async () => {});
  constructor(public unit: string, public options: object) {
    FakeAd.made.push(this);
  }
  addAdEventListener(type: string, listener: Listener) {
    this.listeners[type] = listener;
  }
  fire(type: string) {
    this.listeners[type]?.();
  }
}
const mockMake = (unit: string, options: object) => new FakeAd(unit, options);
const mockConsent = { gatherConsent: jest.fn(), getConsentInfo: jest.fn(), showPrivacyOptionsForm: jest.fn() };
const mockAds = { setRequestConfiguration: jest.fn(async () => {}), initialize: jest.fn(async () => []) };
const mockCard = jest.fn();
let mockExpoGo = false;
let mockOs = 'android';
let mockNative = true;
const mockLoaded = jest.fn();

jest.mock('expo', () => ({ isRunningInExpoGo: () => mockExpoGo }));
jest.mock('react-native', () => ({
  Platform: { get OS() { return mockOs; } },
  TurboModuleRegistry: { get: (name: string) => (mockNative && name === 'RNGoogleMobileAdsModule' ? {} : null) },
}));
jest.mock('react-native-google-mobile-ads', () => {
  mockLoaded();
  return {
    __esModule: true,
    default: () => mockAds,
    AdsConsent: mockConsent,
    AdsConsentPrivacyOptionsRequirementStatus: { REQUIRED: 'REQUIRED' },
    MaxAdContentRating: { PG: 'PG' },
    AdEventType: { LOADED: 'loaded', ERROR: 'error', CLOSED: 'closed' },
    RewardedAdEventType: { LOADED: 'rewarded_loaded', EARNED_REWARD: 'earned' },
    NativeMediaAspectRatio: { LANDSCAPE: 2 },
    InterstitialAd: { createForAdRequest: mockMake },
    RewardedAd: { createForAdRequest: mockMake },
    NativeAd: { createForAdRequest: mockCard },
  };
});

type File = typeof import('./ads');
function fresh(): File {
  let file: File | undefined;
  jest.isolateModules(() => {
    file = jest.requireActual<File>('./ads');
    file.adsHere();
  });
  if (!file) throw new Error('not loaded');
  return file;
}
const settle = () => jest.advanceTimersByTimeAsync(0);
const last = () => {
  const ad = FakeAd.made.at(-1);
  if (!ad) throw new Error('no ad was asked for');
  return ad;
};

beforeEach(() => {
  jest.useFakeTimers();
  jest.clearAllMocks();
  FakeAd.made = [];
  mockExpoGo = false;
  mockOs = 'android';
  mockNative = true;
  mockConsent.gatherConsent.mockResolvedValue({ canRequestAds: true });
  mockConsent.getConsentInfo.mockResolvedValue({ canRequestAds: false, privacyOptionsRequirementStatus: 'NOT_REQUIRED' });
});
afterEach(() => jest.useRealTimers());

it.each([
  ['Expo Go', () => { mockExpoGo = true; }],
  ['an iPhone', () => { mockOs = 'ios'; }],
  ['an app built before it', () => { mockNative = false; }],
])('%s: no ads, and the library is never loaded', async (_, set) => {
  set();
  const ads = fresh();
  expect(ads.adsHere()).toBe(false);
  expect(await ads.startAds()).toBe(false);
  await ads.prepareFullScreen('full', true);
  expect(await ads.showFullScreen()).toBe(false);
  expect(await ads.watchVideo('video', true, () => true)).toBe('none');
  expect(await ads.loadCard('card', true)).toBeNull();
  expect(mockLoaded).not.toHaveBeenCalled();
});

it('consent first, then nothing above PG, then the library; once per opening', async () => {
  const ads = fresh();
  expect(await ads.startAds()).toBe(true);
  expect(await ads.startAds()).toBe(true);
  expect(mockAds.setRequestConfiguration).toHaveBeenCalledWith({ maxAdContentRating: 'PG' });
  const [asked] = mockConsent.gatherConsent.mock.invocationCallOrder;
  const [set] = mockAds.setRequestConfiguration.mock.invocationCallOrder;
  const [began] = mockAds.initialize.mock.invocationCallOrder;
  expect([asked, set, began]).toEqual([asked, set, began].sort((a = 0, b = 0) => a - b));
  expect(mockAds.initialize).toHaveBeenCalledTimes(1);
});

it('no consent: no library, no ad', async () => {
  mockConsent.gatherConsent.mockResolvedValue({ canRequestAds: false });
  const ads = fresh();
  await ads.prepareFullScreen('full', true);
  expect(await ads.watchVideo('video', true, () => true)).toBe('none');
  expect(await ads.loadCard('card', true)).toBeNull();
  expect(mockAds.initialize).not.toHaveBeenCalled();
  expect(FakeAd.made).toEqual([]);
});

it('no signal: last time’s answer counts, else it asks again later', async () => {
  mockConsent.gatherConsent.mockRejectedValue(new Error('offline'));
  const ads = fresh();
  expect(await ads.startAds()).toBe(false);
  mockConsent.getConsentInfo.mockResolvedValue({ canRequestAds: true });
  expect(await ads.startAds()).toBe(true);
});

it('a full-screen ad shows only when it’s ready, and once', async () => {
  const ads = fresh();
  await ads.prepareFullScreen('full', false);
  expect(last()).toMatchObject({ unit: 'full', options: { requestNonPersonalizedAdsOnly: true } });
  expect(last().load).toHaveBeenCalled();
  expect(await ads.showFullScreen()).toBe(false); // still loading: they go Home without one
  last().fire('loaded');
  expect(last().show).not.toHaveBeenCalled(); // and it doesn't come after them
  await ads.prepareFullScreen('full', true);
  expect(FakeAd.made).toHaveLength(1); // the one that arrived is kept for the next workout
  expect(await ads.showFullScreen()).toBe(true);
  expect(await ads.showFullScreen()).toBe(false);
  last().fire('closed');
  expect(last().destroy).toHaveBeenCalled();
});

it('too old, thrown away or failed: no ad, no error', async () => {
  const ads = fresh();
  await ads.prepareFullScreen('full', true);
  expect(last().options).toEqual({ requestNonPersonalizedAdsOnly: false });
  last().fire('loaded');
  jest.setSystemTime(Date.now() + ads.GOOD_FOR_MS);
  expect(await ads.showFullScreen()).toBe(false);

  await ads.prepareFullScreen('full', true);
  last().fire('loaded');
  ads.dropPrepared();
  expect(await ads.showFullScreen()).toBe(false);

  await ads.prepareFullScreen('full', true);
  last().fire('error');
  await ads.prepareFullScreen('full', true);
  expect(FakeAd.made).toHaveLength(4); // asked again after the failure
  last().fire('loaded');
  last().show.mockRejectedValue(new Error('x'));
  expect(await ads.showFullScreen()).toBe(false);
});

it.each([
  ['to the end', ['rewarded_loaded', 'earned', 'closed'], 'earned'],
  ['stopped early', ['rewarded_loaded', 'closed'], 'closed'],
  ['none to show', ['error'], 'none'],
])('a video %s', async (_, events, answer) => {
  const ads = fresh();
  const watched = ads.watchVideo('video', true, () => true);
  await settle();
  for (const event of events) last().fire(event);
  expect(await watched).toBe(answer);
  expect(last().show).toHaveBeenCalledTimes(answer === 'none' ? 0 : 1);
  expect(last().destroy).toHaveBeenCalled();
});

it('a video is personalized or not, as they chose', async () => {
  const ads = fresh();
  for (const personal of [true, false]) {
    const watched = ads.watchVideo('video', personal, () => true);
    await settle();
    expect(last()).toMatchObject({ unit: 'video', options: { requestNonPersonalizedAdsOnly: !personal } });
    last().fire('error');
    await watched;
  }
});

it('a video nobody waits for any more doesn’t start; a slow one is given up', async () => {
  const ads = fresh();
  const left = ads.watchVideo('video', true, () => false);
  await settle();
  last().fire('rewarded_loaded');
  expect(await left).toBe('closed');
  expect(last().show).not.toHaveBeenCalled();

  const slow = ads.watchVideo('video', true, () => true);
  await jest.advanceTimersByTimeAsync(ads.VIDEO_WAIT_MS);
  expect(await slow).toBe('none');
  expect(last().destroy).toHaveBeenCalled();
});

it('a long video isn’t cut off by the wait for it', async () => {
  const ads = fresh();
  const watched = ads.watchVideo('video', true, () => true);
  await settle();
  last().fire('rewarded_loaded');
  await jest.advanceTimersByTimeAsync(ads.VIDEO_WAIT_MS * 3);
  last().fire('earned');
  last().fire('closed');
  expect(await watched).toBe('earned');
});

it('a card: quiet, and null when there’s none', async () => {
  const ads = fresh();
  mockCard.mockResolvedValueOnce({ headline: 'x' });
  expect(await ads.loadCard('card', false)).toEqual({ headline: 'x' });
  expect(mockCard).toHaveBeenCalledWith('card', { requestNonPersonalizedAdsOnly: true, aspectRatio: 2, startVideoMuted: true });
  mockCard.mockRejectedValueOnce(new Error('no fill'));
  expect(await ads.loadCard('card', true)).toBeNull();
});

it('Google’s form again, where there is one; the new answer counts at once', async () => {
  const ads = fresh();
  expect(await ads.hasAdPrivacyForm()).toBe(false);
  mockConsent.getConsentInfo.mockResolvedValue({ canRequestAds: true, privacyOptionsRequirementStatus: 'REQUIRED' });
  expect(await ads.hasAdPrivacyForm()).toBe(true);
  expect(await ads.startAds()).toBe(true);
  await ads.openAdPrivacyForm();
  mockConsent.gatherConsent.mockResolvedValue({ canRequestAds: false });
  expect(await ads.startAds()).toBe(false);
});
