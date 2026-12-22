/** The one file that talks to the Google library (ADR 0051), with the library faked. */
const CODES = {
  PLAY_SERVICES_NOT_AVAILABLE: 'PLAY_SERVICES_NOT_AVAILABLE',
  DEVELOPER_ERROR: 'DEVELOPER_ERROR',
  ONE_TAP_START_FAILED: 'ONE_TAP_START_FAILED',
};

const mockCalls = {
  configure: jest.fn(),
  checkPlayServices: jest.fn(),
  presentExplicitSignIn: jest.fn(),
  signOut: jest.fn(),
};
const mockLoaded = jest.fn();
let mockExpoGo = false;
let mockBroken = false;

jest.mock('expo', () => ({ isRunningInExpoGo: () => mockExpoGo }));
jest.mock('react-native-nitro-google-signin', () => {
  mockLoaded();
  if (mockBroken) throw new Error('NitroModules are not supported in your current environment!');
  return {
    GoogleOneTapSignIn: mockCalls,
    isSuccessResponse: (r: { type: string }) => r.type === 'success',
    isCancelledResponse: (r: { type: string }) => r.type === 'cancelled',
    isErrorWithCode: (e: object) => 'code' in e,
    statusCodes: CODES,
  };
});

/** A fresh copy of the file: it looks for the library once and remembers. */
function fresh(): typeof import('./google') {
  let file: typeof import('./google') | undefined;
  jest.isolateModules(() => {
    file = jest.requireActual<typeof import('./google')>('./google');
    file.googleHere(); // looks for the library now, inside this fresh copy
  });
  if (!file) throw new Error('not loaded');
  return file;
}

beforeEach(() => {
  jest.resetAllMocks();
  mockExpoGo = false;
  mockBroken = false;
});

/** isolateModules gives the file its own Platform, so tell that copy which phone it is. */
function onPhone(os: 'android' | 'ios') {
  jest.doMock('react-native', () => ({ Platform: { OS: os } }));
  return fresh();
}

it('is there on an Android build', () => {
  expect(onPhone('android').googleHere()).toBe(true);
});

it('isn’t there on iPhone or in Expo Go, and the library is never even loaded', () => {
  expect(onPhone('ios').googleHere()).toBe(false);
  mockExpoGo = true;
  expect(onPhone('android').googleHere()).toBe(false);
  expect(mockLoaded).not.toHaveBeenCalled();
});

it('an app built before the library was added carries on without the button', async () => {
  mockBroken = true;
  const file = onPhone('android');
  expect(file.googleHere()).toBe(false);
  await expect(file.askGoogle('web.id')).rejects.toBeInstanceOf(file.GoogleProblem);
  await expect(file.forgetGoogle()).resolves.toBeUndefined();
});

it('asks with the server’s client id and hands back Google’s token', async () => {
  mockCalls.presentExplicitSignIn.mockResolvedValue({ type: 'success', data: { idToken: 'signed-by-google' } });

  expect(await onPhone('android').askGoogle('web.id')).toBe('signed-by-google');

  expect(mockCalls.configure).toHaveBeenCalledWith({ webClientId: 'web.id' });
  expect(mockCalls.checkPlayServices).toHaveBeenCalled();
});

it('closing the picker is not an error', async () => {
  mockCalls.presentExplicitSignIn.mockResolvedValue({ type: 'cancelled', data: null });
  expect(await onPhone('android').askGoogle('web.id')).toBeNull();
});

it.each([
  ['PLAY_SERVICES_NOT_AVAILABLE', /Play services/],
  ['DEVELOPER_ERROR', /isn’t set up for this app build/],
  ['ONE_TAP_START_FAILED', /didn’t work/],
])('%s has its own words', async (code, words) => {
  mockCalls.presentExplicitSignIn.mockRejectedValue(Object.assign(new Error('native'), { code }));
  await expect(onPhone('android').askGoogle('web.id')).rejects.toThrow(words);
});

it('no Google account on the phone says how to add one', async () => {
  mockCalls.presentExplicitSignIn.mockResolvedValue({ type: 'noSavedCredentialFound', data: null });
  await expect(onPhone('android').askGoogle('web.id')).rejects.toThrow(/No Google account on this phone/);
});

it('forgetting the Google account never fails', async () => {
  mockCalls.signOut.mockRejectedValue(new Error('SIGN_OUT_FAILED'));
  await expect(onPhone('android').forgetGoogle()).resolves.toBeUndefined();
  expect(mockCalls.signOut).toHaveBeenCalled();
});
