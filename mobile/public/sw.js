/*
 * The web app's offline worker (ADR 0042). It keeps the app's own files (/app/...) so
 * the app opens with no signal, the way the phone app does (ADR 0033). It never touches
 * the API: workouts done offline wait in the app's journal and are sent when back online.
 *
 *   pages (any /app/ address)   network first; offline → the saved app page
 *   /app/_expo/static/...       built files with their content hash in the name: saved
 *                               once, never change (a new build has new names)
 *   other /app/ files           from the save at once, refreshed in the background
 *
 * On install it saves the app page and every file of the build (precache.json), so even
 * the very first visit leaves a complete offline copy, workout player included. A new deploy = a new sw.js = a new copy;
 * old copies are dropped once the new worker takes over.
 * .NET: like an offline-first cache layer in front of HttpClient, for static files only.
 */
const VERSION = 'lockin-app-v1';
const SHELL = '/app/';
const IMMUTABLE = '/app/_expo/static/';
// Hashed names too (Expo puts the content hash in every asset's file name).
const HASHED = /\.[0-9a-f]{32}(@\dx)?\.\w+$/;

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(VERSION);
      const page = await fetch(SHELL, { cache: 'no-cache' });
      if (!page.ok) throw new Error('app page unavailable');
      const html = await page.clone().text();
      await cache.put(SHELL, page);
      // Everything the page asks for, plus every file of the build (precache.json, made
      // by scripts/web-build.mjs): each screen's code, the fonts, the sounds.
      const wanted = new Set(['/app/manifest.webmanifest']);
      for (const match of html.matchAll(/(?:src|href)="(\/app\/[^"?#]+)"/g)) wanted.add(match[1]);
      try {
        const list = await (await fetch('/app/precache.json', { cache: 'no-cache' })).json();
        for (const url of list) wanted.add(url);
      } catch {
        // No list: the page's own files are enough to open; the rest is saved as used.
      }
      await Promise.all(
        [...wanted].map((url) => cache.add(url).catch(() => {})), // one miss isn't fatal
      );
      await self.skipWaiting();
    })(),
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys()) {
        if (name !== VERSION) await caches.delete(name);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || !url.pathname.startsWith('/app/')) return; // the API: never
  if (url.pathname === '/app/sw.js') return;

  if (request.mode === 'navigate') {
    event.respondWith(
      (async () => {
        try {
          const fresh = await fetch(request);
          if (fresh.ok) {
            const cache = await caches.open(VERSION);
            await cache.put(SHELL, fresh.clone());
          }
          return fresh;
        } catch {
          return (await caches.match(SHELL)) ?? Response.error();
        }
      })(),
    );
    return;
  }

  if (url.pathname.startsWith(IMMUTABLE) || HASHED.test(url.pathname)) {
    event.respondWith(
      (async () => {
        const saved = await caches.match(request);
        if (saved) return saved;
        const fresh = await fetch(request);
        if (fresh.ok) (await caches.open(VERSION)).put(request, fresh.clone());
        return fresh;
      })(),
    );
    return;
  }

  event.respondWith(
    (async () => {
      const cache = await caches.open(VERSION);
      const saved = await cache.match(request);
      const refresh = fetch(request)
        .then((fresh) => {
          if (fresh.ok) cache.put(request, fresh.clone());
          return fresh;
        })
        .catch(() => saved ?? Response.error());
      return saved ?? refresh;
    })(),
  );
});
