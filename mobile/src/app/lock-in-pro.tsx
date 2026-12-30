/**
 * Lock In Pro (ADR 0041). Opened from workout 1's finish screen, a Pro feature, a finished
 * block, or Settings (`?from=`), never before workout 1. Always skippable: "Not now".
 *
 *   their own outcome first ("Push-up: 8 → 14 reps") when they have one
 *   what Pro adds (what isn't built yet says "Coming soon")
 *   yearly (picked, with the free trial) or monthly, and the trial step by step
 *   "Free stays free"
 *
 * Buying (ADR 0054): once the server opens it, the Android app shows the store's own prices
 * and Google's checkout (ui/shop.tsx). Until then the button says "Coming at launch" and a
 * tap is only counted (POST /me/pro/interest). The web and the iPhone say where it's sold.
 * Retention rules (retention-knowledge.md): no countdowns, no fake discounts, no toggles.
 */
import { useMutation, useQuery } from '@tanstack/react-query';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { Linking, Text, View } from 'react-native';

import { getHistory, getPro, type ProPlan, sayProInterest } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import {
  FEATURES,
  FREE_STAYS_FREE,
  launchDetail,
  outcomeLine,
  passLine,
  perMonthLine,
  placementFrom,
  planName,
  priceLine,
  saveLine,
  subscriptionLine,
  trialSteps,
} from '@/features/pro/words';
import { NO_ADS } from '@/features/ads/words';
import { PRIVACY_URL, TERMS_URL } from '@/features/legal/links';
import { useAds } from '@/state/ads';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { MANAGE_URL, storeKey } from '@/state/store';
import { BackButton, Body, Card, ErrorView, Label, Loading, LinkText, LockInButton, Screen, TextButton, Title, Tick } from '@/ui/kit';
import { PlanOption } from '@/ui/progress';
import { FoundingCard, SoldElsewhere, Steps, useShop } from '@/ui/shop';
import { chunky, font, makeStyles, space } from '@/ui/theme';

export default function ProScreen() {
  const styles = useStyles();
  const { from } = useLocalSearchParams<{ from?: string }>();
  const placement = placementFrom(from);
  const pro = useQuery({ queryKey: keys.pro, queryFn: getPro });
  const history = useQuery({ queryKey: keys.history, queryFn: getHistory });
  const online = useOnline();
  const ads = useAds();
  const [picked, setPicked] = useState<ProPlan>('yearly');
  const interest = useMutation({ mutationFn: () => sayProInterest(picked, placement) });
  const shop = useShop(pro.data);
  const close = () => (router.canGoBack() ? router.back() : router.replace('/plan'));

  const header = (
    <View style={styles.header}>
      <BackButton onPress={close} />
      <Label>Lock In Pro</Label>
    </View>
  );
  if (pro.data === undefined) {
    if (pro.isPending) return <Loading />;
    return <ErrorView message={describeError(pro.error)} onRetry={() => pro.refetch()} />;
  }
  const offer = pro.data;
  const outcome = outcomeLine(history.data?.exercises ?? []);
  const plan = offer.plans.find((p) => p.plan === picked) ?? offer.plans[0];

  const open = storeKey(offer) !== null; // the shop is open, in this app
  const footer = offer.pro ? (
    <LockInButton title="Lock In: back to training" onPress={close} />
  ) : offer.buying_open ? (
    <View style={styles.footer}>
      {open ? shop.footer : null}
      <TextButton title="Not now" onPress={close} />
    </View>
  ) : (
    <View style={styles.footer}>
      <LockInButton
        title={interest.isSuccess ? 'Got it: opens at launch' : 'Coming at launch ›'}
        detail={launchDetail(offer)}
        disabled={interest.isSuccess || !online}
        busy={interest.isPending}
        onPress={() => interest.mutate()}
      />
      <TextButton title="Not now" onPress={close} />
    </View>
  );

  return (
    <Screen header={header} footer={footer}>
      <Title>{offer.pro ? 'You’re Pro.' : 'See how far you’ve come.'}</Title>
      {outcome ? (
        <Card style={styles.outcome}>
          <Label>Your progress so far</Label>
          <Text style={styles.outcomeText}>{outcome}</Text>
          <Body muted>Pro shows every step of it: each workout, each new best.</Body>
        </Card>
      ) : null}
      {offer.pro ? (
        <Card>
          <Label>Your plan</Label>
          <Body>{offer.subscription ? subscriptionLine(offer.subscription) : passLine(offer)}</Body>
          {offer.subscription ? (
            <TextButton title="Manage subscription ›" onPress={() => void Linking.openURL(MANAGE_URL)} />
          ) : null}
        </Card>
      ) : null}

      <View style={styles.features}>
        {[...(ads.running ? [NO_ADS] : []), ...FEATURES].map((f) => (
          <View key={f.title} style={styles.feature}>
            {f.ready ? <Tick size={26} /> : <View style={styles.soonDot} />}
            <View style={styles.grow}>
              <View style={styles.featureTop}>
                <Text style={styles.featureTitle}>{f.title}</Text>
                {f.ready ? null : (
                  <View style={styles.soon}>
                    <Text style={styles.soonText}>Coming soon</Text>
                  </View>
                )}
              </View>
              <Text style={styles.featureLine}>{f.line}</Text>
            </View>
          </View>
        ))}
      </View>

      <FoundingCard pro={offer} inPrices={open && shop.founding} />
      {!offer.pro && offer.buying_open ? open ? shop.plans : <SoldElsewhere /> : null}
      {offer.pro || offer.buying_open || !plan ? null : (
        <>
          <View style={styles.plans} accessibilityRole="radiogroup">
            {offer.plans.map((p) => (
              <PlanOption
                key={p.plan}
                name={planName(p.plan)}
                price={priceLine(p)}
                detail={perMonthLine(p)}
                trialDays={p.trial_days}
                picked={p.plan === picked}
                save={p.plan === 'yearly' ? saveLine(offer.plans) : null}
                onPick={() => {
                  setPicked(p.plan);
                  interest.reset();
                }}
              />
            ))}
          </View>
          <Steps steps={trialSteps(plan)} />
          <Body muted>No commitment, cancel anytime. At launch your store shows the price in your currency.</Body>
          {interest.isSuccess ? <Body>Got it. Buying opens when the app launches, right here.</Body> : null}
          {interest.isError ? <Body>{describeError(interest.error)}</Body> : null}
          {!online ? <Body muted>Connect to the internet to choose a plan.</Body> : null}
        </>
      )}
      <Body muted>{FREE_STAYS_FREE}</Body>
      <View style={styles.legal}>
        <LinkText title="Terms of service" onPress={() => void Linking.openURL(TERMS_URL)} />
        <LinkText title="Privacy policy" onPress={() => void Linking.openURL(PRIVACY_URL)} />
      </View>
    </Screen>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  footer: { gap: space.s, alignItems: 'stretch' },
  grow: { flex: 1 },
  outcome: { borderColor: p.gold, gap: 4 },
  outcomeText: { fontFamily: font.heavy, color: p.text, fontSize: 22 },
  features: {
    ...chunky,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 20,
    padding: 14,
    gap: 14,
  },
  feature: { flexDirection: 'row', gap: 12, alignItems: 'flex-start' },
  featureTop: { flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' },
  featureTitle: { fontFamily: font.heavy, color: p.text, fontSize: 16 },
  featureLine: { fontFamily: font.regular, color: p.muted, fontSize: 14, marginTop: 2 },
  soonDot: { width: 26, height: 26, borderRadius: 13, borderWidth: 2, borderColor: p.edge },
  soon: { backgroundColor: p.chip, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  soonText: { fontFamily: font.bold, color: p.chipText, fontSize: 11 },
  plans: { gap: space.s },
  legal: { flexDirection: 'row', justifyContent: 'center', gap: 24, flexWrap: 'wrap' },
}));
