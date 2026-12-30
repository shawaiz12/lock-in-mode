/**
 * Settings (ADR 0036), from the gear on Home:
 *
 *   You             the account, the optional name, who they train with (ADR 0038)
 *   How the app works  the guide, and the tour again (ADR 0061)
 *   Your plan       "This week": fewer or more workouts, just this once (ADR 0055);
 *                   "Change my answers": goal, where, days, time, sore areas (ADR 0043);
 *                   "Your split": switch or build your own (ADR 0047);
 *                   "Skill tracks" (ADR 0048); "Finishers" (ADR 0050);
 *                   "Focus block" for the next blocks (ADR 0046)
 *   Phones          move to another phone / I have a code; on the web, install or
 *                   add to Home Screen (ADR 0042)
 *   Pro and progress  free or Pro, managing the subscription (ADR 0054), "Your progress"
 *   Training        the reminder, the sound check
 *   Sound and feel  rest beep and vibration switches (this phone only)
 *   Your data       "Share usage data", "Download my data", the privacy policy and terms,
 *                   "Delete account"
 *
 * The account card holds "Sign in with Google" for a guest (ADR 0051). "Sign out" shows only
 * for a Google account on an app that can sign back in: a guest who signed out could never
 * get back.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { Linking, Text, TextInput, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { getFocus, getOrCreatePlan, getPro, getTracks, getProfileOrNull, getWeek, type LeavingReason, saveDisplayName, updateMe } from '@/api/endpoints';
import { hasAdPrivacyForm, openAdPrivacyForm } from '@/api/ads';
import { describeError, isApiError } from '@/api/problem';
import { SETTINGS } from '@/features/ads/words';
import { summary } from '@/features/answers/edit';
import { lookLine } from '@/features/buddy/look';
import { settingsValue } from '@/features/focus/words';
import { routineLabel } from '@/features/plan/format';
import { settingsValue as tracksValue } from '@/features/tracks/words';
import { buddyName } from '@/features/buddy/words';
import { PRIVACY_URL, TERMS_URL } from '@/features/legal/links';
import { cleanName } from '@/features/onboarding/flow';
import { passLine } from '@/features/pro/words';
import { accountLine, deleteWords, SIGN_OUT, STILL_CHARGED } from '@/features/sign-in/words';
import { ringLabel } from '@/features/week/words';
import { useDeleteAccount, useDownloadMyData } from '@/state/account';
import { setPersonalAds, useAds, usePersonalAds } from '@/state/ads';
import { setFeel, useFeel } from '@/state/feel';
import { useOnline } from '@/state/online';
import { useMe } from '@/state/reminders';
import { useGoogleClientId, useSignOut } from '@/state/sign-in';
import { keys } from '@/state/startup';
import { MANAGE_URL } from '@/state/store';
import { homeScreenAskHere, useInstallPrompt } from '@/state/web-app';
import { HomeScreenSteps } from '@/ui/install';
import {
  BackButton,
  Body,
  Choice,
  Label,
  LockInButton,
  OutlineButton,
  Row,
  RowGroup,
  Screen,
  Sheet,
  SwitchRow,
  TextButton,
  Title,
} from '@/ui/kit';
import { chunky, font, makeStyles, space, usePalette } from '@/ui/theme';
import { BuddySheet, useBuddy } from '@/ui/buddy';
import { SignInWithGoogle } from '@/ui/google';
import { FoundingTag } from '@/ui/shop';
import { WardrobeSheet } from '@/ui/wardrobe';
import { ReminderRows } from '@/ui/week';


export default function Settings() {
  const styles = useStyles();
  const palette = usePalette();
  const me = useMe();
  const feel = useFeel();
  const queryClient = useQueryClient();
  const [naming, setNaming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [dressing, setDressing] = useState(false);
  const buddy = useBuddy();
  const pro = useQuery({ queryKey: keys.pro, queryFn: getPro });
  const focus = useQuery({ queryKey: keys.focus, queryFn: getFocus });
  const tracks = useQuery({ queryKey: keys.tracks, queryFn: getTracks });
  const week = useQuery({ queryKey: keys.week, queryFn: getWeek });
  // The plan Home already loaded: no extra request for the split row.
  const plan = useQuery({ queryKey: keys.plan, queryFn: getOrCreatePlan, enabled: false });
  const profile = useQuery({ queryKey: keys.profile, queryFn: getProfileOrNull, staleTime: Infinity });
  // The web app (ADR 0042); both are "nothing" on phones.
  const install = useInstallPrompt();
  const [homeScreen] = useState(homeScreenAskHere);
  const [addingToHome, setAddingToHome] = useState(false);
  const shownBuddy = buddy.data?.enabled ? buddy.data : null;
  const download = useDownloadMyData();
  const ads = useAds().units !== null;
  const personal = usePersonalAds();
  const adForm = useQuery({ queryKey: ['ad-privacy-form'], queryFn: hasAdPrivacyForm, enabled: ads, networkMode: 'always' });
  const share = useMutation({
    mutationFn: (on: boolean) => updateMe({ share_usage_data: on }),
    onSuccess: (updated) => queryClient.setQueryData(keys.me, updated),
  });

  const name = me.data?.display_name ?? null;
  // Until the account is loaded, the guest words: they promise the least.
  const guest = me.data?.is_guest ?? true;
  const googleOn = useGoogleClientId() !== null;
  const subscribed = !!pro.data?.subscription;
  const account = accountLine(guest, name, googleOn);
  const sharing = share.isPending ? share.variables : (me.data?.share_usage_data ?? true);

  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <Title>Settings</Title>
        </View>
      }
    >
      <View style={styles.account}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>{(name ?? 'G').charAt(0).toUpperCase()}</Text>
        </View>
        <View style={styles.grow}>
          <Text style={styles.accountTitle}>{account.title}</Text>
          <Text style={styles.accountLine}>{account.line}</Text>
          {pro.data?.founding_member ? <FoundingTag /> : null}
        </View>
      </View>
      {guest ? <SignInWithGoogle /> : null}

      <Label>You</Label>
      <RowGroup>
        <Row title="Your name" value={name ?? 'Not set'} onPress={() => setNaming(true)} last={!shownBuddy} />
        {shownBuddy ? (
          <Row
            title="Training with"
            value={shownBuddy.buddy ? buddyName(shownBuddy.buddy) : 'Not picked yet'}
            onPress={() => setChoosing(true)}
            last={!shownBuddy.buddy}
          />
        ) : null}
        {shownBuddy?.buddy ? (
          <Row
            title="Buddy’s look"
            value={lookLine(shownBuddy.buddy, shownBuddy.look)}
            onPress={() => setDressing(true)}
            last
          />
        ) : null}
      </RowGroup>

      <RowGroup>
        <Row title="How the app works" value="Every feature" onPress={() => router.push('/how-it-works' as Href)} last />
      </RowGroup>

      <Label>Your plan</Label>
      <RowGroup>
        <Row
          title="This week"
          value={week.data?.planned ? ringLabel(week.data) : undefined}
          onPress={() => router.push('/this-week' as Href)}
        />
        <Row
          title="Change my answers"
          value={profile.data ? summary(profile.data) : undefined}
          onPress={() => router.push('/change-my-answers')}
        />
        <Row
          title="Your split"
          value={plan.data ? routineLabel(plan.data.plan.routine_kind) : undefined}
          onPress={() => router.push('/my-split' as Href)}
        />
        <Row
          title="Skill tracks"
          value={tracksValue(tracks.data)}
          onPress={() => router.push('/skill-tracks' as Href)}
        />
        <Row title="Finishers" onPress={() => router.push('/my-finishers' as Href)} />
        <Row
          title="Focus block"
          value={settingsValue(focus.data)}
          onPress={() => router.push('/focus-block?from=settings' as Href)}
          last
        />
      </RowGroup>

      <Label>Phones</Label>
      <RowGroup>
        <Row
          title="Move to another phone"
          value="A one-time code"
          onPress={() => router.push('/move-to-another-phone')}
        />
        <Row
          title="I have a code"
          value="Move here"
          onPress={() => router.push('/i-have-a-code')}
          last={!install.available && homeScreen === 'none'}
        />
        {install.available ? (
          <Row
            title="Install the app"
            value="Home screen"
            onPress={() => void install.install()}
            last={homeScreen === 'none'}
          />
        ) : null}
        {homeScreen !== 'none' ? (
          <Row title="Add to Home Screen" value="How" onPress={() => setAddingToHome(true)} last />
        ) : null}
      </RowGroup>

      <Label>Pro and progress</Label>
      <RowGroup>
        <Row
          title="Lock In Pro"
          value={pro.data ? passLine(pro.data) : undefined}
          onPress={() => router.push('/lock-in-pro?from=settings' as Href)}
        />
        {subscribed ? (
          <Row
            title="Manage subscription"
            value={pro.data?.subscription?.renews ? 'Change or cancel' : 'Google Play'}
            onPress={() => void Linking.openURL(MANAGE_URL)}
          />
        ) : null}
        <Row title="Your progress" value="Every lift" onPress={() => router.push('/progress')} last />
      </RowGroup>

      <Label>Training</Label>
      <RowGroup>
        <ReminderRows />
      </RowGroup>

      <Label>Sound and feel</Label>
      <RowGroup>
        <SwitchRow title="Rest beep" value={feel.beep} onChange={(on) => setFeel({ beep: on })} />
        <SwitchRow title="Vibration" value={feel.vibration} onChange={(on) => setFeel({ vibration: on })} last />
      </RowGroup>

      {ads ? (
        <>
          <Label>Ads</Label>
          <RowGroup>
            <SwitchRow title={SETTINGS.personal} value={personal} onChange={setPersonalAds} last={!adForm.data} />
            {adForm.data ? <Row title={SETTINGS.form} onPress={() => void openAdPrivacyForm().catch(() => {})} last /> : null}
          </RowGroup>
          <Body muted>{SETTINGS.line}</Body>
        </>
      ) : null}

      <Label>Your data</Label>
      <RowGroup>
        <SwitchRow
          title="Share usage data"
          value={sharing}
          disabled={!me.data || share.isPending}
          onChange={(on) => share.mutate(on)}
        />
        <Row
          title="Download my data"
          value={download.isPending ? 'Getting it ready…' : 'One file'}
          onPress={() => (download.isPending ? undefined : download.mutate())}
        />
        {!guest && googleOn ? (
          <Row title="Sign out" value="Asks first" onPress={() => setLeaving(true)} />
        ) : null}
        <Row title="Privacy policy" onPress={() => void Linking.openURL(PRIVACY_URL)} />
        <Row title="Terms of service" onPress={() => void Linking.openURL(TERMS_URL)} />
        <Row
          title="Delete account"
          value="Asks first"
          danger
          icon={<TrashIcon color={palette.danger} />}
          onPress={() => setDeleting(true)}
          last
        />
      </RowGroup>
      <Body muted>
        Usage data is which steps people reach (like “finished workout 3”), never your health answers. Turning it
        off also erases what was already saved.
      </Body>
      {share.isError ? <Body>{describeError(share.error)}</Body> : null}
      {download.isError ? <Body>{downloadError(download.error)}</Body> : null}
      {download.data === false ? <Body>This phone can’t share files. Try again on another phone.</Body> : null}

      {naming ? <NameSheet current={name} onClose={() => setNaming(false)} /> : null}
      {choosing && shownBuddy ? <BuddySheet buddy={shownBuddy} onClose={() => setChoosing(false)} /> : null}
      {dressing && shownBuddy?.buddy ? (
        <WardrobeSheet buddy={shownBuddy} who={shownBuddy.buddy} onClose={() => setDressing(false)} />
      ) : null}
      {leaving ? <SignOutSheet onClose={() => setLeaving(false)} /> : null}
      {deleting ? (
        <DeleteSheet
          guest={guest}
          charged={pro.data?.subscription?.renews ?? false}
          onClose={() => setDeleting(false)}
          onDownload={() => download.mutate()}
          downloading={download.isPending}
        />
      ) : null}
      {addingToHome && homeScreen !== 'none' ? (
        <Sheet visible onClose={() => setAddingToHome(false)}>
          <Title>Add to Home Screen</Title>
          <HomeScreenSteps ask={homeScreen} />
          <Body muted>
            The Home Screen app starts empty: make a code here first (Move to another phone), then type it there.
          </Body>
          <TextButton title="Close" onPress={() => setAddingToHome(false)} />
        </Sheet>
      ) : null}
    </Screen>
  );
}

function downloadError(error: unknown): string {
  return isApiError(error, 'rate_limited')
    ? 'That’s 3 downloads this hour. Try again in a little while.'
    : describeError(error);
}

function TrashIcon({ color }: { color: string }) {
  return (
    <Svg width={18} height={18} viewBox="0 0 24 24" fill="none">
      <Path
        d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"
        stroke={color}
        strokeWidth={2.2}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </Svg>
  );
}

function NameSheet({ current, onClose }: { current: string | null; onClose: () => void }) {
  const styles = useStyles();
  const palette = usePalette();
  const queryClient = useQueryClient();
  const [text, setText] = useState(current ?? '');
  const save = useMutation({
    mutationFn: () => saveDisplayName(cleanName(text)),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: keys.me });
      onClose();
    },
  });
  return (
    <Sheet visible onClose={onClose}>
      <Title>Your name</Title>
      <Body muted>Optional. Only you see it, in the app.</Body>
      <TextInput
        style={styles.input}
        value={text}
        onChangeText={setText}
        placeholder="Your name"
        placeholderTextColor={palette.muted}
        maxLength={50}
        autoCapitalize="words"
        returnKeyType="done"
        accessibilityLabel="Your name"
      />
      {save.isError ? <Body>{describeError(save.error)}</Body> : null}
      <LockInButton title="Save" busy={save.isPending} onPress={() => save.mutate()} />
      <TextButton title="Cancel" onPress={onClose} />
    </Sheet>
  );
}

const REASONS: [LeavingReason, string][] = [
  ['too_hard', 'Too hard'],
  ['no_time', 'No time'],
  ['injury', 'An injury'],
  ['switched_apps', 'Using another app'],
  ['privacy', 'Privacy'],
  ['other', 'Something else'],
];

/** Signing out keeps the account; this phone starts again as a new guest (ADR 0051). */
function SignOutSheet({ onClose }: { onClose: () => void }) {
  const online = useOnline();
  const signOut = useSignOut();
  return (
    <Sheet visible onClose={signOut.isPending ? () => {} : onClose}>
      <Title>{SIGN_OUT.title}</Title>
      <Body>{SIGN_OUT.body}</Body>
      {!online ? <Body muted>Connect to the internet to sign out.</Body> : null}
      {signOut.isError ? <Body>{describeError(signOut.error)}</Body> : null}
      <LockInButton
        title={SIGN_OUT.yes}
        disabled={!online}
        busy={signOut.isPending}
        onPress={() => signOut.mutate()}
      />
      <TextButton title={SIGN_OUT.no} onPress={onClose} />
    </Sheet>
  );
}

/** What goes and when (a guest at once, a Google account after 30 days), the download
 * offered first, and an optional reason (kept with no link to the person, ADR 0024). */
function DeleteSheet({
  guest,
  charged,
  onClose,
  onDownload,
  downloading,
}: {
  guest: boolean;
  /** A subscription that will renew: deleting the account doesn't stop it. */
  charged: boolean;
  onClose: () => void;
  onDownload: () => void;
  downloading: boolean;
}) {
  const styles = useStyles();
  const [reason, setReason] = useState<LeavingReason | null>(null);
  const remove = useDeleteAccount();
  const words = deleteWords(guest);
  return (
    <Sheet visible onClose={remove.isPending ? () => {} : onClose}>
      <Title>Delete your account?</Title>
      <Body>{words.body}</Body>
      {charged ? (
        <>
          <Body>{STILL_CHARGED}</Body>
          <OutlineButton title="Cancel in Google Play first" onPress={() => void Linking.openURL(MANAGE_URL)} />
        </>
      ) : null}
      <OutlineButton
        title={downloading ? 'Getting your data ready…' : 'Download my data first'}
        disabled={downloading}
        onPress={onDownload}
      />
      <Label>Why are you leaving? (optional)</Label>
      <View style={styles.reasons}>
        {REASONS.map(([value, label]) => (
          <View key={value} style={styles.reason}>
            <Choice
              label={label}
              selected={reason === value}
              onPress={() => setReason(reason === value ? null : value)}
            />
          </View>
        ))}
      </View>
      {remove.isError ? <Body>{describeError(remove.error)}</Body> : null}
      <LockInButton
        title={words.button}
        tone="danger"
        busy={remove.isPending}
        onPress={() => remove.mutate(reason)}
      />
      <TextButton title="Keep my account" onPress={onClose} />
    </Sheet>
  );
}

const useStyles = makeStyles((p) => ({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  account: {
    ...chunky,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderRadius: 20,
    padding: 14,
  },
  avatar: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: p.button,
    alignItems: 'center',
    justifyContent: 'center',
  },
  avatarText: { fontFamily: font.heavy, color: p.onButton, fontSize: 18 },
  accountTitle: { fontFamily: font.heavy, color: p.text, fontSize: 16 },
  accountLine: { fontFamily: font.regular, color: p.muted, fontSize: 13, marginTop: 2 },
  input: {
    ...chunky,
    borderColor: p.edge,
    backgroundColor: p.ground,
    borderRadius: 16,
    color: p.text,
    fontFamily: font.regular,
    fontSize: 17,
    paddingVertical: 14,
    paddingHorizontal: space.m,
  },
  reasons: { flexDirection: 'row', flexWrap: 'wrap', gap: space.s },
  reason: { minWidth: '45%', flexGrow: 1 },
}));
