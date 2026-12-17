/**
 * The buddy's wardrobe (ADR 0045): band and tee colours, opened by tapping the buddy on Home
 * or from Settings. Every colour can be tried on: the preview wears it at once. Saving needs
 * the colour unlocked (the usual look, a colour earned with a stage, or Lock In Pro); for a
 * locked one the sheet says how to get it, plainly, and offers the Pro screen. No "missing
 * out" words, no countdowns.
 * .NET: a dialog bound to a draft copy of the look; Save commits it, Close drops it.
 */
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { type Href, router } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { type Buddy, type BuddyChoice, dressBuddy } from '@/api/endpoints';
import { describeError } from '@/api/problem';
import {
  BANDS,
  bandWord,
  itemTag,
  type Look,
  lockedLine,
  sameLook,
  TEES,
  USUAL,
  type WardrobeItem,
} from '@/features/buddy/look';
import { artKey, buddyName } from '@/features/buddy/words';
import { useOnline } from '@/state/online';
import { keys } from '@/state/startup';
import { BuddyFigure } from '@/ui/buddy';
import { Body, Heading, Label, LockInButton, Sheet, TextButton } from '@/ui/kit';
import { font, makeStyles, usePalette } from '@/ui/theme';

const PREVIEW = 132;

export function WardrobeSheet({ buddy, who, onClose }: { buddy: Buddy; who: BuddyChoice; onClose: () => void }) {
  const styles = useStyles();
  const palette = usePalette();
  const online = useOnline();
  const queryClient = useQueryClient();
  const worn = buddy.look ?? USUAL;
  const [draft, setDraft] = useState<Look>(worn);
  const save = useMutation({
    mutationFn: (look: Look) => dressBuddy(look),
    onSuccess: (updated) => {
      queryClient.setQueryData(keys.buddy, updated);
      onClose();
    },
  });
  const locked = lockedLine(buddy, draft);
  const changed = !sameLook(draft, worn);
  return (
    <Sheet visible onClose={onClose}>
      <Heading>{`${buddyName(who)}’s look`}</Heading>
      <View style={styles.preview}>
        <BuddyFigure
          art={artKey(who, buddy, 'ready')}
          width={PREVIEW}
          look={draft}
          sticker={palette.dark}
          label={`${buddyName(who)} trying it on`}
        />
      </View>

      <Label>{bandWord(who)}</Label>
      <Swatches
        items={buddy.wardrobe.bands}
        paint={(id) => BANDS[id as Look['band']]}
        picked={draft.band}
        kind={bandWord(who).toLowerCase()}
        onPick={(id) => setDraft({ ...draft, band: id as Look['band'] })}
      />
      <Label>Tee</Label>
      <Swatches
        items={buddy.wardrobe.tees}
        paint={(id) => TEES[id as Look['tee']]}
        picked={draft.tee}
        kind="tee"
        onPick={(id) => setDraft({ ...draft, tee: id as Look['tee'] })}
      />

      {locked ? (
        <>
          <Body muted>{locked}</Body>
          <LockInButton
            title="See Lock In Pro ›"
            onPress={() => {
              onClose();
              router.push('/lock-in-pro?from=pro_feature' as Href);
            }}
          />
        </>
      ) : (
        <LockInButton
          title="Wear this"
          onPress={() => save.mutate(draft)}
          disabled={!changed || !online}
          busy={save.isPending}
        />
      )}
      {!online && !locked ? <Body muted>Saving a look needs a connection.</Body> : null}
      {save.isError ? <Body>{describeError(save.error)}</Body> : null}
      {!sameLook(draft, USUAL) ? <TextButton title="Back to the usual look" onPress={() => setDraft(USUAL)} /> : null}
      <TextButton title="Close" onPress={onClose} />
    </Sheet>
  );
}

function Swatches({
  items,
  paint,
  picked,
  kind,
  onPick,
}: {
  items: WardrobeItem[];
  paint: (id: string) => { name: string; main: string };
  picked: string;
  kind: string;
  onPick: (id: string) => void;
}) {
  const styles = useStyles();
  return (
    <View style={styles.row}>
      {items.map((item) => {
        const { name, main } = paint(item.id);
        const tag = itemTag(item);
        const selected = item.id === picked;
        return (
          <Pressable
            key={item.id}
            accessibilityRole="button"
            accessibilityLabel={`${name} ${kind}${tag ? `, ${tag}` : ''}`}
            accessibilityState={{ selected }}
            onPress={() => onPick(item.id)}
            style={styles.swatch}
          >
            <View style={[styles.ring, selected && styles.ringOn]}>
              <View style={[styles.dot, { backgroundColor: main }]} />
            </View>
            <Text style={styles.name}>{name}</Text>
            <Text style={[styles.tag, !tag && styles.hidden]}>{tag ?? ' '}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles((p) => ({
  preview: { alignItems: 'center', paddingVertical: 4 },
  // Six colours on one row on a small phone (320 pt wide).
  row: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 6 },
  swatch: { alignItems: 'center', width: '16%' },
  ring: { width: 44, height: 44, borderRadius: 22, borderWidth: 3, borderColor: 'transparent', padding: 3 },
  ringOn: { borderColor: p.text },
  // Dark tees vanish on black without a light edge.
  dot: { flex: 1, borderRadius: 19, borderWidth: 2, borderColor: p.dark ? p.muted : p.outline },
  name: { fontFamily: font.bold, color: p.text, fontSize: 12, marginTop: 2 },
  tag: { fontFamily: font.bold, color: p.muted, fontSize: 10, lineHeight: 12, textAlign: 'center' },
  hidden: { opacity: 0 },
}));
