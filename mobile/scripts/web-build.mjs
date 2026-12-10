// Builds the web app (ADR 0042) into a folder the API serves at /app:
//
//   npm run web:build                    -> ../backend/web_app  (what CI deploys)
//   npm run web:build -- /tmp/web-check  -> anywhere else (CI's build check)
//
// Then stamps the offline worker (sw.js) with a fingerprint of this build's app page, so
// every deploy that changes the app gets a new worker and phones drop the old copy.
// .NET: like `dotnet publish` plus a step that versions the service worker.
import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const out = path.resolve(ROOT, process.argv[2] ?? '../backend/web_app');

fs.rmSync(out, { recursive: true, force: true });
execFileSync('npx', ['expo', 'export', '--platform', 'web', '--output-dir', out], {
  cwd: ROOT,
  stdio: 'inherit',
  env: { ...process.env, EXPO_NO_TELEMETRY: '1' },
});

// Vercel never uploads folders named node_modules, and Expo puts the fonts in one
// (assets/node_modules/@expo-google-fonts/...). Move it, and point the code at the new
// place: the same build always gets the same result, so cache-by-name stays right.
const FROM = '/app/assets/node_modules/';
const TO = '/app/assets/vendor/';
const moved = path.join(out, 'assets', 'node_modules');
if (fs.existsSync(moved)) {
  fs.renameSync(moved, path.join(out, 'assets', 'vendor'));
  for (const file of allFiles(out).filter((f) => /\.(js|html|css|json)$/.test(f))) {
    const text = fs.readFileSync(file, 'utf8');
    if (text.includes(FROM)) fs.writeFileSync(file, text.replaceAll(FROM, TO));
  }
}
const leftover = allFiles(out).filter((f) => f.split(path.sep).includes('node_modules'));
if (leftover.length > 0) throw new Error(`files still under a node_modules folder: ${leftover.join(', ')}`);

// Every file the app may load, for the offline worker to save on its first visit: the
// workout player's code too, so a first workout can be done offline (ADR 0033).
const skip = new Set(['index.html', 'sw.js', 'metadata.json', 'precache.json']);
const precache = allFiles(out)
  .map((f) => path.relative(out, f).split(path.sep).join('/'))
  .filter((f) => !skip.has(f))
  .map((f) => `/app/${f}`)
  .sort();
fs.writeFileSync(path.join(out, 'precache.json'), JSON.stringify(precache));

const page = fs.readFileSync(path.join(out, 'index.html'), 'utf8');
const stamp = crypto.createHash('sha256').update(page).update(JSON.stringify(precache)).digest('hex').slice(0, 12);
const workerPath = path.join(out, 'sw.js');
const worker = fs.readFileSync(workerPath, 'utf8');
if (!worker.includes("'lockin-app-v1'")) throw new Error('sw.js has no version to stamp');
fs.writeFileSync(workerPath, worker.replace("'lockin-app-v1'", `'lockin-app-${stamp}'`));

// The page must load everything from /app/ (the baseUrl), or the deployed app is blank.
const scripts = [...page.matchAll(/<script[^>]+src="([^"]+)"/g)].map((m) => m[1]);
if (scripts.length === 0 || scripts.some((src) => !src.startsWith('/app/'))) {
  throw new Error(`index.html scripts must be under /app/: ${scripts.join(', ') || 'none found'}`);
}
if (/<script(?![^>]*\bsrc=)[^>]*>/.test(page)) throw new Error('index.html has an inline script (the CSP blocks it)');
console.log(`Web app built in ${path.relative(process.cwd(), out) || '.'} (worker ${stamp}).`);

function allFiles(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    return entry.isDirectory() ? allFiles(full) : [full];
  });
}
