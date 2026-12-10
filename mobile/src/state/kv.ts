/**
 * The app's small key-value store: the saved query cache, the workout journal, feel
 * settings (ADR 0033, 0036). On phones it's expo-sqlite's kv-store. The web app uses
 * kv.web.ts (ADR 0042): expo-sqlite in a browser needs special cross-origin headers and a
 * WebAssembly database, far more than a few small saved values need.
 * Unity: PlayerPrefs, with a different backend per platform.
 */
export { default } from 'expo-sqlite/kv-store';
