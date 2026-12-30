/**
 * "/how-it-works": every feature, where it is and what it does (ADR 0061). From Settings.
 * The words live in features/tour/words.ts; "Show me" opens the screen itself.
 */
import { type Href, router } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { GUIDE } from '@/features/tour/words';
import { showToursAgain } from '@/state/tours';
import { BackButton, Body, Card, Heading, Label, OutlineButton, Screen, Title } from '@/ui/kit';

export default function HowItWorks() {
  return (
    <Screen
      header={
        <View style={styles.header}>
          <BackButton onPress={() => router.back()} />
          <View style={styles.grow}>
            <Title>How the app works</Title>
          </View>
        </View>
      }
    >
      <OutlineButton
        title="Show the tour again"
        onPress={() => {
          showToursAgain();
          router.dismissTo('/plan');
        }}
      />
      {GUIDE.map((part) => (
        <View key={part.title} style={styles.part}>
          <Label>{part.title}</Label>
          {part.topics.map((topic) => (
            <Card key={topic.name}>
              <Heading>{topic.name}</Heading>
              <Body>{topic.what}</Body>
              {topic.pro && topic.pro !== 'Pro' ? <Body muted>{topic.pro}</Body> : null}
              <Body muted>{`Where: ${topic.where}${topic.pro === 'Pro' ? ' · Lock In Pro' : ''}`}</Body>
              {topic.to ? <OutlineButton title="Show me ›" onPress={() => router.push(topic.to as Href)} /> : null}
            </Card>
          ))}
        </View>
      ))}
    </Screen>
  );
}

const styles = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  grow: { flex: 1 },
  part: { gap: 10 },
});
