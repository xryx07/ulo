// Ulo — Service Worker
// Network-first for the app shell: the interface always loads the newest
// version when you're online, and only falls back to the saved copy when
// offline. (The first version was cache-first, which could keep showing an
// old interface after an update.) API calls are never touched or cached.

const CACHE_NAME = "ulo-shell-v2";

self.addEventListener("install", (event) => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  const isShell =
    url.pathname === "/" ||
    url.pathname.endsWith("/ulo_interface.html") ||
    url.pathname.endsWith("/manifest.json");

  if (event.request.method !== "GET" || !isShell) return;

  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request))
  );
});
