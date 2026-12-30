/** The web app has no ads (ADR 0062). */
export type CardAd = never;
export type Watched = 'earned' | 'closed' | 'none';

export function adsHere(): boolean {
  return false;
}
export async function startAds(): Promise<boolean> {
  return false;
}
export async function prepareFullScreen(_unit: string, _personal: boolean): Promise<void> {}
export async function showFullScreen(): Promise<boolean> {
  return false;
}
export function dropPrepared(): void {}
export async function watchVideo(_unit: string, _personal: boolean, _wanted: () => boolean): Promise<Watched> {
  return 'none';
}
export async function loadCard(_unit: string, _personal: boolean): Promise<null> {
  return null;
}
export function cardViews(): null {
  return null;
}
export async function hasAdPrivacyForm(): Promise<boolean> {
  return false;
}
export async function openAdPrivacyForm(): Promise<void> {}
