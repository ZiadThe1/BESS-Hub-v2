// Network-first service worker; always bypass cache for live JSON data
const CACHE = "bess-v23";

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || !req.url.startsWith(self.location.origin)) return;
  const isData = req.url.includes("/data/") && req.url.endsWith(".json");
  if (isData) {
    e.respondWith(
      fetch(req, { cache: "no-store" })
        .catch(() => caches.match(req))
    );
    return;
  }
  e.respondWith(
    fetch(req)
      .then(r => {
        if (r.ok) {
          const copy = r.clone();
          caches.open(CACHE).then(c => c.put(req, copy));
        }
        return r;
      })
      .catch(() => caches.match(req))
  );
});
