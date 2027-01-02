// Carte des rencontres : on touche une route ou une zone, le panneau dit quels Pokémon
// s'y trouvent et à quel taux. Jeux de PokeAPI : data/places/<jeu>.json ; ROM perso :
// data/stinj/carte.json (scripts/build_rom_map.py), détaillé zone par zone.

import { app, DB, LOCS, LOCNAMES, MAPS, ensureLocations, getJSON, esc, species, SPRITE, currentVersion, setGame,
  visibleVersions, gameSelectHtml, bindPageGame, isCaught, setCaught } from "./app.js";
import { shape } from "./map.js";
import { drawRomPlace } from "./rom.js";
import { drawPlans, floorText, planIndex, plansOf, withCode } from "./plans.js";

const $ = (id) => document.getElementById(id);
const ZOOMS = [1, 1.6, 2.5, 4];
const METHOD_ORDER = ["walk", "dark-grass", "grass-spots", "overworld", "horde", "surf", "overworld-water", "stinj-dive", "seaweed",
  "old-rod", "good-rod", "super-rod", "stinj-all-rods", "feebas-tile-fishing", "rock-smash", "headbutt"];
const METHOD_SHORT = { walk: "Herbes hautes ou grotte", surf: "Surf", "old-rod": "Canne", "good-rod": "Super Canne", "super-rod": "Méga Canne",
  "rock-smash": "Éclate-Roc" };
// Obtenus une seule fois : rangés à part, sans taux.
const ONCE = new Set(["gift", "gift-egg", "static", "npc-trade", "pokeflute", "squirt-bottle", "wailmer-pail", "devon-scope", "snag", "snag-rematch",
  "stinj-egg", "stinj-gift", "stinj-static", "stinj-trade", "stinj-roaming"]);
const FOLDED = new Set(["max-raid", "dynamax-adventure"]); // très longues listes : repliées

// floor : étage affiché, son rang dans les plans du lieu ; -1 pour tous, "z3" pour une zone sans plan.
const state = { region: "", loc: 0, zone: -1, floor: -1, zoom: 0, near: [] };
const cache = new Map();
let PLACES = {}; // lieux du jeu affiché
let PLANNED = new Set(); // lieux qui ont des plans, avec ou sans Pokémon

const pct = (n) => `${String(Math.round(n * 100) / 100).replace(".", ",")} %`;
const lvl = (a, b) => (a ? `niv. ${a === b ? a : `${a}–${b}`}` : "");
const placeName = (id) => LOCS.locations[id]?.[0] || "?";
const regionName = (r) => MAPS[r].img.title || DB.regions[r] || r;
const byPlaceName = (a, b) => placeName(a).localeCompare(placeName(b), "fr", { numeric: true });

// Lieux d'un jeu : id -> { z: [{ n: nom, m: cartes, f: fréquences, r: lignes }], u: lignes uniques }.
// Ligne : [pokémon, forme, méthode, niveau min, niveau max, chance, [conditions]].
async function loadPlaces(v) {
  if (cache.has(v.key)) return cache.get(v.key);
  let places = {};
  if (v.custom) {
    places = await getJSON("data/stinj/carte.json");
    for (const p of Object.values(places)) for (const z of p.z) z.n = floorText(z.n);
  }
  else {
    const raw = await getJSON(`data/places/${v.key}.json`);
    for (const [id, rows] of Object.entries(raw)) {
      const zones = new Map(), once = [];
      for (const [pid, area, method, mn, mx, chance, conds] of rows) {
        const name = LOCS.areas[area]?.[1] || "";
        if (ONCE.has(method)) { once.push([pid, "", method, mn, mx, null, name ? [name, ...conds] : conds]); continue; }
        if (!zones.has(name)) zones.set(name, { n: name, r: [] });
        zones.get(name).r.push([pid, "", method, mn, mx, chance, conds]);
      }
      const z = [...zones.values()].sort((a, b) => a.n.localeCompare(b.n, "fr", { numeric: true }));
      if (z.length > 1) for (const x of z) x.n ||= "Zone principale";
      places[id] = { z, u: once };
    }
  }
  cache.set(v.key, places);
  return places;
}

// ---------------------------------------------------------------- page
const hasData = (v) => (LOCS.byVersion[v.key] || []).length > 0;

function regionsOf(v) {
  const known = (r) => MAPS[r]?.nodes.some((n) => PLACES[LOCNAMES.get(n.k)?.[0]]);
  const own = v.regions.filter(known);
  return v.custom ? own : [...own, ...Object.keys(MAPS).filter((r) => !own.includes(r) && known(r))];
}
const regionOfPlace = (id, regions) => {
  const here = (r) => MAPS[r].nodes.some((n) => n.k === LOCS.locations[id]?.[2]);
  return regions.includes(state.region) && here(state.region) ? state.region : regions.find(here);
};

// Adresse : #/carte/<jeu>/<lieu>/<étage>, l'étage compté à partir de 1.
export async function renderCarte(arg) {
  await ensureLocations();
  const [key, loc, floor] = (arg || "").split("/");
  const versions = visibleVersions().filter(hasData);
  if (versions.some((v) => v.key === key)) setGame(key);
  if (!versions.some((v) => v.key === currentVersion().key)) setGame((versions.find((v) => v.custom) || versions[0]).key);
  if (+loc !== state.loc) { state.loc = +loc || 0; state.zone = -1; state.floor = floor > 0 ? floor - 1 : -1; state.near = []; }
  document.title = "Carte des rencontres · PkmnDEX";
  app.innerHTML = `<article class="sheet carte">
    <header class="carte-head"><h1>Carte des rencontres</h1>${gameSelectHtml(versions)}</header>
    <div id="carte-body"><p class="loading">Chargement…</p></div></article>`;
  bindPageGame(() => draw().catch(fail));
  await draw();
  window.scrollTo(0, 0);
}

function fail(e) {
  console.error(e);
  $("carte-body").innerHTML = `<p class="warn">${navigator.onLine ? "Erreur de chargement. Réessayez." : "Pas de connexion, et la carte de ce jeu n'est pas encore enregistrée sur cet appareil."}</p>`;
}

async function draw() {
  const v = currentVersion();
  const [places, index] = await Promise.all([loadPlaces(v), planIndex().catch(() => ({}))]);
  if (v !== currentVersion() || !$("carte-body")) return; // autre jeu ou autre page entre-temps
  PLACES = places;
  PLANNED = new Set(index[v.vg] || []);
  const regions = regionsOf(v);
  if (state.loc && !LOCS.locations[state.loc]) state.loc = 0;
  const locRegion = state.loc && regionOfPlace(state.loc, regions);
  if (state.loc && !locRegion && !PLACES[state.loc] && !PLANNED.has(state.loc)) state.loc = 0; // ce lieu n'est pas dans ce jeu
  if (locRegion) state.region = locRegion;
  const size = (r) => MAPS[r].nodes.filter((n) => PLACES[LOCNAMES.get(n.k)?.[0]]).length;
  if (!regions.includes(state.region)) state.region = [...regions].sort((a, b) => size(b) - size(a))[0] || "";
  const onMap = new Set(regions.flatMap((r) => MAPS[r].nodes.map((n) => LOCNAMES.get(n.k)?.[0])));
  const off = Object.keys(PLACES).filter((id) => !onMap.has(id) && placeName(id) !== LOCS.locations[id]?.[2]).sort(byPlaceName);
  $("carte-body").innerHTML = `
    ${regions.length > 1 ? `<nav class="regions" aria-label="Région">${regions.map((r) =>
      `<button type="button" class="game-chip" data-region="${r}">${esc(regionName(r))}</button>`).join("")}</nav>` : ""}
    <div class="carte-grid">
      <div class="carte-map">
        <div class="carte-tools"><select id="carte-go" aria-label="Choisir un lieu"></select>
          ${regions.length ? `<button type="button" id="zoom-out" aria-label="Dézoomer">−</button><button type="button" id="zoom-in" aria-label="Zoomer">+</button>` : ""}</div>
        <div id="carte-view"></div>
      </div>
      <section id="carte-panel" aria-live="polite"></section>
      <p class="off-map" id="carte-off"></p>
    </div>`;
  // Lieux absents des cartes : proposés avec leur région (à défaut, la première).
  state.off = off.map((id) => [id, regions.includes(LOCS.locations[id][1]) ? LOCS.locations[id][1] : regions[0] || ""]);
  for (const b of app.querySelectorAll("[data-region]")) b.addEventListener("click", () => {
    Object.assign(state, { region: b.dataset.region, loc: 0, zone: -1, floor: -1, zoom: 0, near: [] });
    drawMap(); drawPanel(); remember();
  });
  $("carte-off").addEventListener("click", (e) => { const b = e.target.closest("[data-go]"); if (b) pick(+b.dataset.go); });
  $("carte-go").addEventListener("change", (e) => e.target.value && pick(+e.target.value));
  $("zoom-in")?.addEventListener("click", () => zoom(1));
  $("zoom-out")?.addEventListener("click", () => zoom(-1));
  drawMap(); drawPanel(); remember();
}

// L'adresse suit le lieu choisi : le retour depuis une fiche retrouve la carte telle quelle.
function remember() {
  history.replaceState(history.state, "", `#/carte/${currentVersion().key}${state.loc ? `/${state.loc}${state.floor >= 0 ? `/${state.floor + 1}` : ""}` : ""}`);
}

// ---------------------------------------------------------------- carte
const allMons = (p) => new Set([...p.z.flatMap((z) => z.r), ...p.u].map((r) => r[0]));
const isDone = (p) => { const key = currentVersion().key; return [...allMons(p)].every((id) => isCaught(key, id)); };

function drawMap() {
  const box = $("carte-view");
  for (const b of app.querySelectorAll("[data-region]")) b.setAttribute("aria-pressed", b.dataset.region === state.region);
  drawPlaceList();
  const off = state.off.filter(([, r]) => r === state.region);
  $("carte-off").innerHTML = off.length ? `<span class="muted small">${state.region ? "Hors carte" : "Lieux"} :</span> ${off.map(([id]) =>
    `<button type="button" class="chip" data-go="${id}">${esc(placeName(id))}</button>`).join(" ")}` : "";
  if (!state.region) { box.innerHTML = `<p class="muted">Pas de carte pour ce jeu : choisissez un lieu dans la liste.</p>`; return; }
  const { img, nodes } = MAPS[state.region];
  const vb = img.vb || [0, 0, img.w, img.h], u = Math.max(vb[2], vb[3]) / 100;
  // Les grandes zones d'abord, les repères ponctuels par-dessus.
  const active = nodes.filter((n) => PLACES[LOCNAMES.get(n.k)?.[0]]).sort((a, b) => rank(b) - rank(a));
  box.innerHTML = `<div class="map-scroll" id="map-scroll"><svg id="carte-svg" viewBox="${vb.join(" ")}" role="img" aria-label="Carte : ${esc(regionName(state.region))}">
      <image href="${img.src}" x="0" y="0" width="${img.w}" height="${img.ih || img.h}" preserveAspectRatio="none" ${img.pixel ? 'style="image-rendering:pixelated"' : ""}/>
      ${active.map((n) => { const id = LOCNAMES.get(n.k)[0]; return `<g class="zone${n.c ? " cells" : ""}${isDone(PLACES[id]) ? " done" : ""}" data-id="${id}" style="stroke-width:${(u * (n.l ? 1.5 : 0.35)).toFixed(2)}px">${
        rank(n) ? shape(n, u * 0.2) : `<circle cx="${n.p[0]}" cy="${n.p[1]}" r="${(u * 1.1).toFixed(2)}"/>`}</g>`; }).join("")}
      <g id="carte-label"></g>
    </svg></div>
    <p class="map-caption small" id="carte-caption"></p>
    <span class="credit muted">Carte : ${esc(img.credit)}${img.local ? "" : `, via <a href="https://www.pokepedia.fr/" target="_blank" rel="noopener">Poképédia</a>`}</span>`;
  const svg = $("carte-svg");
  svg.addEventListener("click", (e) => {
    const [first, ...others] = hits(svg, e, 22);
    if (!first) return;
    const close = hits(svg, e, 10).filter((h) => h.on);
    state.near = [...new Set([first, ...others.filter((h) => close.some((c) => c.id === h.id))].map((h) => h.id))].slice(0, 6);
    pick(first.id, first.cell, true);
  });
  svg.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    const [h] = hits(svg, e, 10);
    svg.style.cursor = h ? "pointer" : "";
    caption(h ? placeName(h.id) + (zoneOfCell(h) || "") : "");
  });
  svg.addEventListener("pointerleave", () => caption(""));
  applyZoom();
  mark();
}

function caption(text) {
  const c = $("carte-caption");
  if (c) c.textContent = text || (state.loc ? "" : "Touchez une route, une ville ou une grotte.");
}
const zoneOfCell = (h) => {
  const z = h.cell && PLACES[h.id]?.z.length > 1 && PLACES[h.id].z.find((x) => x.m?.includes(h.cell));
  return z ? ` (${z.n})` : "";
};

// Précision d'un tracé : un repère passe avant une ville, une ville avant une route.
const rank = (n) => (n.l ? 3 : n.c ? 2 : n.b ? 1 : 0);

// Distance d'un point à un lieu de la carte (0 = dedans), et la case touchée s'il y en a.
function distance(n, x, y, u) {
  const rect = ([x0, y0, x1, y1]) => Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(y0 - y, 0, y - y1));
  if (n.l) {
    let d = Infinity;
    const pts = n.l.length > 1 ? n.l : [n.l[0], n.l[0]];
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i], dx = bx - ax, dy = by - ay;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      d = Math.min(d, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
    return [Math.max(0, d - u * 1.2)];
  }
  if (n.c) {
    const ds = n.c.map(rect), d = Math.min(...ds);
    return [d, n.m?.[ds.indexOf(d)]];
  }
  if (n.b) return [rect(n.b)];
  return [Math.max(0, Math.hypot(x - n.p[0], y - n.p[1]) - u * 1.1)];
}

// Lieux sous le doigt, du plus proche au plus éloigné. Les lieux sans Pokémon ne comptent
// que si on touche pile dessus et qu'aucun autre n'est là.
function hits(svg, e, reach) {
  const m = svg.getScreenCTM();
  if (!m) return [];
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
  const max = reach / m.a, { img, nodes } = MAPS[state.region];
  const u = Math.max(...(img.vb ? img.vb.slice(2) : [img.w, img.h])) / 100;
  const found = [];
  for (const n of nodes) {
    const id = +LOCNAMES.get(n.k)?.[0];
    if (!id) continue;
    const [d, cell] = distance(n, p.x, p.y, u);
    if (d <= max) found.push({ id, d, cell, r: rank(n), on: !!PLACES[id] });
  }
  found.sort((a, b) => a.d - b.d || a.r - b.r);
  const on = found.filter((h) => h.on);
  if (on[0]?.d === 0 || !found[0] || found[0].d > 0) return on;
  return [found[0], ...on];
}

function pick(id, cell, fromMap) {
  if (!fromMap) state.near = [];
  state.loc = id;
  state.floor = -1;
  const zones = PLACES[id]?.z || [];
  state.zone = cell && zones.length > 1 ? zones.findIndex((z) => z.m?.includes(cell)) : -1;
  const region = regionOfPlace(id, regionsOf(currentVersion()));
  if (region && region !== state.region) { state.region = region; state.zoom = 0; drawMap(); }
  mark(); drawPanel(); remember();
  if (!fromMap) center();
  // Petit écran : le panneau est sous la carte ; on le fait monter s'il est hors de vue.
  const top = $("carte-panel").getBoundingClientRect().top;
  if (top > innerHeight * 0.6) window.scrollBy({ top: top - innerHeight * 0.5, behavior: "smooth" });
}

// Met en avant le lieu choisi (et seulement les cases de la zone choisie), avec son nom.
function mark() {
  const svg = $("carte-svg"), sel = $("carte-go");
  if (sel) sel.value = state.loc && [...sel.options].some((o) => +o.value === state.loc) ? state.loc : "";
  if (!svg) return;
  for (const g of svg.querySelectorAll(".zone")) g.classList.toggle("sel", +g.dataset.id === state.loc);
  const { img, nodes } = MAPS[state.region];
  const n = nodes.find((x) => +LOCNAMES.get(x.k)?.[0] === state.loc);
  const g = svg.querySelector(".zone.sel"), zone = PLACES[state.loc]?.z[state.zone];
  if (g && n?.c) [...g.children].forEach((r, i) => r.classList.toggle("out", !!zone && !zone.m?.includes(n.m?.[i])));
  caption("");
  if (!n) { $("carte-label").innerHTML = ""; return; }
  const vb = img.vb || [0, 0, img.w, img.h], u = Math.max(vb[2], vb[3]) / 100, fs = u * 3.4 / Math.sqrt(ZOOMS[state.zoom]);
  const name = placeName(state.loc).split(" · ")[0], half = name.length * fs * 0.3;
  const x = Math.min(Math.max(n.p[0], vb[0] + half), vb[0] + vb[2] - half);
  const top = n.b ? n.b[1] : n.p[1] - u * 1.4;
  const y = top - fs * 0.4 < vb[1] + fs ? (n.b ? n.b[3] : n.p[1] + u * 1.4) + fs : top - fs * 0.4;
  $("carte-label").innerHTML = `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" style="font-size:${fs.toFixed(2)}px;stroke-width:${(fs * 0.28).toFixed(2)}px">${esc(name)}</text>`;
}

function applyZoom() {
  const svg = $("carte-svg");
  if (!svg) return;
  const [, , w, h] = svg.getAttribute("viewBox").split(" ").map(Number);
  svg.style.width = `calc(min(100%, ${(70 * w / h).toFixed(1)}vh) * ${ZOOMS[state.zoom]})`;
  $("zoom-in").disabled = state.zoom === ZOOMS.length - 1;
  $("zoom-out").disabled = !state.zoom;
}
function zoom(step) {
  const box = $("map-scroll"), before = ZOOMS[state.zoom];
  const cx = box.scrollLeft + box.clientWidth / 2, cy = box.scrollTop + box.clientHeight / 2;
  state.zoom = Math.max(0, Math.min(ZOOMS.length - 1, state.zoom + step));
  applyZoom(); mark();
  const k = ZOOMS[state.zoom] / before;
  box.scrollTo(cx * k - box.clientWidth / 2, cy * k - box.clientHeight / 2);
  if (step > 0) center();
}
// Amène le lieu choisi au milieu de la carte agrandie.
function center() {
  const box = $("map-scroll"), svg = $("carte-svg");
  const n = svg && MAPS[state.region].nodes.find((x) => +LOCNAMES.get(x.k)?.[0] === state.loc);
  if (!n) return;
  const [x0, y0, w, h] = svg.getAttribute("viewBox").split(" ").map(Number), r = svg.getBoundingClientRect();
  box.scrollTo(((n.p[0] - x0) / w) * r.width - box.clientWidth / 2, ((n.p[1] - y0) / h) * r.height - box.clientHeight / 2);
}

function drawPlaceList() {
  const sel = $("carte-go");
  const inRegion = state.region ? MAPS[state.region].nodes.map((n) => LOCNAMES.get(n.k)?.[0]).filter((id) => PLACES[id]) : [];
  const ids = [...new Set(inRegion.length ? inRegion : Object.keys(PLACES))].sort(byPlaceName);
  // Lieux sans Pokémon sauvage mais avec des plans (repaires, tours…).
  const plans = [...PLANNED].filter((id) => !PLACES[id] && (!state.region || LOCS.locations[id][1] === state.region)).sort(byPlaceName);
  const option = (id) => `<option value="${id}">${esc(placeName(id))}</option>`;
  sel.innerHTML = `<option value="">Choisir un lieu (${ids.length})</option>${ids.map(option).join("")}
    ${plans.length ? `<optgroup label="Plans, sans Pokémon sauvage">${plans.map(option).join("")}</optgroup>` : ""}`;
}

// ---------------------------------------------------------------- panneau
function drawPanel() {
  const box = $("carte-panel"), v = currentVersion(), id = state.loc;
  if (!id) {
    box.innerHTML = `<h2>Où chercher ?</h2><p>${state.region ? "Touchez une route ou une zone colorée" : "Choisissez un lieu"} : les Pokémon sauvages s'affichent ici, du plus fréquent au plus rare.</p>
      <p class="muted small"${state.region ? "" : " hidden"}>Les zones vertes sont terminées : tous leurs Pokémon sont cochés dans votre collection.</p>`;
    return;
  }
  const p = PLACES[id] || { z: [], u: [] };
  const near = state.near.filter((x) => x !== id);
  const mons = [...allMons(p)], got = mons.filter((m) => isCaught(v.key, m)).length;
  box.innerHTML = `<h2>${esc(placeName(id))}</h2>
    ${v.custom && LOCS.romNames?.[id] ? `<p class="muted small">« ${esc(LOCS.romNames[id])} » en jeu</p>` : ""}
    ${near.length ? `<p class="near"><span class="muted small">Tout près :</span> ${near.map((x) => `<button type="button" class="chip soft" data-near="${x}">${esc(placeName(x).split(" · ")[0])}</button>`).join(" ")}</p>` : ""}
    ${mons.length ? `<p class="muted small" id="carte-count">${countText(mons.length, got)}</p>` : `<p class="muted">Pas de Pokémon sauvage connu ici dans ${esc(v.name)}.</p>`}
    <div id="carte-plans"></div>
    <div id="carte-zones"></div>
    <div id="carte-mons"></div>
    ${p.u.length ? onceHtml(p.u) : ""}
    ${v.custom ? `<div id="carte-rom"></div>` : ""}`;
  for (const b of box.querySelectorAll("[data-near]")) b.addEventListener("click", () => pick(+b.dataset.near, null, true));
  box.onclick = (e) => {
    const b = e.target.closest(".ball");
    if (!b) return;
    const pid = +b.dataset.id, on = !isCaught(v.key, pid);
    setCaught(v.key, pid, on);
    for (const x of box.querySelectorAll(`.ball[data-id="${pid}"]`)) x.setAttribute("aria-pressed", on);
    $("carte-count").textContent = countText(mons.length, mons.filter((m) => isCaught(v.key, m)).length);
    for (const g of app.querySelectorAll(".zone")) g.classList.toggle("done", isDone(PLACES[g.dataset.id]));
  };
  drawMons(p);
  if (v.custom) romGuide(id);
  if (PLANNED.has(id)) floorPlans(id, p).catch((e) => {
    console.warn("Plans :", e);
    if (state.loc === id && $("carte-plans")) $("carte-plans").innerHTML = `<p class="muted small">Les plans de ce lieu ne sont pas encore enregistrés sur cet appareil.</p>`;
  });
}

// Lieu sans plans d'étages : choix de la zone, puis ses Pokémon.
function drawMons(p) {
  const zone = p.z.length > 1 ? p.z[state.zone] : p.z[0];
  $("carte-zones").innerHTML = p.z.length > 1 ? `<div class="zones" role="group" aria-label="Zone">${[["Tout le lieu", -1], ...p.z.map((z, i) => [z.n, i])].map(([n, i]) =>
    `<button type="button" class="game-chip" data-zone="${i}" aria-pressed="${i === state.zone}">${esc(n)}</button>`).join("")}</div>` : "";
  $("carte-mons").innerHTML = groupsHtml(zone ? [zone] : p.z);
  for (const b of $("carte-zones").querySelectorAll("[data-zone]")) b.addEventListener("click", () => { state.zone = +b.dataset.zone; mark(); drawMons(p); });
}

// Lieu avec plans : on choisit un étage, son plan et ses Pokémon s'affichent ensemble.
async function floorPlans(id, p) {
  const v = currentVersion(), floors = await plansOf(v.vg, id, v.key);
  if (!floors.length || state.loc !== id || v !== currentVersion() || !$("carte-plans")) return;
  const link = (loc) => `#/carte/${v.key}/${loc}`;
  const inside = (f, z) => (f.m ? z.m?.some((m) => f.m.includes(m)) : f.z?.some((n) => n === z.n || (!n && (z.n === "Zone principale" || !z.n))));
  const loose = p.z.filter((z) => !floors.some((f) => inside(f, z)));
  const mine = (f) => p.z.filter((z) => inside(f, z));
  if (floors.length === 1) { drawPlans($("carte-plans"), floors, { link }); return; } // un seul plan : le choix des zones reste dessous

  const count = (zones) => new Set(zones.flatMap((z) => z.r).map((r) => r[0])).size;
  const note = (f) => { const n = count(mine(f)); return n ? `${n} Pokémon sauvage${n > 1 ? "s" : ""}` : ""; };
  const show = (key) => {
    state.floor = typeof key === "number" ? key : -1;
    const f = floors.find((x) => x.i === key), extra = typeof key === "string" && loose[+key.slice(1)];
    const zones = f ? mine(f) : extra ? [extra] : p.z;
    state.zone = zones.length === 1 && p.z.length > 1 ? p.z.indexOf(zones[0]) : -1;
    mark(); remember();
    // Étage sans rencontre connue : dire si les données ne précisent simplement pas l'étage.
    const unsure = f && !zones.length && !f.b && loose.length > 0;
    const title = f ? `Pokémon : ${withCode(f.n)}` : extra ? `Pokémon : ${extra.n || "étage non précisé"}` : "Pokémon de tout le lieu";
    $("carte-zones").innerHTML = !p.z.length ? "" : `<h3 class="floor-mons">${esc(title)}</h3>${unsure
      ? `<p class="muted small">Les données du jeu ne précisent pas l'étage : voici ${loose.length === p.z.length ? "ceux de tout le lieu" : "ceux dont l'étage n'est pas connu"}.</p>`
      : f && !zones.length ? `<p class="muted">Pas de Pokémon sauvage à cet étage.</p>` : ""}`;
    $("carte-mons").innerHTML = groupsHtml(unsure ? loose : zones);
  };
  const start = state.zone >= 0 ? floors.find((f) => inside(f, p.z[state.zone]))?.i ?? -1 : floors.some((f) => f.i === state.floor) ? state.floor : -1;
  const named = loose.length < p.z.length || p.z.length > 1 ? loose : [];
  drawPlans($("carte-plans"), floors, { link, floor: start, note, more: named.map((z) => [`z${loose.indexOf(z)}`, z.n || "Étage non précisé"]), onFloor: show });
  show(start);
}
const countText = (all, got) => `${all} Pokémon ici, ${got} dans votre collection.`;

async function romGuide(id) {
  const inner = document.createElement("div");
  const n = await drawRomPlace(id, inner).catch(() => 0);
  const box = $("carte-rom");
  if (!n || !box || state.loc !== id) return;
  const more = document.createElement("details");
  more.className = "rom-more";
  more.innerHTML = `<summary>Dresseurs, objets et échanges de ce lieu (${n})</summary>`;
  more.append(inner);
  box.replaceChildren(more);
}

// Rencontres répétables, par méthode puis par Pokémon, du taux le plus haut au plus bas.
function groupsHtml(zones) {
  const groups = new Map(), several = zones.length > 1;
  for (const z of zones) for (const [pid, form, method, mn, mx, chance, notes] of z.r) {
    if (!groups.has(method)) groups.set(method, new Map());
    const mons = groups.get(method), key = `${pid}|${form}`;
    if (!mons.has(key)) mons.set(key, { pid, form, es: [] });
    mons.get(key).es.push({ zone: several ? z.n : "", mn, mx, chance, notes });
  }
  const order = (m) => { const i = METHOD_ORDER.indexOf(m); return i < 0 ? 99 : i; };
  return [...groups].sort(([a], [b]) => FOLDED.has(a) - FOLDED.has(b) || order(a) - order(b)).map(([method, mons]) => {
    const list = [...mons.values()];
    // Condition commune à toute la méthode : dite une seule fois, dans le titre.
    const all = list.flatMap((m) => m.es);
    const common = all[0].notes.filter((n) => all.every((e) => e.notes.includes(n)));
    for (const m of list) {
      rateRange(m, common);
      m.lines = mergeEntries(m.es, common);
    }
    list.sort((a, b) => b.max - a.max || a.pid - b.pid);
    const names = new Set(zones.filter((z) => z.r.some((r) => r[2] === method)).map((z) => z.n));
    return `<details class="method" ${FOLDED.has(method) ? "" : "open"}><summary>${esc(METHOD_SHORT[method] || DB.methods[method] || method)} <span class="muted">(${list.length})</span></summary>
      ${zones.length === 1 ? freqHtml(method, zones[0].f?.[method]) : ""}
      ${common.length ? `<p class="muted small">${common.map(esc).join(" · ")}</p>` : ""}
      <ul class="rates">${list.map((m) => rowHtml(m, names.size)).join("")}</ul></details>`;
  }).join("");
}

// Taux le plus bas et le plus haut selon la zone et la condition. Dans les données, une ligne
// conditionnelle (« la nuit ») s'ajoute à la ligne sans condition de la même zone.
function rateRange(m, common) {
  const zones = new Map();
  for (const e of m.es) zones.set(e.zone, [...(zones.get(e.zone) || []), e]);
  m.min = Infinity; m.max = 0;
  for (const es of zones.values()) {
    const free = es.filter((e) => e.notes.every((n) => common.includes(n))), cond = es.filter((e) => !free.includes(e));
    const base = free.reduce((sum, e) => sum + e.chance, 0), extra = cond.map((e) => e.chance);
    if (base) for (const e of cond) e.plus = true;
    m.min = Math.min(m.min, base || Math.min(...extra));
    m.max = Math.max(m.max, Math.min(100, base + Math.max(0, ...extra)));
  }
}

// Regroupe les lignes identiques à la zone ou à la condition près.
function mergeEntries(es, common) {
  const out = new Map();
  for (const e of es) {
    const notes = e.notes.filter((n) => !common.includes(n)).join(", ");
    const key = `${e.chance}|${e.mn}|${e.mx}|${!!e.plus}`;
    if (!out.has(key)) out.set(key, { ...e, zones: new Set(), conds: new Set() });
    out.get(key).zones.add(e.zone); out.get(key).conds.add(notes);
  }
  return [...out.values()].sort((a, b) => !!a.plus - !!b.plus || b.chance - a.chance);
}

function rowHtml(m, zoneCount) {
  const { pid, form, lines } = m, key = currentVersion().key;
  const mn = Math.min(...lines.map((l) => l.mn)), mx = Math.max(...lines.map((l) => l.mx));
  const text = (l) => [zoneCount > 1 && l.zones.size < zoneCount ? [...l.zones].map(esc).join(", ") : "",
    l.conds.has("") ? "" : [...l.conds].map(esc).join(" ou ")].filter(Boolean).join(" · ");
  const details = lines.map((l) => (lines.length === 1 ? text(l) : `<strong>${l.plus ? "+ " : ""}${pct(l.chance)}</strong> ${[text(l), lvl(l.mn, l.mx)].filter(Boolean).join(" · ")}`)).filter(Boolean);
  const shown = details.length > 5 ? 4 : 5;
  const li = (d) => `<li>${d}</li>`;
  return `<li class="rate">${monHtml(pid, form, lvl(mn, mx))}
    <span class="bar" aria-hidden="true"><i style="width:${Math.max(1.5, Math.min(100, m.max))}%"></i></span>
    <strong class="pct">${m.min < m.max ? `${pct(m.min).replace(" %", "")} à ${pct(m.max)}` : pct(m.max)}</strong>${ballHtml(pid, key)}
    ${details.length ? `<ul class="why">${details.slice(0, shown).map(li).join("")}</ul>` : ""}
    ${details.length > shown ? `<details class="why"><summary>${details.length - shown} autres cas</summary><ul>${details.slice(shown).map(li).join("")}</ul></details>` : ""}</li>`;
}
const monHtml = (pid, form, level) => `<a class="who" href="#/pokemon/${pid}"><img crossorigin="anonymous" src="${SPRITE(pid)}" alt="" width="48" height="48" loading="lazy">
  <span><b>${esc(species(pid)?.[1] || `#${pid}`)}</b>${form ? ` <small>${esc(form)}</small>` : ""}<small class="lv">${level}</small></span></a>`;
const ballHtml = (pid, key) => `<button type="button" class="ball" data-id="${pid}" aria-pressed="${isCaught(key, pid)}" aria-label="Attrapé : ${esc(species(pid)?.[1])}" title="Attrapé dans ce jeu"></button>`;

// Fréquence des rencontres dans la ROM : à chaque pas, taux × 16 / 2880 (src/wild_encounter.c).
function freqHtml(method, rate) {
  if (!rate) return "";
  const n = Math.max(1, Math.round(180 / rate));
  return `<p class="muted small">${method === "rock-smash" ? `Environ 1 rocher sur ${n} cache un Pokémon.` : `Environ une rencontre tous les ${n} pas.`}</p>`;
}

function onceHtml(rows) {
  const key = currentVersion().key, seen = new Map();
  for (const [pid, form, method, mn, mx, chance, notes] of rows) {
    const k = [pid, form, method, mn, mx, chance].join("|");
    if (!seen.has(k)) seen.set(k, { pid, form, method, mn, mx, chance, notes: new Set() });
    if (notes.length) seen.get(k).notes.add(notes.map(esc).join(" · "));
  }
  return `<details class="method" open><summary>Une seule fois <span class="muted">(${seen.size})</span></summary>
    <ul class="rates once">${[...seen.values()].map((r) => `<li class="rate">${monHtml(r.pid, r.form, lvl(r.mn, r.mx))}
      <span class="badge soft">${esc(DB.methods[r.method] || r.method)}</span>${ballHtml(r.pid, key)}
      ${r.notes.size || r.chance ? `<ul class="why">${r.chance ? `<li><strong>${pct(r.chance)}</strong> de chance</li>` : ""}${[...r.notes].map((n) => `<li>${n}</li>`).join("")}</ul>` : ""}</li>`).join("")}</ul></details>`;
}
