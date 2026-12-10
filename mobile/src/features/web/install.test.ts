import { homeScreenAsk, type Where } from './install';

const IPHONE_SAFARI =
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1';
const IPAD_AS_MAC =
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Safari/605.1.15';
const ANDROID = 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36';

const where = (overrides: Partial<Where>): Where => ({
  userAgent: IPHONE_SAFARI,
  standalone: false,
  displayStandalone: false,
  maxTouchPoints: 5,
  ...overrides,
});

it('an iPhone in Safari is asked for the Home Screen first', () => {
  expect(homeScreenAsk(where({}))).toBe('add-to-home-screen');
  expect(homeScreenAsk(where({ userAgent: IPAD_AS_MAC }))).toBe('add-to-home-screen'); // iPadOS says "Mac"
});

it('once on the Home Screen, never asked', () => {
  expect(homeScreenAsk(where({ standalone: true }))).toBe('none');
  expect(homeScreenAsk(where({ displayStandalone: true }))).toBe('none');
});

it('inside Instagram or TikTok, open it in Safari first', () => {
  expect(homeScreenAsk(where({ userAgent: `${IPHONE_SAFARI} Instagram 380.0.0` }))).toBe('open-in-safari');
  expect(homeScreenAsk(where({ userAgent: `${IPHONE_SAFARI} musical_ly_37.0` }))).toBe('open-in-safari');
});

it('Android and computers are never asked', () => {
  expect(homeScreenAsk(where({ userAgent: ANDROID }))).toBe('none');
  expect(homeScreenAsk(where({ userAgent: IPAD_AS_MAC, maxTouchPoints: 0 }))).toBe('none'); // a real Mac
});
