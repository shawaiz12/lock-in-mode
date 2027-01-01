/**
 * Home's game pieces and the reminder (ADR 0034, 0035, 0036):
 *
 *   Hud             the Lock In level with its gold XP bar, the streak chip, Settings
 *   WorldCard       where the buddy lives (ADR 0038); it says what's next, never what's lost
 *   WeekTile        "This week" ring: "1 of 3 workouts"
 *   BestsTile       every new best so far
 *   LifetimeRow     workouts, sets and weeks kept, all time (ADR 0053)
 *   ReminderOffer   on workout 1's finish screen: a reminder with a time already picked
 *   ReminderRows    in Settings: change or turn off the reminder, and a sound check
 *   ReminderSheet   pick the time (half-hour steps) and the days
 *
 * The week is the habit's natural rhythm, so the ring and the streak count weeks: no
 * reason to open the app on a rest day. Gold means rewards only (streak, XP, bests).
 */
import { useQuery } from '@tanstack/react-query';
import { type Href, router, useIsFocused } from 'expo-router';
import { type ReactNode, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Circle, Path, Rect, Text as SvgText } from 'react-native-svg';

import { getBestsTotal, getOrCreatePlan, getTotals, getWeek, getXp, type Reminder, type Week } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import { artKey, figureLabel, moodFor, moodLine } from '@/features/buddy/words';
import { tileLink } from '@/features/this-week/words';
import { totalsLabel, totalsParts } from '@/features/totals/words';
import {
  bubbleLine,
  type ClockTime,
  dayName,
  formatTime,
  freezeLine,
  lastWeekLine,
  parseTime,
  reminderSummary,
  ringLabel,
  stepTime,
  streakLine,
  suggestTime,
} from '@/features/week/words';
import { bestsWord, levelLine, levelParts, levelShare } from '@/features/xp/words';
import { CAN_REMIND, NotificationsOffError, useMe, useSaveReminder } from '@/state/reminders';
import { keys } from '@/state/startup';
import { useSoundCheck } from '@/ui/alerts';
import { BuddyFigure, BuddyPick, useBuddy } from '@/ui/buddy';
import {
  Body,
  Card,
  Choice,
  Gap,
  GearIcon,
  IconButton,
  Label,
  LockInButton,
  OutlineButton,
  ProgressBar,
  Row,
  Sheet,
  TextButton,
  Title,
} from '@/ui/kit';
import { Spot } from '@/ui/stage';
import { chunky, font, makeStyles, type Palette, usePalette } from '@/ui/theme';
import { WardrobeSheet } from '@/ui/wardrobe';

const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6];

function toReminder(time: ClockTime, days: number[]): Reminder {
  return { at: `${formatTime(time)}:00`, days: [...days].sort((a, b) => a - b) };
}

function saveError(error: unknown): string {
  return error instanceof NotificationsOffError
    ? 'Notifications are off for Lock In Mode. Turn them on in your phone’s settings, then try again.'
    : describeError(error);
}

/** The HUD is one line high: big letters in the phone's settings grow it only this much.
 * (Screen readers read it whole.) */
const BIGGEST = 1.2;

// --- the HUD -----------------------------------------------------------------------------

/** Level, XP bar, streak, settings: the game's status line at the top of Home. */
export function Hud() {
  const styles = useStyles();
  const palette = usePalette();
  const xp = useQuery({ queryKey: keys.xp, queryFn: getXp });
  const week = useQuery({ queryKey: keys.week, queryFn: getWeek });
  const [title, amount] = xp.data ? levelParts(xp.data) : ['Level', ''];
  return (
    <View style={styles.hud}>
      <View style={styles.levelBadge}>
        <Text style={styles.levelNumber}>{xp.data?.level ?? '·'}</Text>
      </View>
      <View
        style={styles.grow}
        accessible
        accessibilityLabel={xp.data ? levelLine(xp.data) : 'Lock In level'}
      >
        <View style={styles.hudLine}>
          <Text style={styles.hudTitle} numberOfLines={1} maxFontSizeMultiplier={BIGGEST}>
            {title}
          </Text>
          <Text style={styles.hudAmount} numberOfLines={1} maxFontSizeMultiplier={BIGGEST}>
            {amount}
          </Text>
        </View>
        <ProgressBar value={xp.data ? levelShare(xp.data) : 0} tone="gold" />
      </View>
      <View
        style={styles.streakChip}
        accessible
        accessibilityLabel={`${week.data?.streak ?? 0}-week streak`}
      >
        <Flame palette={palette} />
        <Text style={styles.streakNumber}>{week.data?.streak ?? 0}</Text>
      </View>
      <Spot name="settings">
        <IconButton label="Settings" onPress={() => router.push('/settings')}>
          <GearIcon />
        </IconButton>
      </Spot>
    </View>
  );
}

function Flame({ palette, size = 18 }: { palette: Palette; size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      <Path
        d="M12 2c1 4 6 6 6 12a6 6 0 0 1-12 0c0-3 2-5 3-7 1 2 2 3 3 4 0-3 0-6 0-9z"
        fill={palette.gold}
        stroke={palette.dark ? '#000000' : palette.outline}
        strokeWidth={1.5}
      />
    </Svg>
  );
}

// --- the world ---------------------------------------------------------------------------

/** The character's place. A placeholder figure until the model sheet is approved; it
 * rests, it never decays (character-bible.md). Speaks the next step; the streak line
 * runs along the bottom. */
export function WorldCard({ waiting = 0 }: { waiting?: number }) {
  const styles = useStyles();
  const palette = usePalette();
  const week = useQuery({ queryKey: keys.week, queryFn: getWeek });
  const buddy = useBuddy();
  const shown: Week | undefined = week.data ? { ...week.data, done: week.data.done + waiting } : undefined;
  const w = palette.world;
  const onTop = useIsFocused();
  const extra = shown ? (freezeLine(shown) ?? lastWeekLine(shown)) : null;
  // The buddy (ADR 0038). Switched off on the server, or not loaded and nothing saved:
  // the stand-in figure, as before.
  const b = buddy.data?.enabled ? buddy.data : null;
  const picking = !!b && !b.buddy;
  const mood = shown ? moodFor(shown) : 'ready';
  // Tap the buddy: the wardrobe (ADR 0045).
  const [dressing, setDressing] = useState(false);
  let figure: ReactNode = null;
  if (b?.buddy) {
    figure = (
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={figureLabel(b.buddy, mood)}
        accessibilityHint="Change the look"
        onPress={() => setDressing(true)}
      >
        <BuddyFigure art={artKey(b.buddy, b, mood)} width={FIGURE} sticker={palette.dark} look={b.look} paused={!onTop} />
      </Pressable>
    );
  } else if (!b && !buddy.isPending) {
    figure = (
      <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
        <Figure />
      </View>
    );
  }
  let bubble: string | null = null;
  if (picking) bubble = 'Who’s training with you?';
  else if (shown) bubble = b?.buddy ? moodLine(mood, shown) : bubbleLine(shown);
  return (
    <View style={[styles.world, { backgroundColor: w.sky }]}>
      <View style={[styles.sun, { backgroundColor: w.sun }]} />
      <View style={[styles.cloud, { backgroundColor: w.cloud }]} />
      <View style={[styles.cloudSmall, { backgroundColor: w.cloud }]} />
      <View style={[styles.hillBack, { backgroundColor: w.hillBack }]} />
      <View style={[styles.hillLeft, { backgroundColor: w.hill }]} />
      <View style={[styles.hillRight, { backgroundColor: w.hill }]} />
      {/* Above the strip, which has a second line on some weeks. */}
      {figure ? <View style={[styles.figure, extra ? styles.figureHigh : null]}>{figure}</View> : null}
      {picking && b ? <BuddyPick buddy={b} width={PICK} /> : null}
      {dressing && b?.buddy ? <WardrobeSheet buddy={b} who={b.buddy} onClose={() => setDressing(false)} /> : null}
      {bubble ? (
        <View style={styles.bubble}>
          <Text style={styles.bubbleText}>{bubble}</Text>
        </View>
      ) : null}
      {shown && !picking ? (
        <View style={styles.strip}>
          <Text style={styles.stripText}>{streakLine(shown)}</Text>
          {extra ? <Text style={styles.stripMuted}>{extra}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}

/** The buddy's width on the card, and each one's while picking (both fit side by side). */
const FIGURE = 112;
const PICK = 92;

/** The stand-in character: a simple figure in the orange tee (dark outline: the tee and
 * medium skin are too close in greyscale, ui-redesign.md). */
function Figure() {
  return (
    <Svg width={76} height={126} viewBox="0 0 70 120">
      <Path d="M30 6l6-6 3 8z" fill="#2B2118" />
      <Circle cx={35} cy={20} r={14} fill="#B9825F" />
      <Path d="M12 42L0 18M58 42l12-24" stroke="#B9825F" strokeWidth={8} strokeLinecap="round" />
      <Path d="M12 40c0-6 6-8 23-8s23 2 23 8l4 34H8z" fill="#E14705" stroke="#2B2118" strokeWidth={2} />
      <Rect x={13} y={74} width={44} height={34} rx={6} fill="#3A3330" />
      <Rect x={13} y={106} width={20} height={10} rx={4} fill="#FFF6E3" />
      <Rect x={37} y={106} width={20} height={10} rx={4} fill="#FFF6E3" />
      <Circle cx={35} cy={52} r={5} fill="#FFFFFF" />
    </Svg>
  );
}

// --- the tiles ---------------------------------------------------------------------------

const R = 25;
const ROUND = 2 * Math.PI * R;

/** `waiting`: workouts finished on this phone and not sent yet (offline, ADR 0033). A tap
 * opens "This week": fewer or more workouts, just this once (ADR 0055). */
export function WeekTile({ waiting = 0 }: { waiting?: number }) {
  const styles = useStyles();
  const palette = usePalette();
  const week = useQuery({ queryKey: keys.week, queryFn: getWeek });
  // Home's own plan, read only: was this week changed (ADR 0055)?
  const plan = useQuery({ queryKey: keys.plan, queryFn: getOrCreatePlan, enabled: false });
  if (!week.data) return <View style={[styles.tile, styles.tileWide]} />;
  const shown = { ...week.data, done: week.data.done + waiting };
  const of = Math.max(shown.planned ?? shown.keep_at, 1);
  const share = Math.min(shown.done / of, 1);
  const label = ringLabel(shown);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`This week: ${label}`}
      accessibilityHint="Opens this week, to change how many workouts fit"
      onPress={() => router.push('/this-week' as Href)}
      style={({ pressed }) => [styles.tile, styles.tileWide, pressed && styles.tileDown]}
    >
      <Svg width={58} height={58} viewBox="0 0 64 64" accessibilityLabel={label}>
        <Circle cx={32} cy={32} r={R} fill="none" stroke={palette.track} strokeWidth={10} />
        {share > 0 ? (
          <Circle
            cx={32}
            cy={32}
            r={R}
            fill="none"
            stroke={palette.brand}
            strokeWidth={10}
            strokeLinecap="round"
            strokeDasharray={`${share * ROUND} ${ROUND}`}
            transform="rotate(-90 32 32)"
          />
        ) : null}
        <SvgText x={32} y={38} textAnchor="middle" fontFamily={font.heavy} fontSize={17} fill={palette.text}>
          {`${shown.done}/${of}`}
        </SvgText>
      </Svg>
      <View style={styles.grow}>
        <Label>This week</Label>
        <Text style={styles.tileLine}>{label}</Text>
        <Text style={styles.tileLink}>{tileLink(plan.data?.plan.fitted_week)}</Text>
      </View>
    </Pressable>
  );
}

/** Every new best so far. A tap opens "Your progress" (ADR 0041): each lift, first → best. */
export function BestsTile() {
  const styles = useStyles();
  const bests = useQuery({ queryKey: keys.bests, queryFn: getBestsTotal });
  const total = bests.data ?? 0;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${total} ${bestsWord(total)}`}
      accessibilityHint="Opens your progress"
      onPress={() => router.push('/progress')}
      style={({ pressed }) => [styles.tile, styles.tileSmall, pressed && styles.tileDown]}
    >
      <Text style={styles.tileNumber}>{bests.data === undefined ? '–' : total}</Text>
      <Text style={styles.tileSmallText}>{bestsWord(total)}</Text>
      <Text style={styles.tileLink}>Progress ›</Text>
    </Pressable>
  );
}

/** All time: numbers that only go up (ADR 0053). One slim line, and nothing at all before
 * the first workout: a row of zeros says nothing. A workout still on this phone joins once
 * it's sent (unlike the ring): its workout, sets and week arrive together. A tap opens
 * them all, set by set (ADR 0056). */
export function LifetimeRow() {
  const styles = useStyles();
  const totals = useQuery({ queryKey: keys.totals, queryFn: getTotals });
  const shown = totals.data;
  if (!shown || shown.workouts === 0) return null;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={totalsLabel(shown)}
      accessibilityHint="Opens every workout you've done"
      onPress={() => router.push('/my-workouts' as Href)}
      style={({ pressed }) => [styles.lifetime, pressed && styles.tileDown]}
    >
      <Label>All time</Label>
      {totalsParts(shown).map(([value, word]) => (
        <View key={word} style={styles.lifetimePart}>
          <Text style={styles.lifetimeNumber}>{value}</Text>
          <Text style={styles.lifetimeWord}>{word}</Text>
        </View>
      ))}
    </Pressable>
  );
}

// --- the reminder ------------------------------------------------------------------------

export function ReminderSheet({
  visible,
  initial,
  onSave,
  onTurnOff,
  onClose,
  saving,
  error,
}: {
  visible: boolean;
  initial: Reminder;
  onSave: (reminder: Reminder) => void;
  onTurnOff?: () => void;
  onClose: () => void;
  saving: boolean;
  error: string | null;
}) {
  const styles = useStyles();
  const [time, setTime] = useState(() => parseTime(initial.at));
  const [days, setDays] = useState<number[]>(initial.days);
  const toggle = (day: number) =>
    setDays((now) => (now.includes(day) ? now.filter((d) => d !== day) : [...now, day]));
  return (
    <Sheet visible={visible} onClose={onClose}>
      <Title>Reminder</Title>
      <Body muted>One reminder on each day you pick. Change it or turn it off any time in Settings.</Body>
      <Gap size="s" />
      <Label>Time</Label>
      <View style={styles.row}>
        <OutlineButton title="−30 min" onPress={() => setTime((t) => stepTime(t, -1))} />
        <Text style={styles.time}>{formatTime(time)}</Text>
        <OutlineButton title="+30 min" onPress={() => setTime((t) => stepTime(t, 1))} />
      </View>
      <Label>Days</Label>
      <View style={styles.wrap}>
        {ALL_DAYS.map((day) => (
          <View key={day} style={styles.day}>
            <Choice label={dayName(day)} selected={days.includes(day)} onPress={() => toggle(day)} multi />
          </View>
        ))}
      </View>
      {error ? <Body>{error}</Body> : null}
      <LockInButton
        title="Save reminder"
        busy={saving}
        disabled={days.length === 0 || saving}
        onPress={() => onSave(toReminder(time, days))}
      />
      {onTurnOff ? <TextButton title="Turn the reminder off" onPress={onTurnOff} /> : null}
      <TextButton title="Cancel" onPress={onClose} />
    </Sheet>
  );
}

/** The plan's training days, as the default days for a reminder. */
function usePlanDays(): number[] {
  const plan = useQuery({ queryKey: keys.plan, queryFn: getOrCreatePlan });
  const days = [...new Set(plan.data?.plan.weekdays ?? [0, 2, 4])].sort((a, b) => a - b);
  return days.length > 0 ? days : [0, 2, 4];
}

/** Workout 1's finish screen (ADR 0034): their training days at the time they just
 * trained, one tap to accept. People who set a reminder stay the longest. */
export function ReminderOffer({ finishedAt }: { finishedAt: Date }) {
  if (!CAN_REMIND) return null; // the web app (ADR 0042): Settings says they come with the app
  return <ReminderOfferCard finishedAt={finishedAt} />;
}

function ReminderOfferCard({ finishedAt }: { finishedAt: Date }) {
  const styles = useStyles();
  const days = usePlanDays();
  const [suggested] = useState(() => toReminder(suggestTime(finishedAt), days));
  const [choice, setChoice] = useState<Reminder | null>(null);
  const [editing, setEditing] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const save = useSaveReminder();
  const reminder = choice ?? suggested;

  if (dismissed) return null;
  if (save.isSuccess) {
    return (
      <Card>
        <Label>Reminder on</Label>
        <Body>{reminderSummary(reminder)}. Change it any time in Settings.</Body>
      </Card>
    );
  }
  return (
    <Card>
      <Label>Make it a habit</Label>
      <Body>Want a reminder on your training days?</Body>
      <Body muted>{reminderSummary(reminder)}</Body>
      {save.error ? <Body>{saveError(save.error)}</Body> : null}
      <View style={styles.row}>
        <OutlineButton title="Remind me" disabled={save.isPending} onPress={() => save.mutate(reminder)} />
        <OutlineButton title="Change" disabled={save.isPending} onPress={() => setEditing(true)} />
      </View>
      <TextButton title="Not now" onPress={() => setDismissed(true)} />
      {editing ? (
        <ReminderSheet
          visible
          initial={reminder}
          saving={save.isPending}
          error={null}
          onClose={() => setEditing(false)}
          onSave={(picked) => {
            setChoice(picked);
            setEditing(false);
            save.mutate(picked);
          }}
        />
      ) : null}
    </Card>
  );
}

/** Settings' reminder rows: the reminder (change or turn off), and the sound check. */
export function ReminderRows() {
  return CAN_REMIND ? <PhoneReminderRows /> : <WebReminderRows />;
}

/** The web app (ADR 0042): no reminders, said plainly; the sound check still works. */
function WebReminderRows() {
  const [checking, setChecking] = useState(false);
  return (
    <>
      <Row title="Reminders" value="Come with the app" />
      <Row title="Sound check" value="Rest beep" onPress={() => setChecking(true)} last />
      {checking ? <SoundCheckSheet onClose={() => setChecking(false)} /> : null}
    </>
  );
}

function PhoneReminderRows() {
  const me = useMe();
  const days = usePlanDays();
  const save = useSaveReminder();
  const [editing, setEditing] = useState(false);
  const [checking, setChecking] = useState(false);
  const [openedAt] = useState(() => new Date());
  const current = me.data?.reminder ?? null;

  return (
    <>
      <Row
        title={current ? 'Change the reminder' : 'Set a reminder'}
        value={current ? reminderSummary(current) : 'Off'}
        onPress={() => setEditing(true)}
      />
      <Row title="Sound check" value="Rest beep" onPress={() => setChecking(true)} last />
      {editing ? (
        <ReminderSheet
          visible
          initial={current ?? toReminder(suggestTime(openedAt), days)}
          saving={save.isPending}
          error={save.error ? saveError(save.error) : null}
          onClose={() => setEditing(false)}
          onSave={(reminder) => save.mutate(reminder, { onSuccess: () => setEditing(false) })}
          onTurnOff={current ? () => save.mutate(null, { onSuccess: () => setEditing(false) }) : undefined}
        />
      ) : null}
      {checking ? <SoundCheckSheet onClose={() => setChecking(false)} /> : null}
    </>
  );
}

/** Plays the rest beep now and says whether its sound is ready, to find out why a phone
 * stays quiet (ADR 0034). */
function SoundCheckSheet({ onClose }: { onClose: () => void }) {
  const sound = useSoundCheck();
  const [played, setPlayed] = useState(false);
  return (
    <Sheet visible onClose={onClose}>
      <Title>Sound check</Title>
      <Body>Tap play: you should hear the rest beep and feel a buzz.</Body>
      <Body muted>{sound.loaded ? 'Sound ready.' : 'Getting the sound ready…'}</Body>
      <LockInButton
        title="Play the beep"
        onPress={() => {
          sound.play();
          setPlayed(true);
        }}
      />
      {played ? (
        <Body muted>
          Didn’t hear it? The beep uses the media volume, not the ringer: press volume up while it plays. With
          Bluetooth headphones connected, it plays in them.
        </Body>
      ) : null}
      <TextButton title="Close" onPress={onClose} />
    </Sheet>
  );
}

const useStyles = makeStyles((p) => ({
  grow: { flex: 1 },
  hud: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  levelBadge: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: p.button,
    borderBottomWidth: 4,
    borderBottomColor: p.buttonLip,
    alignItems: 'center',
    justifyContent: 'center',
  },
  levelNumber: { fontFamily: font.heavy, color: p.onButton, fontSize: 18 },
  hudLine: { flexDirection: 'row', justifyContent: 'space-between', gap: 6, marginBottom: 5 },
  hudTitle: { flexShrink: 1, fontFamily: font.bold, color: p.text, fontSize: 12 },
  hudAmount: { fontFamily: font.bold, color: p.muted, fontSize: 12 },
  streakChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: p.card,
    borderColor: p.edge,
    borderWidth: 2,
    borderBottomWidth: 4,
    borderRadius: 14,
    paddingVertical: 6,
    paddingHorizontal: 10,
  },
  streakNumber: { fontFamily: font.heavy, color: p.text, fontSize: 15 },
  world: {
    height: 256,
    borderRadius: 24,
    overflow: 'hidden',
    borderWidth: 2,
    borderBottomWidth: 5,
    borderColor: p.edge,
  },
  sun: { position: 'absolute', left: 28, top: 26, width: 68, height: 68, borderRadius: 34 },
  cloud: { position: 'absolute', left: 190, top: 44, width: 80, height: 22, borderRadius: 11 },
  cloudSmall: { position: 'absolute', left: 232, top: 32, width: 44, height: 28, borderRadius: 14 },
  hillBack: { position: 'absolute', left: -30, right: -30, bottom: -70, height: 150, borderRadius: 400 },
  hillLeft: { position: 'absolute', left: -60, width: 300, bottom: -92, height: 150, borderRadius: 400 },
  hillRight: { position: 'absolute', right: -60, width: 300, bottom: -102, height: 150, borderRadius: 400 },
  figure: { position: 'absolute', alignSelf: 'center', bottom: 30 },
  figureHigh: { bottom: 48 },
  bubble: {
    position: 'absolute',
    right: 12,
    top: 14,
    maxWidth: '55%',
    backgroundColor: '#FFF6E3',
    borderColor: '#2B2118',
    borderWidth: 2,
    borderRadius: 14,
    borderBottomRightRadius: 4,
    paddingVertical: 6,
    paddingHorizontal: 10,
  },
  bubbleText: { fontFamily: font.bold, color: '#2B2118', fontSize: 13 },
  strip: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(43, 33, 24, 0.82)',
    paddingVertical: 7,
    paddingHorizontal: 12,
  },
  stripText: { fontFamily: font.bold, color: '#FFE9BD', fontSize: 13 },
  stripMuted: { fontFamily: font.regular, color: '#F3D9A4', fontSize: 12, marginTop: 1 },
  tiles: { flexDirection: 'row', gap: 10 },
  tile: {
    ...chunky,
    backgroundColor: p.card,
    borderColor: p.keyEdge,
    borderRadius: 20,
    padding: 12,
    minHeight: 84,
  },
  tileWide: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 10 },
  tileSmall: { flex: 1, alignItems: 'center', justifyContent: 'center' },
  tileLine: { fontFamily: font.bold, color: p.text, fontSize: 15, marginTop: 2 },
  tileNumber: { fontFamily: font.heavy, color: p.goldText, fontSize: 30 },
  tileSmallText: { fontFamily: font.bold, color: p.muted, fontSize: 12, marginTop: 4 },
  tileLink: { fontFamily: font.bold, color: p.linkText, fontSize: 13, marginTop: 4 },
  lifetime: {
    ...chunky,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
    minHeight: 48,
    backgroundColor: p.card,
    borderColor: p.keyEdge,
    borderRadius: 16,
    paddingHorizontal: 14,
    paddingVertical: 8,
  },
  lifetimePart: { alignItems: 'center', flexShrink: 1 },
  lifetimeNumber: { fontFamily: font.heavy, color: p.text, fontSize: 17 },
  lifetimeWord: { fontFamily: font.bold, color: p.muted, fontSize: 12, textAlign: 'center' },
  tileDown: { borderBottomWidth: 2, marginTop: 3 },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginVertical: 8 },
  time: { fontFamily: font.heavy, color: p.text, fontSize: 30 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 },
  day: { minWidth: '30%', flexGrow: 1 },
}));

/** The tiles side by side. */
export function Tiles({ waiting = 0 }: { waiting?: number }) {
  const styles = useStyles();
  return (
    <View style={styles.tiles}>
      <Spot name="week" grow={1.7}>
        <WeekTile waiting={waiting} />
      </Spot>
      <BestsTile />
    </View>
  );
}

