/**
 * Google's ads, through react-native-google-mobile-ads (ADR 0062). The ONLY file that knows
 * the library, like store.ts for buying.
 *
 * It needs native code that Expo Go, the iPhone (later) and the web don't have: there,
 * `adsHere()` is false and nobody sees an ad.
 *
 * Google gets the ad unit and yes/no "personalized", nothing else: no goal, no workout, no
 * account number. Every way this can fail (no signal, no ad to show, an old build) ends in
 * "no ad", never in an error on the screen.
 * .NET: an IAds interface with one Android implementation.
 */
import { isRunningInExpoGo } from 'expo';
import { Platform, TurboModuleRegistry } from 'react-native';

type Library = typeof import('react-native-google-mobile-ads');
type FullScreen = ReturnType<Library['InterstitialAd']['createForAdRequest']>;
export type CardAd = Awaited<ReturnType<Library['NativeAd']['createForAdRequest']>>;
/** `earned`: watched to the end. `closed`: they stopped it. `none`: there was no video. */
export type Watched = 'earned' | 'closed' | 'none';

/** Google's rule: a loaded full-screen ad is good for an hour. */
export const GOOD_FOR_MS = 55 * 60_000;
/** Waiting for a video on a slow connection, before saying there's none. */
export const VIDEO_WAIT_MS = 20_000;

let library: Library | null | undefined;
let started: Promise<boolean> | null = null;
let next: { ad: FullScreen; ready: boolean; at: number } | null = null;

function load(): Library | null {
  if (library === undefined) {
    library = null;
    if (Platform.OS === 'android' && !isRunningInExpoGo() && TurboModuleRegistry.get('RNGoogleMobileAdsModule')) {
      try {
        // Not an `import`: loaded only in an app that has its native half.
        // eslint-disable-next-line @typescript-eslint/no-require-imports
        library = require('react-native-google-mobile-ads') as Library;
      } catch {
        // An app built before the library was added: no ads until it's updated.
      }
    }
  }
  return library;
}

export function adsHere(): boolean {
  return load() !== null;
}

/** Google's consent form first, where the law asks for one (Europe, the UK, Switzerland, some
 * American states), then the ad library. Once per opening of the app; true = ads may show. */
export function startAds(): Promise<boolean> {
  started ??= start().catch(() => {
    started = null; // no signal, most likely: tried again the next time
    return false;
  });
  return started;
}

async function start(): Promise<boolean> {
  const found = load();
  if (!found) return false;
  const { AdsConsent, MaxAdContentRating, default: mobileAds } = found;
  let may: boolean;
  try {
    may = (await AdsConsent.gatherConsent()).canRequestAds;
  } catch (error) {
    // Couldn't ask now: what they answered last time still counts.
    may = (await AdsConsent.getConsentInfo()).canRequestAds;
    if (!may) throw error;
  }
  if (!may) return false;
  // Nothing rated above PG, whatever the settings on AdMob's website say.
  await mobileAds().setRequestConfiguration({ maxAdContentRating: MaxAdContentRating.PG });
  await mobileAds().initialize();
  return true;
}

/** Load the ad for after this workout, while they're still on its last screens. */
export async function prepareFullScreen(unit: string, personal: boolean): Promise<void> {
  if (!(await startAds())) return;
  const found = load();
  if (!found || (next && Date.now() - next.at < GOOD_FOR_MS)) return;
  const { AdEventType, InterstitialAd } = found;
  try {
    const ad = InterstitialAd.createForAdRequest(unit, { requestNonPersonalizedAdsOnly: !personal });
    const mine = { ad, ready: false, at: Date.now() };
    next = mine;
    ad.addAdEventListener(AdEventType.LOADED, () => {
      mine.ready = true;
    });
    ad.addAdEventListener(AdEventType.ERROR, () => {
      if (next === mine) next = null;
    });
    ad.addAdEventListener(AdEventType.CLOSED, () => ad.destroy());
    ad.load();
  } catch {
    next = null;
  }
}

/** Show it if it's ready NOW. An ad that arrives late never pops up over something else. */
export async function showFullScreen(): Promise<boolean> {
  if (!next?.ready) return false;
  const { ad, at } = next;
  next = null;
  if (Date.now() - at >= GOOD_FOR_MS) return false;
  try {
    await ad.show();
    return true;
  } catch {
    return false;
  }
}

/** The ad that's waiting was chosen the old way: throw it away. */
export function dropPrepared(): void {
  next = null;
}

/** A video they asked for. `wanted`: are they still waiting for it? If they moved on while it
 * was loading, it doesn't start. */
export async function watchVideo(unit: string, personal: boolean, wanted: () => boolean): Promise<Watched> {
  const found = (await startAds()) ? load() : null;
  if (!found) return 'none';
  const { AdEventType, RewardedAd, RewardedAdEventType } = found;
  const ad = RewardedAd.createForAdRequest(unit, { requestNonPersonalizedAdsOnly: !personal });
  let earned = false;
  try {
    return await new Promise<Watched>((resolve) => {
      const waiting = setTimeout(() => resolve('none'), VIDEO_WAIT_MS);
      ad.addAdEventListener(RewardedAdEventType.LOADED, () => {
        clearTimeout(waiting);
        if (wanted()) ad.show().catch(() => resolve('none'));
        else resolve('closed');
      });
      ad.addAdEventListener(RewardedAdEventType.EARNED_REWARD, () => {
        earned = true;
      });
      ad.addAdEventListener(AdEventType.CLOSED, () => resolve(earned ? 'earned' : 'closed'));
      ad.addAdEventListener(AdEventType.ERROR, () => {
        clearTimeout(waiting);
        resolve(earned ? 'earned' : 'none');
      });
      ad.load();
    });
  } finally {
    ad.destroy(); // a video that loads after the wait must not start by itself
  }
}

/** The ad for a card on a screen, or null. Whoever asked for it calls `destroy()`. */
export async function loadCard(unit: string, personal: boolean): Promise<CardAd | null> {
  const found = (await startAds()) ? load() : null;
  if (!found) return null;
  try {
    return await found.NativeAd.createForAdRequest(unit, {
      requestNonPersonalizedAdsOnly: !personal,
      aspectRatio: found.NativeMediaAspectRatio.LANDSCAPE,
      startVideoMuted: true,
    });
  } catch {
    return null;
  }
}

/** The library's own views: Google counts taps only on these. */
export function cardViews(): Pick<Library, 'NativeAdView' | 'NativeAsset' | 'NativeAssetType' | 'NativeMediaView'> | null {
  return load();
}

/** Does the law here give them a form to change their mind with? */
export async function hasAdPrivacyForm(): Promise<boolean> {
  const found = load();
  if (!found) return false;
  try {
    const { privacyOptionsRequirementStatus: status } = await found.AdsConsent.getConsentInfo();
    return status === found.AdsConsentPrivacyOptionsRequirementStatus.REQUIRED;
  } catch {
    return false;
  }
}

/** Google's form again. Afterwards ads start over, with the new answer. */
export async function openAdPrivacyForm(): Promise<void> {
  await load()?.AdsConsent.showPrivacyOptionsForm();
  started = null;
  next = null;
}
