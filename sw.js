// Service worker : le site et ses données restent disponibles sans connexion.
// - Fichiers du site : un cache par version (version.js), rempli d'un bloc à
//   l'installation. Tous les fichiers servis viennent donc de la même version.
// - Données des fiches : « stale-while-revalidate » (réponse immédiate depuis le
//   cache, mise à jour en arrière-plan quand le réseau est là).
// - Images (dépôt PokeAPI/sprites) : cache d'abord.
importScripts("version.js");
const SHELL_CACHE = `pkmndex-shell-${self.APP_VERSION}`;
const DATA_CACHE = "pkmndex-data";
const IMG_CACHE = "pkmndex-img";
const SHELL = [
  "./", "index.html", "css/style.css", "version.js", "js/app.js", "js/map.js", "js/tools.js", "js/rom.js", "js/carte.js", "js/objets.js", "css/objets.css", "assets/bombe-peinture.png", "assets/icon.svg",
  "assets/icon-192.png", "assets/icon-512.png", "manifest.webmanifest", "assets/stinj.png",
  "assets/fonts/permanent-marker.woff2", "assets/fonts/rubik-latin.woff2", "assets/fonts/rubik-latin-ext.woff2",
  "data/stinj/trainers.json", "data/stinj/items.json", "data/stinj/trades.json", "data/stinj/carte.json", "data/stinj/objets.json", "data/items/index.json",
  "assets/maps/groix.png", "assets/maps/svalbard.png", "assets/maps/hawaii.png",
  "data/index.json", "data/moves.json", "data/abilities.json", "data/machines.json", "data/move_desc.json", "data/ability_users.json", "data/locations.json", "data/maps/index.json",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const shell = await caches.open(SHELL_CACHE);
    // « reload » : ignorer le cache HTTP du navigateur, qui peut rendre d'anciens fichiers.
    const fresh = (urls) => shell.addAll(urls.map((u) => new Request(u, { cache: "reload" })));
    await fresh(SHELL);
    const maps = await (await shell.match("data/maps/index.json")).json();
    await fresh(maps.map((r) => `data/maps/${r}.json`));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL_CACHE, DATA_CACHE, IMG_CACHE];
    const old = (await caches.keys()).filter((key) => !keep.includes(key));
    await Promise.all(old.map((key) => caches.delete(key)));
    await self.clients.claim();
    // Pages ouvertes avec une version ≤ 20 : elles ne savent pas se mettre à jour seules.
    // Sans await : la navigation attend la fin de l'activation.
    if (old.some((key) => /^pkmndex-shell-v\d+$/.test(key))) {
      for (const client of await self.clients.matchAll({ type: "window" })) client.navigate(client.url).catch(() => {});
    }
  })());
});

async function shellFirst(request) {
  const cache = await caches.open(SHELL_CACHE);
  const cached = await cache.match(request, { ignoreSearch: true });
  if (cached) return cached;
  try {
    return await fetch(request);
  } catch {
    return (request.mode === "navigate" && await cache.match("index.html")) || Response.error();
  }
}

async function staleWhileRevalidate(request, cacheName) {
  const cache = await caches.open(cacheName);
  const cached = await cache.match(request, { ignoreSearch: true });
  const network = fetch(request).then((res) => {
    if (res.ok) cache.put(request, res.clone());
    return res;
  }).catch(() => null);
  return cached || (await network) || Response.error();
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
  if (request.method !== "GET" || request.cache === "reload") return;
  const url = new URL(request.url);
  if (url.origin === location.origin) {
    const isData = /\/data\/(pokemon|learn|places|items(?!\/index))\//.test(url.pathname);
    event.respondWith(isData ? staleWhileRevalidate(request, DATA_CACHE) : shellFirst(request));
  } else if (url.hostname === "raw.githubusercontent.com") {
    event.respondWith(cacheFirst(request));
  } else if (url.hostname === "www.pokepedia.fr") {
    // Cartes de région (Poképédia ne renvoie pas d'en-tête CORS : réponse opaque).
    event.respondWith(cacheFirst(request, true));
  }
});
