// Service worker: makes the portal installable and keeps its shell available offline.
// Pages and static files: network first, falling back to the last copy. The API is never cached:
// filings and statuses must always come from the agencies.
const CACHE = "abx-shell-v3";
const SHELL = ["/", "/static/tokens.css", "/static/app.css", "/static/app.js", "/static/guide.js", "/static/service-demos.js",
               "/static/favicon.svg", "/static/icon-192.png", "/static/manifest.webmanifest"];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (!(event.request.mode === "navigate" || url.pathname.startsWith("/static/"))) return;   // API and docs: network only
  // Always ask the server, so a new deploy is never mixed with old files. The saved copy is for offline only.
  event.respondWith(fetch(event.request, { cache: "no-cache" })
    .then(response => {
      if (response.ok) {
        const copy = response.clone();
        caches.open(CACHE).then(c => c.put(event.request.mode === "navigate" ? "/" : event.request, copy));
      }
      return response;
    })
    .catch(() => caches.match(event.request.mode === "navigate" ? "/" : event.request, { ignoreSearch: true })));
});
