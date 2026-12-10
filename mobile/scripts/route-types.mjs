// Regenerates Expo Router's list of screens (.expo/types/router.d.ts) before the type
// check, so `npm run typecheck` checks every router.push against the screens that exist
// NOW (ADR 0042). Without it the list is whatever `npx expo start` last wrote: a new
// screen fails the check on one machine (stale list) and passes on another (no list).
//
// Expo writes the list when its dev server starts, so this starts it on a spare port
// without the network, waits for a fresh list, and stops it. About 10 seconds.
// .NET: like a source generator that must run before the compiler.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const LIST = path.join(ROOT, '.expo', 'types', 'router.d.ts');
const TIMEOUT_MS = 120_000;

const startedAt = Date.now();
const fresh = () => {
  try {
    return fs.statSync(LIST).mtimeMs >= startedAt - 1000;
  } catch {
    return false;
  }
};

const expo = spawn('npx', ['expo', 'start', '--offline', '--port', '8099'], {
  cwd: ROOT,
  env: { ...process.env, CI: '1', EXPO_OFFLINE: '1', EXPO_NO_TELEMETRY: '1' },
  stdio: 'ignore',
  detached: true, // its own process group, so Metro's children stop with it
});

function stop(code, message) {
  try {
    process.kill(-expo.pid, 'SIGTERM');
  } catch {
    // already gone
  }
  if (message) console[code === 0 ? 'log' : 'error'](message);
  process.exit(code);
}

expo.on('exit', () => {
  if (!fresh()) stop(1, 'Expo stopped before writing the screen list (.expo/types/router.d.ts).');
});

const timer = setInterval(() => {
  if (fresh()) {
    clearInterval(timer);
    // A moment more: the list is written in one go, but let the file settle.
    setTimeout(() => stop(0, 'Screen list up to date (.expo/types/router.d.ts).'), 500);
  } else if (Date.now() - startedAt > TIMEOUT_MS) {
    clearInterval(timer);
    stop(1, 'Timed out waiting for Expo to write the screen list.');
  }
}, 250);
