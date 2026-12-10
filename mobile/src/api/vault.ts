/**
 * Where the sign-in is kept (ADR 0042 split it by platform). On phones: the OS's
 * encrypted storage (Keychain / Keystore) through expo-secure-store. The web app uses
 * vault.web.ts instead: Metro picks a `.web.ts` file over this one when it builds for
 * browsers. .NET: like registering a different IDataProtector per platform.
 */
export { deleteItemAsync, getItemAsync, setItemAsync } from 'expo-secure-store';
