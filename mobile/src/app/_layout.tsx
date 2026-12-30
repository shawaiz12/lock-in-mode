/**
 * The root of the app: shared services, then the navigator.
 *
 * Expo Router turns files in src/app/ into screens: src/app/plan.tsx is "/plan".
 * .NET: like Razor Pages' folder routing; this file is Program.cs + the main layout.
 *
 * Only ONE group of screens is unlocked at a time, from `useStartup().stage`
 * (src/state/startup.ts). When the stage changes (onboarding saved, safety check done),
 * the locked screen disappears and Expo Router moves the person to the open one: no
 * screen ever has to remember to navigate after saving.
 *
 * Offline (ADR 0033): the query cache is saved on the phone and read back at launch
 * (PersistQueryClientProvider, src/state/persist.ts), the workout in progress lives in
 * the journal (src/state/journal.tsx), and expo-network tells both when the phone is
 * online (src/state/online.ts).
 */
import { useFonts } from '@expo-google-fonts/rubik';
import { type QueryClient, useQueryClient } from '@tanstack/react-query';
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client';
import { Stack } from 'expo-router';
import Storage from '@/state/kv';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { type ReactNode, useEffect, useState } from 'react';
import { Platform } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { deleteSet, finishSession, logSet, startSession } from '@/api/endpoints';
import { secureTokenStore } from '@/api/tokens';
import type { HomeScreenAsk } from '@/features/web/install';
import type { Journal } from '@/features/offline/journal';
import { createJournalStore, JournalProvider } from '@/state/journal';
import { watchConnection } from '@/state/online';
import { showRemindersInTheApp } from '@/state/reminders';
import { persistOptions } from '@/state/persist';
import { keys, makeQueryClient, useStartup } from '@/state/startup';
import { homeScreenAskHere, startWebApp } from '@/state/web-app';
import { HomeScreenGate } from '@/ui/install';
import { font, FONT_FILES, usePalette } from '@/ui/theme';

watchConnection();
showRemindersInTheApp();
startWebApp(); // the web app only (ADR 0042): offline worker, install prompt

/** "Continue in Safari anyway" was tapped on this browser (ADR 0042). */
const BROWSER_OK_KEY = 'lockin.browser-ok';

export default function RootLayout() {
  // One cache for the app's whole life (useState keeps it across redraws).
  const [queryClient] = useState(makeQueryClient);
  // Rubik first (a moment, from the app itself); if a font fails, the phone's own font.
  const [fontsLoaded, fontError] = useFonts(FONT_FILES);
  const palette = usePalette();
  useEffect(() => {
    // The colour behind every screen (seen during transitions), light or dark.
    try {
      SystemUI.setBackgroundColorAsync(palette.ground).catch(() => {});
    } catch {
      // not available here (tests): the screens have their own background anyway
    }
  }, [palette.ground]);
  if (!fontsLoaded && !fontError) return null;
  return (
    <SafeAreaProvider>
      <PersistQueryClientProvider client={queryClient} persistOptions={persistOptions}>
        <Journals>
          <StatusBar style={palette.dark ? 'light' : 'dark'} />
          <HomeScreenFirst>
            <Navigator />
          </HomeScreenFirst>
        </Journals>
      </PersistQueryClientProvider>
    </SafeAreaProvider>
  );
}

/** The web app on an iPhone browser tab (ADR 0042): ask for the Home Screen before the
 * app starts, so no guest account is made in a tab that's about to be left behind.
 * Someone already signed in here, or who chose to stay in Safari, carries straight on.
 * Phones, Android and computers: always straight on. */
function HomeScreenFirst({ children }: { children: ReactNode }) {
  const [ask, setAsk] = useState<HomeScreenAsk | 'checking'>(() =>
    Platform.OS === 'web' && homeScreenAskHere() !== 'none' ? 'checking' : 'none',
  );
  useEffect(() => {
    if (ask !== 'checking') return;
    let live = true;
    secureTokenStore
      .load()
      .catch(() => null)
      .then((tokens) => {
        if (!live) return;
        const stayed = Storage.getItemSync(BROWSER_OK_KEY) !== null;
        setAsk(tokens || stayed ? 'none' : homeScreenAskHere());
      });
    return () => {
      live = false;
    };
  }, [ask]);
  if (ask === 'checking') return null;
  if (ask !== 'none') {
    return (
      <HomeScreenGate
        ask={ask}
        onContinue={() => {
          Storage.setItemSync(BROWSER_OK_KEY, '1');
          setAsk('none');
        }}
      />
    );
  }
  return children;
}

/** What the server says changed once the journal's start or finish arrives. */
function refresh(queryClient: QueryClient, before: Journal | null, after: Journal | null) {
  if (!after) return;
  if (after.sessionId && !before?.sessionId) {
    void queryClient.invalidateQueries({ queryKey: keys.openSession });
  }
  if (after.done && !before?.done) {
    void queryClient.invalidateQueries({ queryKey: keys.plan });
    void queryClient.invalidateQueries({ queryKey: keys.openSession });
    void queryClient.invalidateQueries({ queryKey: keys.workout(after.workoutId) });
    void queryClient.invalidateQueries({ queryKey: keys.week });
    void queryClient.invalidateQueries({ queryKey: keys.xp });
    void queryClient.invalidateQueries({ queryKey: keys.muscles });
    void queryClient.invalidateQueries({ queryKey: keys.bests });
    void queryClient.invalidateQueries({ queryKey: keys.totals });
    void queryClient.invalidateQueries({ queryKey: keys.buddy });
    void queryClient.invalidateQueries({ queryKey: keys.history }); // and each lift, the blocks
    void queryClient.invalidateQueries({ queryKey: keys.tracks }); // a step may be earned
  }
}

/** The journal of the workout in progress, for the whole app, sending in the background. */
function Journals({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [store] = useState(() =>
    createJournalStore({
      storage: Storage,
      api: { start: startSession, logSet, deleteSet, finish: finishSession },
      onChange: (before, after) => refresh(queryClient, before, after),
    }),
  );
  useEffect(() => store.attach(), [store]);
  return <JournalProvider store={store}>{children}</JournalProvider>;
}

function Navigator() {
  const { stage } = useStartup();
  const palette = usePalette();
  const waiting = stage === 'loading' || stage === 'error' || stage === 'offline';
  return (
    <Stack
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: palette.ground },
        headerStyle: { backgroundColor: palette.ground },
        headerTintColor: palette.text,
        headerShadowVisible: false,
        headerTitleStyle: { fontFamily: font.heavy },
        animation: 'fade',
      }}
    >
      <Stack.Protected guard={waiting}>
        <Stack.Screen name="index" />
      </Stack.Protected>
      <Stack.Protected guard={stage === 'onboarding'}>
        <Stack.Screen name="onboarding" />
      </Stack.Protected>
      <Stack.Protected guard={stage === 'safety'}>
        <Stack.Screen name="safety" />
      </Stack.Protected>
      <Stack.Protected guard={stage === 'pact'}>
        <Stack.Screen name="pact" />
      </Stack.Protected>
      {/* Onboarding's first screen and Settings both lead here (ADR 0042). While the move
          runs, the stage is "loading", so this closes by itself and the new account's
          screen opens. */}
      <Stack.Protected guard={stage === 'onboarding' || stage === 'plan'}>
        <Stack.Screen name="i-have-a-code" options={{ animation: 'slide_from_right' }} />
      </Stack.Protected>
      <Stack.Protected guard={stage === 'plan'}>
        <Stack.Screen name="plan" />
        <Stack.Screen name="settings" options={{ animation: 'slide_from_right' }} />
        {/* Names longer than "plan": once a group unlocks, Expo Router opens its SHORTEST
            route name first, and Home must be the one (a "pro" route opened instead). */}
        <Stack.Screen name="lock-in-pro" options={{ animation: 'slide_from_bottom' }} />
        <Stack.Screen name="move-to-another-phone" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="change-my-answers" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="how-it-works" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="this-week" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="focus-block" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="my-split" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="build-my-split" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="skill-tracks" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="my-finishers" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="my-workouts/index" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="my-workouts/[id]" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="progress/index" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen name="progress/[id]" options={{ animation: 'slide_from_right' }} />
        <Stack.Screen
          name="workout/[id]/index"
          options={{ headerShown: true, title: '', animation: 'slide_from_right' }}
        />
        {/* A stray swipe shouldn't throw away what they changed: the back key asks first. */}
        <Stack.Screen name="workout/[id]/edit" options={{ animation: 'slide_from_right', gestureEnabled: false }} />
        {/* The player has its own "Leave" button; a stray swipe mid-set shouldn't leave. */}
        <Stack.Screen
          name="workout/[id]/play"
          options={{ animation: 'slide_from_bottom', gestureEnabled: false }}
        />
      </Stack.Protected>
    </Stack>
  );
}
