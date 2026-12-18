const CACHE = 'ecc-v5';
const ASSETS = [
  '/',
  '/index.html',
  '/styles.css',
  '/app.js',
  '/ecc.js',
  '/codec-jobs.js',
  '/codec-worker.js',
  '/wasm-codec.js',
  '/wasm/loader.js',
  '/wasm/chunks/chunk-0.js',
  '/wasm/chunks/chunk-1.js',
  '/wasm/chunks/chunk-2.js',
  '/wasm/chunks/chunk-3.js',
  '/wasm/chunks/chunk-4.js',
  '/wasm/chunks/chunk-5.js',
  '/wasm/chunks/chunk-6.js',
  '/manifest.webmanifest',
  '/icon-192.png',
  '/icon-512.png',
];

self.addEventListener('install', (e) => {
  e.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(ASSETS))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('message', (e) => {
  if (e.data && e.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.origin !== self.location.origin) return;

  if (e.request.mode === 'navigate') {
    e.respondWith(
      fetch(e.request)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
          return res;
        })
        .catch(async () => (
          (await caches.match(e.request))
          || (await caches.match('/index.html'))
          || (await caches.match('/'))
        )),
    );
    return;
  }

  e.respondWith(
    caches.match(e.request).then((cached) => cached || fetch(e.request)
      .then((res) => {
        if (res.ok) {
          const copy = res.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return res;
      })
      .catch(() => caches.match('/index.html'))),
  );
});
