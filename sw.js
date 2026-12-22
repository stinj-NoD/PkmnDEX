// Service worker : le site et ses données restent disponibles sans connexion.
// - Fichiers du site et données : « stale-while-revalidate » (réponse immédiate
//   depuis le cache, mise à jour en arrière-plan quand le réseau est là).
// - Images (dépôt PokeAPI/sprites) : cache d'abord.
const SHELL_CACHE = "pkmndex-shell-v21";
const DATA_CACHE = "pkmndex-data";
const IMG_CACHE = "pkmndex-img";
const SHELL = [
  "./", "index.html", "css/style.css", "js/app.js", "js/map.js", "js/tools.js", "js/rom.js", "assets/icon.svg",
  "assets/icon-192.png", "assets/icon-512.png", "manifest.webmanifest", "assets/stinj.png",
  "assets/fonts/permanent-marker.woff2", "assets/fonts/rubik-latin.woff2", "assets/fonts/rubik-latin-ext.woff2",
  "data/stinj/trainers.json", "data/stinj/items.json", "data/stinj/trades.json",
  "data/index.json", "data/moves.json", "data/abilities.json", "data/machines.json", "data/move_desc.json", "data/ability_users.json", "data/locations.json", "data/maps/index.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const shell = await caches.open(SHELL_CACHE);
    await shell.addAll(SHELL);
    const maps = await (await fetch("data/maps/index.json")).json();
    await shell.addAll(maps.map((r) => `data/maps/${r}.json`));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL_CACHE, DATA_CACHE, IMG_CACHE];
    for (const key of await caches.keys()) if (!keep.includes(key)) await caches.delete(key);
    await self.clients.claim();
  })());
});

async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await caches.match(request, { ignoreSearch: true });
  const network = fetch(request).then((res) => {
    if (res.ok) cache.put(request, res.clone());
    return res;
  }).catch(() => null);
  return cached || (await network) || (request.mode === "navigate" ? caches.match("index.html") : Response.error());
}

async function cacheFirst(request, allowOpaque = false) {
  const cached = await caches.match(request);
  if (cached) return cached;
  try {
    const res = await fetch(request);
    if (res.ok || (allowOpaque && res.type === "opaque")) (await caches.open(IMG_CACHE)).put(request, res.clone());
    return res;
  } catch {
    return Response.error();
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin === location.origin) {
    const cacheName = /\/data\/(pokemon|learn|places)\//.test(url.pathname) ? DATA_CACHE : SHELL_CACHE;
    event.respondWith(staleWhileRevalidate(request, cacheName));
  } else if (url.hostname === "raw.githubusercontent.com") {
    event.respondWith(cacheFirst(request));
  } else if (url.hostname === "www.pokepedia.fr") {
    // Cartes de région (Poképédia ne renvoie pas d'en-tête CORS : réponse opaque).
    event.respondWith(cacheFirst(request, true));
  }
});
