/**
 * The web app's sign-in store (ADR 0042). Browsers have no Keychain, so the tokens live
 * in localStorage, readable by this site's own scripts only. That's why the web app is
 * served with a strict Content-Security-Policy (no inline or foreign scripts: see
 * backend/vercel.json), the defence against a script that would read them.
 * Same three calls as expo-secure-store, so tokens.ts doesn't know the difference.
 */
export async function getItemAsync(key: string): Promise<string | null> {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null; // storage blocked (private mode, settings): signed out, not a crash
  }
}

export async function setItemAsync(key: string, value: string): Promise<void> {
  window.localStorage.setItem(key, value); // a failure must surface: the sign-in wasn't kept
}

export async function deleteItemAsync(key: string): Promise<void> {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // nothing kept, nothing to delete
  }
}
