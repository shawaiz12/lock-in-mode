/**
 * An ad that sits between our own cards (ADR 0062), on screens people read: Your progress
 * and Your workouts. Clearly marked, never next to a button of ours. No ad, no signal, or
 * Pro: nothing at all, not even a gap.
 *
 * Google's rules for this kind of ad: say "Ad", show the headline as it is, keep every part
 * inside `NativeAdView`, and leave the taps to Google (plain views, no Pressable). Google
 * draws its own small "AdChoices" mark in the top right corner, so that corner stays empty.
 */
import { useEffect, useState } from 'react';
import { Image, Text, View } from 'react-native';

import { type CardAd, cardViews, loadCard } from '@/api/ads';
import { AD_TAG } from '@/features/ads/words';
import { useAds, usePersonalAds } from '@/state/ads';
import { chunky, font, makeStyles } from '@/ui/theme';

/** Google wants a picture or video at least 120 points high. */
const MEDIA_MIN = 120;

export function AdCard() {
  const unit = useAds().units?.card ?? null;
  const personal = usePersonalAds();
  // `key`: a new choice in Settings, or Pro ending, means a new ad.
  return unit ? <Loaded key={`${unit}/${personal}`} unit={unit} personal={personal} /> : null;
}

function Loaded({ unit, personal }: { unit: string; personal: boolean }) {
  const styles = useStyles();
  const [ad, setAd] = useState<CardAd | null>(null);

  useEffect(() => {
    let gone = false;
    let mine: CardAd | null = null;
    void loadCard(unit, personal).then((found) => {
      if (gone) found?.destroy();
      else setAd((mine = found));
    });
    return () => {
      gone = true;
      mine?.destroy();
    };
  }, [unit, personal]);

  const views = cardViews();
  if (!ad || !views) return null;
  const { NativeAdView, NativeAsset, NativeAssetType, NativeMediaView } = views;
  const by = ad.advertiser ?? ad.store;
  return (
    <NativeAdView nativeAd={ad} style={styles.card} testID="ad-card">
      <View style={styles.top}>
        <View style={styles.tag}>
          <Text style={styles.tagText}>{AD_TAG}</Text>
        </View>
        {by ? (
          <NativeAsset assetType={ad.advertiser ? NativeAssetType.ADVERTISER : NativeAssetType.STORE}>
            <Text style={styles.by} numberOfLines={1}>{by}</Text>
          </NativeAsset>
        ) : null}
      </View>
      <View style={styles.head}>
        {ad.icon ? (
          <NativeAsset assetType={NativeAssetType.ICON}>
            <Image source={{ uri: ad.icon.url }} style={styles.icon} />
          </NativeAsset>
        ) : null}
        <NativeAsset assetType={NativeAssetType.HEADLINE}>
          <Text style={styles.headline} numberOfLines={2}>{ad.headline}</Text>
        </NativeAsset>
      </View>
      {ad.mediaContent ? <NativeMediaView resizeMode="contain" style={styles.media} /> : null}
      {ad.body ? (
        <NativeAsset assetType={NativeAssetType.BODY}>
          <Text style={styles.body} numberOfLines={3}>{ad.body}</Text>
        </NativeAsset>
      ) : null}
      {ad.callToAction ? (
        <NativeAsset assetType={NativeAssetType.CALL_TO_ACTION}>
          <Text style={styles.action}>{ad.callToAction}</Text>
        </NativeAsset>
      ) : null}
    </NativeAdView>
  );
}

const useStyles = makeStyles((p) => ({
  // Room above and below, so a thumb scrolling past doesn't land on it.
  card: { ...chunky, backgroundColor: p.card, borderColor: p.edge, borderRadius: 20, padding: 14, gap: 10, marginVertical: 8 },
  top: { flexDirection: 'row', alignItems: 'center', gap: 8, paddingRight: 28 },
  tag: { borderWidth: 1.5, borderColor: p.muted, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 1 },
  tagText: { fontFamily: font.bold, color: p.muted, fontSize: 12 },
  by: { fontFamily: font.regular, color: p.muted, fontSize: 13, flexShrink: 1 },
  head: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  icon: { width: 44, height: 44, borderRadius: 10 },
  headline: { fontFamily: font.bold, color: p.text, fontSize: 16, flexShrink: 1 },
  media: { width: '100%', minHeight: MEDIA_MIN, maxHeight: 220 },
  body: { fontFamily: font.regular, color: p.text, fontSize: 14, lineHeight: 20 },
  // Not the orange of our own buttons: this one leaves the app.
  action: {
    alignSelf: 'flex-start', overflow: 'hidden', borderWidth: 2, borderColor: p.keyEdge, borderRadius: 12,
    paddingHorizontal: 14, paddingVertical: 8, fontFamily: font.bold, color: p.text, fontSize: 14,
  },
}));
