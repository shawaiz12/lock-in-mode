/**
 * The pieces around buying Lock In Pro (ADR 0054):
 *
 *   Shop              the plans with the store's own prices, what happens when, and Buy
 *   FoundingCard      the waitlist's 50%: have it, or claim it with Google
 *   FoundingTag       the small gold tag (Settings and the Pro screen)
 *   SubscriptionCard  Home: the trial ends soon, or a payment failed. Otherwise nothing.
 *
 * Retention rules (retention-knowledge.md): no countdowns, no crossed-out fake prices, the
 * first charge said before the tap, cancelling as easy as buying.
 */
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Linking, Platform, Text, View } from 'react-native';

import type { Pro, ProPlan } from '@/api/endpoints';
import { googleHere } from '@/api/google';
import { StoreProblem } from '@/api/store';
import { describeError } from '@/api/problem';
import { buyButton, type Deal, dealPrice, dealSave, dealSteps, RENEWS_LINE } from '@/features/pro/deals';
import { homeNotice } from '@/features/pro/trial';
import { claimByEmail, FOUNDING, planName } from '@/features/pro/words';
import { useOnline } from '@/state/online';
import { useMe } from '@/state/reminders';
import { useGoogleClientId } from '@/state/sign-in';
import { keys } from '@/state/startup';
import { MANAGE_URL, type Outcome, useBuy, useDeals, useRestore, useStoreCatchUp } from '@/state/store';
import { SignInWithGoogle } from '@/ui/google';
import { Body, Card, Label, Loading, LockInButton, TextButton } from '@/ui/kit';
import { PlanOption } from '@/ui/progress';
import { font, makeStyles, space } from '@/ui/theme';

const SAID: Partial<Record<Outcome, string>> = {
  waiting: 'Google Play has your purchase. Pro opens here in a moment: nothing more to do.',
  pending: 'Google Play is waiting for your payment. Pro opens by itself once it’s through.',
  nothing: 'No Lock In Pro on this Google account.',
};

function problem(error: unknown): string {
  return error instanceof StoreProblem ? error.message : describeError(error);
}

/** Everything about buying. `footer` goes in the screen's footer, `plans` in its body, so
 * the button stays in reach while the plans scroll. */
export function useShop(pro: Pro | undefined): {
  plans: React.ReactNode;
  footer: React.ReactNode;
  /** A founding member's lower first price is in what's shown. */
  founding: boolean;
} {
  const styles = useStyles();
  const online = useOnline();
  const deals = useDeals(pro);
  const buying = useBuy(pro);
  const restoring = useRestore(pro);
  const [picked, setPicked] = useState<ProPlan>('yearly');

  if (deals.data === undefined) {
    return {
      plans: deals.isError ? (
        <Card>
          <Body>{problem(deals.error)}</Body>
          <TextButton title="Try again" onPress={() => void deals.refetch()} />
        </Card>
      ) : !online ? (
        <Body muted>Connect to the internet to see the plans.</Body>
      ) : (
        <Loading message="Asking Google Play for your prices…" />
      ),
      footer: null,
      founding: false,
    };
  }

  const deal: Deal | undefined = deals.data.find((d) => d.plan === picked) ?? deals.data[0];
  if (!deal) return { plans: null, footer: null, founding: false };
  const busy = buying.isPending || restoring.isPending;
  const said = SAID[buying.data ?? 'closed'] ?? SAID[restoring.data ?? 'closed'];
  const error = buying.error ?? restoring.error;
  const words = buyButton(deal);
  const pick = (plan: ProPlan) => {
    if (busy) return;
    setPicked(plan);
    buying.reset();
    restoring.reset();
  };

  return {
    founding: deals.data.some((d) => d.first !== null),
    plans: (
      <>
        <View style={styles.plans} accessibilityRole="radiogroup">
          {deals.data.map((d) => (
            <PlanOption
              key={d.plan}
              name={planName(d.plan)}
              price={dealPrice(d)}
              trialDays={d.trialDays}
              picked={d.plan === deal.plan}
              save={d.plan === 'yearly' ? dealSave(deals.data) : null}
              onPick={() => pick(d.plan)}
            />
          ))}
        </View>
        <Steps steps={dealSteps(deal)} />
        <Body muted>{RENEWS_LINE}</Body>
        <TextButton
          title={restoring.isPending ? 'Looking…' : 'Restore purchases'}
          onPress={() => {
            if (busy || !online) return;
            buying.reset();
            restoring.mutate();
          }}
        />
      </>
    ),
    footer: (
      <>
        {said ? <Body>{said}</Body> : null}
        {error ? <Body>{problem(error)}</Body> : null}
        {!online ? <Body muted>Connect to the internet to get Pro.</Body> : null}
        <LockInButton
          title={words.title}
          detail={words.detail}
          disabled={!online || restoring.isPending || buying.data === 'waiting' || buying.data === 'pending'}
          busy={buying.isPending}
          onPress={() => {
            restoring.reset();
            buying.mutate(deal.plan);
          }}
        />
      </>
    ),
  };
}

/** "Today … / Day 12 … / Day 14 …" */
export function Steps({ steps }: { steps: [string, string][] }) {
  const styles = useStyles();
  return (
    <Card>
      {steps.map(([when, what]) => (
        <View key={when} style={styles.step}>
          <Text style={styles.stepWhen}>{when}</Text>
          <Text style={styles.stepWhat}>{what}</Text>
        </View>
      ))}
    </Card>
  );
}

/** Buying is open, but not in this app: the web, an iPhone, or an app that needs updating. */
export function SoldElsewhere() {
  return (
    <Body>
      {Platform.OS === 'android'
        ? 'Update the app in Google Play to get Pro.'
        : 'Pro is sold in the Android app. Sign in there with the same account, and it works here too.'}
    </Body>
  );
}

export function FoundingTag() {
  const styles = useStyles();
  return (
    <View style={styles.tag}>
      <Text style={styles.tagText}>{FOUNDING.tag}</Text>
    </View>
  );
}

/** `inPrices`: the discount is really in the prices on this screen. */
export function FoundingCard({ pro, inPrices }: { pro: Pro; inPrices: boolean }) {
  const percent = pro.founding_discount_percent;
  if (pro.founding_member) {
    return (
      <Card>
        <FoundingTag />
        <Body>{FOUNDING.thanks}</Body>
        {!pro.founding_offer || pro.pro ? null : inPrices ? (
          <Body>{FOUNDING.inPrices(percent)}</Body>
        ) : !pro.buying_open ? (
          <Body>{FOUNDING.waiting(percent)}</Body>
        ) : null}
      </Card>
    );
  }
  if (percent <= 0 || pro.pro || !googleHere()) return null;
  return <ClaimWithGoogle percent={percent} />;
}

function ClaimWithGoogle({ percent }: { percent: number }) {
  const queryClient = useQueryClient();
  const me = useMe();
  const clientId = useGoogleClientId();
  const [checked, setChecked] = useState(false);
  if (clientId === null || !me.data) return null;
  const guest = me.data.is_guest;
  const missed = checked && !queryClient.getQueryData<Pro>(keys.pro)?.founding_member;
  return (
    <Card>
      <Label>{FOUNDING.ask}</Label>
      <Body>{guest ? FOUNDING.how(percent) : FOUNDING.check(percent)}</Body>
      <SignInWithGoogle onLinked={() => setChecked(true)} />
      {missed ? (
        <>
          <Body>{FOUNDING.notFound}</Body>
          <TextButton
            title={FOUNDING.write}
            onPress={() => void Linking.openURL(claimByEmail(me.data?.id ?? '')).catch(() => {})}
          />
        </>
      ) : null}
    </Card>
  );
}

/** Home. Also where an unfinished purchase is finished and the trial's reminder is set. */
export function SubscriptionCard() {
  const pro = useStoreCatchUp();
  const [now] = useState(() => new Date());
  const notice = homeNotice(pro?.subscription, now);
  if (!notice) return null;
  return (
    <Card>
      <Label>{notice.label}</Label>
      <Body>{notice.line}</Body>
      <TextButton title={notice.action} onPress={() => void Linking.openURL(MANAGE_URL)} />
    </Card>
  );
}

const useStyles = makeStyles((p) => ({
  plans: { gap: space.s },
  step: { flexDirection: 'row', gap: 12, paddingVertical: 4 },
  stepWhen: { fontFamily: font.heavy, color: p.text, fontSize: 15, width: 96 },
  stepWhat: { fontFamily: font.regular, color: p.text, fontSize: 15, flex: 1 },
  tag: {
    alignSelf: 'flex-start',
    backgroundColor: p.card,
    borderColor: p.gold,
    borderWidth: 2,
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 2,
    marginTop: 4,
  },
  tagText: { fontFamily: font.heavy, color: p.goldText, fontSize: 12 },
}));
