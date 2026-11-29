// ============================================================================
// NotebookLM-lite Service Worker (PWA)
// Follows: progressive-web-app skill
// ============================================================================

const CACHE_VERSION = 'notebooklm-v1.2.0';
const STATIC_CACHE = `notebooklm-static-${CACHE_VERSION}`;
const DYNAMIC_CACHE = `notebooklm-dynamic-${CACHE_VERSION}`;

const DEV_PATH_PREFIXES = [
  '/@vite/',
  '/@react-refresh',
  '/@fs/',
  '/@id/',
  '/src/',
  '/node_modules/'
];

const PRECACHE_ASSETS = [
  '/',
  '/index.html',
  '/offline.html',
  '/manifest.webmanifest',
  '/icons/icon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys
          .filter((key) => key !== STATIC_CACHE && key !== DYNAMIC_CACHE)
          .map((key) => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Skip non-GET requests (POST, PUT, DELETE), WebSockets, and non-HTTP(S) schemes
  if (
    request.method !== 'GET' ||
    request.headers.get('upgrade') === 'websocket' ||
    (url.protocol !== 'http:' && url.protocol !== 'https:')
  ) {
    return;
  }

  // Skip API calls and Vite dev/HMR endpoints
  if (
    url.pathname.startsWith('/api/') ||
    DEV_PATH_PREFIXES.some((prefix) => url.pathname.startsWith(prefix))
  ) {
    return;
  }

  // Navigation requests: Network-first, fallback to cached page or offline.html
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const cached = await caches.match(request);
        if (cached) return cached;
        const offlinePage = await caches.match('/offline.html');
        return offlinePage || new Response('Offline', { status: 503, statusText: 'Service Unavailable' });
      })
    );
    return;
  }

  // Static Assets (scripts, styles, fonts, images): Stale-While-Revalidate
  event.respondWith(
    caches.match(request).then((cachedResponse) => {
      const fetchPromise = fetch(request)
        .then(async (networkResponse) => {
          if (networkResponse && networkResponse.ok && networkResponse.type !== 'opaque') {
            const cache = await caches.open(DYNAMIC_CACHE);
            await cache.put(request, networkResponse.clone());
          }
          return networkResponse;
        })
        .catch(
          () =>
            cachedResponse ||
            new Response('Offline', { status: 503, statusText: 'Service Unavailable' })
        );

      return cachedResponse || fetchPromise;
    })
  );
});
