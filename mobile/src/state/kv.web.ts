/**
 * The web app's key-value store (ADR 0042): localStorage, with the same sync and async
 * calls as expo-sqlite's kv-store (state/kv.ts). Writes that fail (storage full or
 * blocked) are dropped quietly: these are caches and settings, and the server keeps the
 * real record. The workout journal is the exception that matters, and it retries.
 */
function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // full or blocked
  }
}

function remove(key: string): boolean {
  try {
    const had = window.localStorage.getItem(key) !== null;
    window.localStorage.removeItem(key);
    return had;
  } catch {
    return false;
  }
}

const Storage = {
  getItemSync: read,
  setItemSync: write,
  removeItemSync: remove,
  getItem: async (key: string): Promise<string | null> => read(key),
  setItem: async (key: string, value: string): Promise<void> => write(key, value),
  removeItem: async (key: string): Promise<void> => {
    remove(key);
  },
};

export default Storage;
