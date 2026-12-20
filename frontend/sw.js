/**
 * Pazarist PWA Service Worker — Ağ Öncelikli (Network-First) & Çevrimdışı Destek
 */
const CACHE_VERSION = "pazarist-pwa-v6";
const CACHE_NAME = CACHE_VERSION;
const STATIC_ASSETS = [
  "./",
  "./index.html",
  "./offline.html",
  "./kesif.html",
  "./suzgec.html",
  "./komsu-profilim.html",
  "./css/tokens.css",
  "./css/layout.css",
  "./css/components.css",
  "./manifest.webmanifest",
  "./assets/icons/icon-192.png",
  "./assets/icons/icon-512.png",
  "./assets/images/pazar-hero-bg.webp",
  "./assets/images/story-bakir.webp",
  "./assets/images/story-comlek.webp",
  "./assets/images/story-zeytin.webp",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(STATIC_ASSETS))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.pathname.startsWith("/api/") || url.origin !== self.location.origin) {
    return;
  }

  // Ağ öncelikli: güncel dosyaları hemen göster, çevrimdışında önbellekten sun
  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
        }
        return response;
      })
      .catch(() =>
        caches
          .match(request)
          .then((cached) =>
            cached || (request.mode === "navigate" ? caches.match("./offline.html") : undefined)
          )
      )
  );
});
