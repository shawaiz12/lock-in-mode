/** The phone's own "Personalized ads" setting (ADR 0062). */
import { renderHook } from '@testing-library/react-native';

import { ads as shown, resetAds, showFullScreen, prepareFullScreen } from '@/test/ads';
import { resetStorage, storedItem } from '@/test/kv-store';
import Storage from '@/state/kv';

import { ADS_KEY, forgetAds, setPersonalAds, usePersonalAds } from './ads';

jest.mock('@/api/ads', () => jest.requireActual('@/test/ads'));
const personal = async () => (await renderHook(() => usePersonalAds())).result.current;

beforeEach(() => {
  resetStorage();
  resetAds();
  forgetAds();
});

it('on until they switch it off, and it stays off', async () => {
  expect(await personal()).toBe(true);
  setPersonalAds(false);
  forgetAds();
  expect(await personal()).toBe(false);
  expect(storedItem(ADS_KEY)).toContain('"personal":false');
});

it('an ad chosen the old way isn’t shown any more', async () => {
  await prepareFullScreen('full', true);
  setPersonalAds(false);
  expect(await showFullScreen()).toBe(false);
  expect(shown.log).not.toContain('full screen');
});

it('unreadable: plain ads, because they may have said no', async () => {
  Storage.setItemSync(ADS_KEY, '{oops');
  expect(await personal()).toBe(false);
});
