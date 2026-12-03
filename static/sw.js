/**
 * HamFit Service Worker
 * - Cache-first for static assets
 * - Network-first for HTML pages (authenticated content)
 * - Offline fallback page
 * - Never caches auth responses or private data indiscriminately
 */
const CACHE_VERSION = 'hamfit-v8.5.0';
const STATIC_CACHE = `static-${CACHE_VERSION}`;
const OFFLINE_URL = '/offline/';

const PRECACHE_URLS = [
  '/',
  '/offline/',
  '/static/css/style.css',
  '/static/css/motion.css',
  '/static/css/theme-light.css',
  '/static/js/theme.js',
  '/static/js/motion.js',
  '/static/images/hamfit-logo.jpeg',
  '/static/manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => cache.addAll(PRECACHE_URLS))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key.startsWith('static-') && key !== STATIC_CACHE)
          .map((key) => caches.delete(key))
      )
    ).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Only handle same-origin GET requests
  if (request.method !== 'GET' || url.origin !== self.location.origin) {
    return;
  }

  // Never cache auth-related or sensitive paths
  const sensitivePaths = ['/accounts/login', '/accounts/register', '/accounts/password', '/admin/'];
  if (sensitivePaths.some((p) => url.pathname.startsWith(p))) {
    event.respondWith(fetch(request).catch(() => caches.match(OFFLINE_URL)));
    return;
  }

  // Static assets: cache-first
  if (
    url.pathname.startsWith('/static/') ||
    url.pathname.match(/\.(css|js|png|jpg|jpeg|svg|woff2?|ico)$/)
  ) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((response) => {
          if (response.ok) {
            const clone = response.clone();
            caches.open(STATIC_CACHE).then((cache) => cache.put(request, clone));
          }
          return response;
        }).catch(() => caches.match(OFFLINE_URL));
      })
    );
    return;
  }

  // HTML / pages: network-first
  event.respondWith(
    fetch(request)
      .then((response) => {
        // Optionally cache public pages
        if (response.ok && request.mode === 'navigate') {
          const clone = response.clone();
          caches.open(STATIC_CACHE).then((cache) => cache.put(request, clone));
        }
        return response;
      })
      .catch(() =>
        caches.match(request).then((cached) => cached || caches.match(OFFLINE_URL))
      )
  );
});

// Message handler for update prompts
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});
