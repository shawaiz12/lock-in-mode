/** The web app's storage (ADR 0042), run here against a fake localStorage. */
import * as vault from '@/api/vault.web';
import Storage from '@/state/kv.web';

const items = new Map<string, string>();
let blocked = false;
const fake = {
  getItem: (k: string) => {
    if (blocked) throw new Error('SecurityError');
    return items.get(k) ?? null;
  },
  setItem: (k: string, v: string) => {
    if (blocked) throw new Error('QuotaExceededError');
    items.set(k, v);
  },
  removeItem: (k: string) => {
    if (blocked) throw new Error('SecurityError');
    items.delete(k);
  },
};

beforeAll(() => {
  Object.defineProperty(globalThis, 'window', { value: globalThis, configurable: true });
  Object.defineProperty(globalThis, 'localStorage', { value: fake, configurable: true });
});

beforeEach(() => {
  items.clear();
  blocked = false;
});

it('kv: the same sync and async calls as the phone’s store', async () => {
  Storage.setItemSync('a', '1');
  expect(Storage.getItemSync('a')).toBe('1');
  await Storage.setItem('b', '2');
  expect(await Storage.getItem('b')).toBe('2');
  expect(Storage.removeItemSync('a')).toBe(true);
  expect(Storage.removeItemSync('a')).toBe(false);
  await Storage.removeItem('b');
  expect(Storage.getItemSync('b')).toBeNull();
});

it('kv: blocked storage is empty, never a crash', () => {
  blocked = true;
  expect(() => Storage.setItemSync('a', '1')).not.toThrow();
  expect(Storage.getItemSync('a')).toBeNull();
});

it('vault: keeps the sign-in, and a failed save is never silent', async () => {
  await vault.setItemAsync('lockin.session', '{"x":1}');
  expect(await vault.getItemAsync('lockin.session')).toBe('{"x":1}');
  await vault.deleteItemAsync('lockin.session');
  expect(await vault.getItemAsync('lockin.session')).toBeNull();

  blocked = true;
  await expect(vault.setItemAsync('lockin.session', 'x')).rejects.toThrow();
  expect(await vault.getItemAsync('lockin.session')).toBeNull();
});
