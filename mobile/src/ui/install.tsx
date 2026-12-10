/**
 * The web app on iPhone (ADR 0042): add it to the Home Screen before starting.
 *
 *   HomeScreenGate    shown instead of the app, before any account exists, on an iPhone
 *                     browser tab; "Continue in Safari anyway" lets them skip it
 *   HomeScreenSteps   the steps themselves (also in Settings → Add to Home Screen)
 *
 * Why before: the Home Screen app doesn't see what a Safari tab saved, so starting in the
 * tab and adding it later means starting over (or a move code). Inside Instagram/TikTok's
 * own browser there's no Add to Home Screen at all: open it in Safari first.
 */
import { Text, View } from 'react-native';
import Svg, { Path, Rect } from 'react-native-svg';

import type { HomeScreenAsk } from '@/features/web/install';
import { Body, Card, Label, Screen, TextButton, Title } from '@/ui/kit';
import { font, makeStyles, usePalette } from '@/ui/theme';

const ADD_STEPS = [
  'Tap the Share button in Safari’s toolbar.',
  'Scroll down and tap “Add to Home Screen”, then Add.',
  'Open Lock In Mode from your Home Screen and start there.',
];

const SAFARI_STEPS = [
  'Tap ••• (or the share icon) at the top or bottom of this screen.',
  'Choose “Open in browser” or “Open in Safari”.',
  'In Safari: Share → “Add to Home Screen”, then open it from there.',
];

export function HomeScreenSteps({ ask }: { ask: Exclude<HomeScreenAsk, 'none'> }) {
  const styles = useStyles();
  const palette = usePalette();
  const steps = ask === 'open-in-safari' ? SAFARI_STEPS : ADD_STEPS;
  return (
    <Card>
      {steps.map((step, i) => (
        <View key={step} style={styles.step}>
          <Text style={styles.number}>{i + 1}</Text>
          <View style={styles.grow}>
            <Body>{step}</Body>
          </View>
          {i === 0 && ask === 'add-to-home-screen' ? <ShareIcon color={palette.brand} /> : null}
        </View>
      ))}
    </Card>
  );
}

export function HomeScreenGate({ ask, onContinue }: { ask: Exclude<HomeScreenAsk, 'none'>; onContinue: () => void }) {
  return (
    <Screen>
      <Label>Lock In Mode on iPhone</Label>
      <Title>{ask === 'open-in-safari' ? 'Open this in Safari first' : 'Add it to your Home Screen'}</Title>
      <Body muted>
        It opens full screen like an app, works offline, and keeps your progress safe. Takes 10 seconds.
      </Body>
      <HomeScreenSteps ask={ask} />
      <TextButton title="Continue in Safari anyway" onPress={onContinue} />
      <Body muted>
        iPhone keeps Safari and the Home Screen app apart: starting here means moving later with a code (Settings →
        Move to another phone).
      </Body>
    </Screen>
  );
}

/** Safari's share icon: a box with an arrow out of the top. */
function ShareIcon({ color }: { color: string }) {
  return (
    <Svg width={26} height={26} viewBox="0 0 24 24" fill="none" accessibilityElementsHidden>
      <Path d="M12 3v12M7.5 7.5 12 3l4.5 4.5" stroke={color} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" />
      <Rect x={4.5} y={10} width={15} height={11} rx={2.5} stroke={color} strokeWidth={2.2} />
    </Svg>
  );
}

const useStyles = makeStyles((p) => ({
  grow: { flex: 1 },
  step: { flexDirection: 'row', gap: 12, alignItems: 'center', paddingVertical: 6 },
  number: { fontFamily: font.heavy, color: p.brand, fontSize: 18, width: 20 },
}));
