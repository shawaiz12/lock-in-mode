/**
 * A fake of src/api/ads.ts for whole-app tests: Google's ads, that always load. `here` false =
 * Expo Go, iPhone, web. `video` is how watching one ends; `log` is what the app asked for.
 */
import type { ReactElement, ReactNode } from 'react';
import { View } from 'react-native';

import type { Watched } from '@/api/ads';

export const ads = {
  here: true,
  form: false,
  hasCard: true,
  video: 'earned' as Watched,
  /** Set it to keep a video "loading" until it's called. */
  hold: null as Promise<void> | null,
  log: [] as string[],
};

export function resetAds(): void {
  Object.assign(ads, { here: true, form: false, hasCard: true, video: 'earned', hold: null, log: [] });
}

const who = (personal: boolean) => (personal ? 'personal' : 'plain');
export const adsHere = () => ads.here;
export async function startAds() {
  ads.log.push('start');
  return true;
}
let ready = false;
export async function prepareFullScreen(unit: string, personal: boolean) {
  ads.log.push(`prepare ${unit} ${who(personal)}`);
  ready = true;
}
export async function showFullScreen() {
  const shown = ready;
  ready = false;
  if (shown) ads.log.push('full screen');
  return shown;
}
export function dropPrepared() {
  ready = false;
}
export async function watchVideo(unit: string, personal: boolean, wanted: () => boolean): Promise<Watched> {
  ads.log.push(`video ${unit} ${who(personal)}`);
  if (ads.hold) await ads.hold;
  return wanted() ? ads.video : 'closed';
}
export async function loadCard(unit: string, personal: boolean) {
  if (!ads.hasCard) return null;
  ads.log.push(`card ${unit} ${who(personal)}`);
  return {
    headline: 'Shoes for running', body: 'Light and quick.', callToAction: 'Open', advertiser: 'A shop', store: null,
    icon: null, mediaContent: { aspectRatio: 1.9 }, destroy: () => void ads.log.push('card gone'),
  };
}
export function cardViews() {
  return {
    NativeAdView: ({ children, testID }: { children: ReactNode; testID: string }) => <View testID={testID}>{children}</View>,
    NativeAsset: ({ children }: { children: ReactElement }) => children,
    NativeAssetType: {},
    NativeMediaView: () => <View testID="ad-media" />,
  };
}
export const hasAdPrivacyForm = async () => ads.form;
export async function openAdPrivacyForm() {
  ads.log.push('form');
}
