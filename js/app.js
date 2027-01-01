// PkmnDEX : Pokédex statique. Toutes les données viennent de data/ (générées
// depuis PokeAPI par scripts/build_data.py), les images du dépôt PokeAPI/sprites.

import { mapSvg } from "./map.js";
import { renderCompare, renderTeam, renderCalc, addToTeam } from "./tools.js";
import { renderRom, drawRomPlace, sekoBrief } from "./rom.js";
import { renderCarte } from "./carte.js";
import { renderSoluces, solucesAt, solucesFiles } from "./soluces.js";
import { drawPlans, floorText, planFiles, planImages, planIndex, plansOf } from "./plans.js";
import { renderItems, renderItem, romShopsAt, ensureItems, ITEM_SPRITE } from "./objets.js";

export const SPRITE = (id) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${id}.png`;
const ARTWORK = (id, shiny) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${shiny ? "shiny/" : ""}${id}.png`;
const SHINY_SPRITE = (id) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/shiny/${id}.png`;
const CRY = (id, legacy) => `https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/${legacy ? "legacy" : "latest"}/${id}.ogg`;
const GROWTH = { slow: "Lente", medium: "Moyenne", fast: "Rapide", "medium-slow": "Parabolique",
  "slow-then-very-fast": "Erratique", "fast-then-very-slow": "Fluctuante" };

// Extensions (DLC) : leurs attaques sont rangées sous le jeu de base dans PokeAPI.
const VG_FALLBACK = {
  "the-isle-of-armor": "sword-shield",
  "the-crown-tundra": "sword-shield",
  "the-teal-mask": "scarlet-violet",
  "the-indigo-disk": "scarlet-violet",
  "mega-dimension": "legends-za",
};
// Versions japonaises ou sans région : masquées du sélecteur.
const HIDDEN_VERSIONS = new Set(["red-japan", "green-japan", "blue-japan", "champions"]);
const GEN_LABEL = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];
export const STAT_LABELS = ["PV", "Attaque", "Défense", "Atq. Spé.", "Déf. Spé.", "Vitesse"];
export const DAMAGE_CLASS = { physical: "Physique", special: "Spéciale", status: "Statut" };

export const app = document.getElementById("app");

export let DB = null; // index.json
export let MOVES = null; // moves.json (chargé à la demande)
export let LOCS = null; // locations.json (chargé à la demande)
export let LOCNAMES = null; // clé de lieu -> [id, nom]
export let MAPS = null; // région -> carte
export let ABILITIES = null; // abilities.json : id -> [nom, description]
let MACHINES = null; // machines.json : jeu -> {attaque: "CT01"}
const pokemonCache = new Map();
const listState = { q: "", gen: "", type: "", game: "", own: "", sort: "" };
let currentKey = localStorage.getItem("pkmndex.game") || "emeraude-stinj";

// ---------------------------------------------------------------- utilitaires
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const pad = (n) => String(n).padStart(4, "0");
export const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export async function getJSON(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path} : ${r.status}`);
  return r.json();
}
export async function loadPokemon(id) {
  if (!pokemonCache.has(id)) pokemonCache.set(id, getJSON(`data/pokemon/${id}.json`));
  return pokemonCache.get(id);
}
export const species = (id) => DB.speciesById.get(id);
export const typeBadge = (t) => `<span class="type t-${t}">${esc(DB.types[t] || t)}</span>`;

export function currentVersion() {
  return DB.versions.find((v) => v.key === currentKey) || DB.versions[0];
}
export function setGame(key) {
  currentKey = key;
  localStorage.setItem("pkmndex.game", key);
}
export const visibleVersions = () => DB.versions.filter((v) => !HIDDEN_VERSIONS.has(v.key));
export const inGame = (sp, v) => sp[5].includes(DB.versionGroups[movesVg(v)]);
export function movesVg(version) {
  return VG_FALLBACK[version.vg] || version.vg;
}
function vgOrder(vgName) {
  const v = DB.versions.find((x) => x.vg === vgName);
  return v ? v.order : 0;
}

// ---------------------------------------------------------------- collection
// Pokémon attrapés, par jeu : { clé du jeu: [numéros] }, gardé sur l'appareil.
const COLL_KEY = "pkmndex.collection";
let COLL = (() => {
  try { return Object.fromEntries(Object.entries(JSON.parse(localStorage.getItem(COLL_KEY)) || {}).map(([k, v]) => [k, new Set(v)])); }
  catch { return {}; }
})();
const saveColl = () => localStorage.setItem(COLL_KEY, JSON.stringify(Object.fromEntries(
  Object.entries(COLL).filter(([, v]) => v.size).map(([k, v]) => [k, [...v].sort((a, b) => a - b)]))));
export const isCaught = (key, id) => !!COLL[key]?.has(id);
// Jeu où l'on coche les Pokémon depuis la liste (choisi une fois, retenu).
let collKey = localStorage.getItem("pkmndex.collGame") || "";
const setCollKey = (k) => { collKey = k; localStorage.setItem("pkmndex.collGame", k); };
export function setCaught(key, id, on) {
  COLL[key] ??= new Set();
  if (on) COLL[key].add(id); else COLL[key].delete(id);
  saveColl();
}

export const caughtCount = (key) => DB.species.filter((s) => isCaught(key, s[0])).length;
// La liste s'ouvrira sur ce jeu, sans autre filtre que la collection (« caught », « missing » ou tout).
export function showCollection(key, own = "") {
  setCollKey(key);
  Object.assign(listState, { q: "", gen: "", type: "", game: "", own });
}

function exportCollection() {
  const blob = new Blob([localStorage.getItem(COLL_KEY) || "{}"], { type: "application/json" });
  const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: `pkmndex-collection-${new Date().toISOString().slice(0, 10)}.json` });
  a.click();
  URL.revokeObjectURL(a.href);
}
function importCollection(file, done) {
  file.text().then((text) => {
    const data = JSON.parse(text);
    if (typeof data !== "object" || Array.isArray(data)) throw new Error("format");
    for (const [k, ids] of Object.entries(data)) {
      if (!DB.versions.some((v) => v.key === k) || !Array.isArray(ids)) continue;
      COLL[k] ??= new Set();
      for (const id of ids) if (DB.speciesById.has(+id)) COLL[k].add(+id);
    }
    saveColl();
    done("Collection restaurée.");
  }).catch(() => done("Ce fichier n'est pas une sauvegarde de collection PkmnDEX."));
}

// ---------------------------------------------------------------- jeux
// Jeux groupés : la ROM perso d'abord, puis par génération.
export function groupedVersions(filter = () => true) {
  const groups = new Map();
  for (const v of visibleVersions()) {
    if (!filter(v)) continue;
    const group = v.custom ? "ROM perso" : `Génération ${GEN_LABEL[v.gen]}`;
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(v);
  }
  return [...groups].sort(([a], [b]) => (b === "ROM perso") - (a === "ROM perso"));
}

// ---------------------------------------------------------------- liste
function renderList() {
  document.title = "PkmnDEX · Pokédex";
  const typeOptions = Object.entries(DB.types)
    .filter(([k]) => !["unknown", "shadow", "stellar"].includes(k))
    .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  app.innerHTML = `
    <section class="filters" aria-label="Recherche et filtres">
      <input id="q" type="search" placeholder="Nom ou numéro…" aria-label="Nom ou numéro" autocomplete="off" value="${esc(listState.q)}">
      <select id="own" aria-label="Collection"><option value="">Collection</option><option value="missing">Manquants</option><option value="caught">Attrapés</option></select>
      <select id="sort" aria-label="Tri"><option value="">Tri</option><option value="name">Nom (A à Z)</option><option value="total">Total des stats</option>${STAT_LABELS.map((l, i) => `<option value="${i}">${l}</option>`).join("")}</select>
      <select id="gen" aria-label="Génération"><option value="">Génération</option>${GEN_LABEL.slice(1).map((g, i) => `<option value="${i + 1}">Gén. ${g}</option>`).join("")}</select>
      <select id="type" aria-label="Type"><option value="">Type</option>${typeOptions}</select>
      <select id="game" aria-label="Jeu"><option value="">Jeu</option>${groupedVersions().map(([g, vs]) =>
        `<optgroup label="${g}">${vs.map((v) => `<option value="${v.key}">${esc(v.name)}</option>`).join("")}</optgroup>`).join("")}</select>
    </section>
    <section id="coll" class="coll" hidden></section>
    <p id="count" class="muted"></p>
    <ul id="grid" class="grid"></ul>`;
  const $ = (id) => document.getElementById(id);
  $("own").value = listState.own;
  $("sort").value = listState.sort;
  $("gen").value = listState.gen;
  $("type").value = listState.type;
  $("game").value = listState.game;
  const update = () => {
    listState.q = $("q").value; listState.gen = $("gen").value;
    listState.type = $("type").value; listState.game = $("game").value;
    listState.own = $("own").value; listState.sort = $("sort").value;
    if (listState.game) { setGame(listState.game); setCollKey(listState.game); }
    drawGrid();
    // Filtré en cours de défilement : revenir au premier résultat, juste sous la barre.
    const gap = $("count").getBoundingClientRect().top - app.querySelector(".filters").getBoundingClientRect().bottom - 8;
    if (gap < 0) window.scrollBy(0, gap);
  };
  ["q", "own", "sort", "gen", "type", "game"].forEach((id) => $(id).addEventListener("input", update));
  // Pokéball d'une carte : marque le Pokémon comme attrapé dans le jeu filtré.
  $("grid").addEventListener("click", (e) => {
    const ball = e.target.closest(".ball");
    if (!ball) return;
    e.preventDefault();
    const id = +ball.dataset.id, on = !isCaught(collKey, id);
    setCaught(collKey, id, on);
    if (listState.own) drawGrid();
    else { ball.setAttribute("aria-pressed", on); ball.closest(".card").classList.toggle("caught", on); drawCollBar(); }
  });
  drawGrid();
  // Au doigt, ne pas ouvrir le clavier sans que la recherche ait été touchée.
  if (matchMedia("(hover: hover) and (pointer: fine)").matches) $("q").focus({ preventScroll: true });
}

// Barre de collection : progression dans le jeu filtré, sauvegarde.
function drawCollBar() {
  const box = document.getElementById("coll");
  if (!DB.versions.some((x) => x.key === collKey)) setCollKey(listState.game || currentKey);
  const v = DB.versions.find((x) => x.key === collKey);
  const vgId = DB.versionGroups[movesVg(v)];
  const all = DB.species.filter((s) => s[5].includes(vgId));
  const got = all.filter((s) => isCaught(v.key, s[0])).length;
  const pct = all.length ? Math.round((got / all.length) * 100) : 0;
  box.hidden = false;
  box.innerHTML = `
    <div class="coll-head"><label><strong>Ma collection dans</strong> <select id="coll-game">${groupedVersions().map(([g, vs]) =>
        `<optgroup label="${g}">${vs.map((x) => `<option value="${x.key}" ${x.key === v.key ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</optgroup>`).join("")}</select></label>
      <span>${got} / ${all.length} attrapés (${pct} %)</span></div>
    <div class="progress"><span style="width:${pct}%"></span></div>
    <p id="coll-seko" class="small" hidden></p>
    <div class="coll-tools">
      <span class="muted small">Touchez la Poké Ball d'une carte pour cocher le Pokémon dans ce jeu.</span>
      <span class="coll-save"><button type="button" id="coll-export">Sauvegarder</button>
      <label class="button">Restaurer<input type="file" id="coll-import" accept="application/json,.json" hidden></label></span>
    </div>
    <p id="coll-msg" class="muted small" hidden></p>`;
  // Émeraude Stinj : le prochain cadeau du Prof. Seko.
  if (v.custom) sekoBrief().then((h) => {
    const p = document.getElementById("coll-seko");
    if (p && collKey === v.key) { p.innerHTML = `Prof. Seko : ${h}`; p.hidden = false; }
  }).catch((e) => console.warn("Prof. Seko :", e));
  document.getElementById("coll-game").addEventListener("change", (e) => { setCollKey(e.target.value); drawGrid(); });
  document.getElementById("coll-export").addEventListener("click", exportCollection);
  document.getElementById("coll-import").addEventListener("change", (e) => {
    const f = e.target.files[0];
    if (f) importCollection(f, (msg) => { drawGrid(); const m = document.getElementById("coll-msg"); m.textContent = msg; m.hidden = false; });
  });
}

function drawGrid() {
  const filterGame = listState.game && DB.versions.find((v) => v.key === listState.game);
  const vgId = filterGame && DB.versionGroups[movesVg(filterGame)];
  const q = norm(listState.q.trim());
  if (!DB.versions.some((x) => x.key === collKey)) setCollKey(listState.game || currentKey);
  const collVg = DB.versionGroups[movesVg(DB.versions.find((x) => x.key === collKey))];
  const list = DB.species.filter(([id, fr, en, types, gen, vgs]) => {
    if (listState.gen && gen !== +listState.gen) return false;
    if (listState.type && !types.includes(listState.type)) return false;
    if (vgId && !vgs.includes(vgId)) return false;
    if (listState.own && (!vgs.includes(collVg) || isCaught(collKey, id) !== (listState.own === "caught"))) return false;
    if (q && !(norm(fr).includes(q) || norm(en).includes(q) || String(id) === q.replace(/^#?0*/, ""))) return false;
    return true;
  });
  // Tri par nom ou par statistique (la plus haute d'abord) ; sinon, l'ordre du Pokédex.
  const value = listState.sort === "total" ? (s) => s[6].reduce((a, b) => a + b, 0) : /^\d$/.test(listState.sort) ? (s) => s[6][+listState.sort] : null;
  if (value) list.sort((a, b) => value(b) - value(a) || a[0] - b[0]);
  else if (listState.sort === "name") list.sort((a, b) => a[1].localeCompare(b[1], "fr"));
  const label = listState.sort === "total" ? "Total" : STAT_LABELS[listState.sort];
  document.getElementById("count").textContent = `${list.length} Pokémon`;
  drawCollBar();
  const key = collKey;
  document.getElementById("grid").innerHTML = list.map((s) => { const [id, fr, , types, , vgs] = s; return `
    <li><a class="card${key && isCaught(key, id) ? " caught" : ""}" href="#/pokemon/${id}">
      ${vgs.includes(collVg) ? `<button type="button" class="ball" data-id="${id}" aria-pressed="${isCaught(key, id)}" aria-label="Attrapé dans ce jeu" title="Attrapé dans ce jeu"></button>` : ""}
      <img crossorigin="anonymous" src="${SPRITE(id)}" alt="" loading="lazy" width="96" height="96">
      <span class="num">#${pad(id)}</span>
      <span class="name">${esc(fr)}</span>
      <span class="types">${types.map(typeBadge).join("")}</span>
      ${value ? `<span class="stat-pill">${label} <strong>${value(s)}</strong></span>` : ""}
    </a></li>`; }).join("");
}

// ---------------------------------------------------------------- fiche
async function renderPokemon(id) {
  const sp = species(id);
  if (!sp) { app.innerHTML = `<p>Pokémon introuvable. <a href="#/">Retour à la liste</a></p>`; return; }
  app.innerHTML = `<p class="loading">Chargement de ${esc(sp[1])}…</p>`;
  const [p] = await Promise.all([loadPokemon(id), ensureMoves(), ensureLocations(), ensureAbilities(), ensureMachines()]);
  document.title = `${p.name} · PkmnDEX`;
  const prev = species(id - 1), next = species(id + 1);
  // Jeu affiché : le dernier choisi s'il contient ce Pokémon, sinon la ROM perso (qui les a tous).
  if (!inGame(sp, currentVersion())) setGame((visibleVersions().find((v) => v.custom) || visibleVersions().find((v) => inGame(sp, v))).key);

  app.innerHTML = `
    <nav class="pager">
      ${prev ? `<a href="#/pokemon/${prev[0]}">← #${pad(prev[0])} ${esc(prev[1])}</a>` : "<span></span>"}
      <a href="#/">Liste</a>
      ${next ? `<a href="#/pokemon/${next[0]}">#${pad(next[0])} ${esc(next[1])} →</a>` : "<span></span>"}
    </nav>
    <article class="sheet">
      <header class="hero">
        <div class="art">
          <img id="artwork" crossorigin="anonymous" src="${ARTWORK(id)}" alt="${esc(p.name)}" width="220" height="220">
          <p class="art-tools">
            <button type="button" id="coll-btn" aria-pressed="false"></button>
            <button type="button" id="shiny" aria-pressed="false" title="Voir la version chromatique">✨ Chromatique</button>
            ${p.cry?.[0] || p.cry?.[1] ? `<button type="button" id="cry" title="Écouter le cri">🔊 Cri</button>` : ""}
            <a class="button" href="#/comparer/${id}">⚖ Comparer</a>
            <button type="button" id="team-btn" title="Ajouter à mon équipe dans le jeu affiché">＋ Équipe</button>
          </p>
          <div id="coll-panel" class="coll-panel"></div>
        </div>
        <div>
          <p class="num">#${pad(id)} · Génération ${GEN_LABEL[p.gen]}</p>
          <h1>${esc(p.name)} <small>${esc(p.en)}</small></h1>
          <p class="genus">${esc(p.genus)}</p>
          <p class="types">${p.types.map(typeBadge).join("")}</p>
          <p class="muted">Taille ${(p.height / 10).toLocaleString("fr-FR")} m · Poids ${(p.weight / 10).toLocaleString("fr-FR")} kg</p>
          <p class="flavor">${esc(p.flavor)}</p>
        </div>
        <div class="stats">${statsHtml(p.stats)}</div>
      </header>
      <section class="games"><h2>Jeux</h2>${gamesHtml(p, sp)}</section>
      <div id="per-game"></div>
    </article>`;
  const drawColl = bindCollPanel(p, sp);
  const pick = (key) => {
    setGame(key);
    drawColl();
    for (const b of app.querySelectorAll(".game-chip")) b.setAttribute("aria-pressed", b.dataset.game === key);
    drawPerGame(p, drawColl);
  };
  for (const b of app.querySelectorAll(".game-chip")) b.addEventListener("click", () => {
    pick(b.dataset.game);
    // Sur mobile, les informations du jeu sont sous la liste : on les amène à l'écran.
    const banner = document.querySelector(".game-banner");
    if (banner.getBoundingClientRect().top > innerHeight * 0.7) banner.scrollIntoView({ behavior: "smooth", block: "center" });
  });
  pick(currentKey);
  bindArt(p);
  const teamBtn = document.getElementById("team-btn");
  teamBtn.addEventListener("click", () => { teamBtn.textContent = addToTeam(currentKey, id); });
  window.scrollTo(0, 0);
}

// Collection sur la fiche : le bouton ajoute ou retire le Pokémon dans le jeu affiché ;
// juste dessous, l'état dans ce jeu et la liste des autres jeux à cocher.
// Renvoie la fonction qui remet le tout à jour (changement de jeu, case « attrapé »).
function bindCollPanel(p, sp) {
  const btn = document.getElementById("coll-btn"), panel = document.getElementById("coll-panel");
  const games = groupedVersions((v) => inGame(sp, v)).flatMap(([, vs]) => vs);
  panel.innerHTML = `<p class="small" aria-live="polite"><span id="coll-state"></span> <a id="coll-link" href="#/">Voir ma collection</a></p>
    ${games.length > 1 ? `<details><summary id="coll-more"></summary><div class="coll-games">${games.map((v) =>
      `<button type="button" data-game="${v.key}">${esc(v.name.replace(" (ROM perso)", ""))}</button>`).join("")}</div></details>` : ""}`;
  const draw = () => {
    const on = isCaught(currentKey, p.id), name = esc(currentVersion().name.replace(" (ROM perso)", ""));
    btn.textContent = on ? "✓ Dans ma collection" : "＋ Collection";
    btn.setAttribute("aria-pressed", on);
    btn.title = on ? "Retirer de ma collection dans le jeu affiché" : "Ajouter à ma collection dans le jeu affiché";
    document.getElementById("coll-state").innerHTML = on ? `Attrapé dans <strong>${name}</strong>.` : `Pas encore attrapé dans <strong>${name}</strong>.`;
    document.getElementById("coll-link").hidden = !on;
    const n = games.filter((v) => isCaught(v.key, p.id)).length;
    const more = document.getElementById("coll-more");
    if (more) more.textContent = `Choisir les jeux${n ? ` (${n} coché${n > 1 ? "s" : ""})` : ""}`;
    for (const b of panel.querySelectorAll("[data-game]")) {
      const caught = isCaught(b.dataset.game, p.id);
      b.setAttribute("aria-pressed", caught);
      document.querySelector(`.game-chip[data-game="${b.dataset.game}"]`)?.classList.toggle("caught", caught);
    }
    document.querySelector(`.game-chip[data-game="${currentKey}"]`)?.classList.toggle("caught", on);
    const own = document.getElementById("own-mon");
    if (own) own.checked = on;
  };
  const toggle = (key) => { setCaught(key, p.id, !isCaught(key, p.id)); draw(); };
  btn.addEventListener("click", () => toggle(currentKey));
  panel.addEventListener("click", (e) => {
    const b = e.target.closest("[data-game]");
    if (b) toggle(b.dataset.game);
    // La liste s'ouvre sur les Pokémon attrapés dans le jeu affiché, sans autre filtre.
    if (e.target.id === "coll-link") {
      showCollection(currentKey, "caught");
    }
  });
  return draw;
}

// Illustration normale / chromatique, et cri.
function bindArt(p) {
  const img = document.getElementById("artwork"), btn = document.getElementById("shiny");
  const show = (shiny) => {
    img.classList.remove("pixel");
    img.onerror = () => { img.onerror = null; img.src = shiny ? SHINY_SPRITE(p.id) : SPRITE(p.id); img.classList.add("pixel"); };
    img.src = ARTWORK(p.id, shiny);
    img.alt = shiny ? `${p.name} chromatique` : p.name;
    btn.setAttribute("aria-pressed", shiny);
  };
  show(false);
  btn.addEventListener("click", () => show(btn.getAttribute("aria-pressed") !== "true"));
  const cry = document.getElementById("cry");
  if (!cry) return;
  let audio = null;
  cry.addEventListener("click", async () => {
    try {
      if (!audio) {
        // Téléchargé en entier (et non en flux) pour que le cri reste disponible hors ligne.
        const res = await fetch(CRY(p.id, !p.cry[0]));
        audio = new Audio(URL.createObjectURL(await res.blob()));
      }
      audio.currentTime = 0;
      await audio.play();
    } catch {
      cry.textContent = "🔇 Cri indisponible";
    }
  });
}

// Lieu ou marche à suivre connus dans ce jeu (la ROM dit comment obtenir ceux qui n'ont pas de lieu).
const findable = (p, v) => !!(p.enc[v.key] || []).length || (!!v.custom && p.howto?.[v.key] !== "non trouvé");

// Tous les jeux où le Pokémon est présent ; un point vert signale un lieu de capture.
function gamesHtml(p, sp) {
  const groups = groupedVersions((v) => inGame(sp, v));
  const n = groups.reduce((a, [, vs]) => a + vs.length, 0);
  const catchable = groups.flatMap(([, vs]) => vs).filter((v) => findable(p, v)).length;
  return `<p class="muted small">Présent dans ${n} jeu${n > 1 ? "x" : ""}, dont ${catchable} avec un lieu de capture
      <span class="dot"></span>. Touchez un jeu pour voir ses évolutions, lieux et attaques.</p>
    <div class="game-groups">${groups.map(([g, vs]) => `
      <div class="game-group${vs[0].custom ? " rom" : ""}"><span class="game-gen">${g.replace("Génération ", "Gén. ")}</span>
        ${vs.map((v) => `<button type="button" class="game-chip${isCaught(v.key, p.id) ? " caught" : ""}" data-game="${v.key}" aria-pressed="false">${esc(v.name.replace(" (ROM perso)", ""))}${
          findable(p, v) ? '<span class="dot" title="Lieu de capture connu"></span>' : ""}</button>`).join("")}
      </div>`).join("")}</div>`;
}

function drawPerGame(p, drawColl) {
  const version = currentVersion();
  document.getElementById("per-game").innerHTML = `
    <p class="game-banner">Informations pour <strong>Pokémon ${esc(version.name)}</strong>
      <label class="own"><input type="checkbox" id="own-mon" ${isCaught(version.key, p.id) ? "checked" : ""}> Je l'ai attrapé dans ce jeu</label></p>
    ${p.forms?.length ? `<section><h2>Formes</h2>${formsHtml(p, version)}</section>` : ""}
    <section><h2>Faiblesses et résistances</h2>${matchupHtml(p, version)}</section>
    <section><h2>Talents</h2>${abilitiesHtml(p, version)}</section>
    <section><h2>Évolutions</h2>${evolutionHtml(p, version)}</section>
    <section><h2>Où le capturer</h2>${encountersHtml(p, version)}</section>
    <section><h2>Capture et élevage</h2>${breedingHtml(p, version)}</section>
    <section><h2>Attaques</h2>${movesHtml(p, version)}</section>`;
  bindMoveTabs();
  document.getElementById("own-mon").addEventListener("change", (e) => {
    setCaught(version.key, p.id, e.target.checked);
    drawColl();
  });
  bindMap();
}

// ---------------------------------------------------------------- données selon le jeu
// past* : [[dernière génération concernée, valeur], ...] ; custom : réglages de la ROM perso.
function pastValue(list, gen, current) {
  const hit = (list || []).find(([g]) => gen <= g);
  return hit ? hit[1] : current;
}
export const typesIn = (p, v) => p.custom?.[v.key]?.types || pastValue(p.pastTypes, v.gen, p.types);
export const abilitiesIn = (p, v) => p.custom?.[v.key]?.abil || pastValue(p.pastAbil, v.gen, p.abil);
const breedIn = (p, v) => p.custom?.[v.key]?.breed || p.breed;

function matchupHtml(p, version) {
  const chart = DB.typeCharts[version.gen] || DB.typeCharts[9];
  const types = typesIn(p, version).filter((t) => chart[t]);
  const mult = {};
  for (const atk of Object.keys(chart)) mult[atk] = types.reduce((m, def) => m * (chart[atk][def] ?? 1), 1);
  const rows = [[4, "Très vulnérable (×4)"], [2, "Vulnérable (×2)"], [0.5, "Résiste (×½)"], [0.25, "Résiste bien (×¼)"], [0, "Immunisé (×0)"]]
    .map(([m, label]) => [label, Object.keys(mult).filter((t) => mult[t] === m)])
    .filter(([, ts]) => ts.length);
  const changed = typesIn(p, version).join() !== p.types.join();
  return `${changed ? `<p class="muted small">Dans ce jeu, ${esc(p.name)} est de type ${typesIn(p, version).map((t) => esc(DB.types[t])).join(" / ")}.</p>` : ""}
    <table class="matchup">${rows.map(([label, ts]) => `<tr><th>${label}</th><td><span class="types">${ts.map(typeBadge).join("")}</span></td></tr>`).join("")}</table>
    <p class="muted small">Dégâts reçus des attaques de chaque type (sans tenir compte des talents).</p>`;
}

// Multiplicateurs de dégâts reçus pour une liste de types.
export function weaknesses(types, gen) {
  const chart = DB.typeCharts[gen] || DB.typeCharts[9];
  const mult = {};
  for (const atk of Object.keys(chart)) mult[atk] = types.filter((t) => chart[t]).reduce((m, def) => m * (chart[atk][def] ?? 1), 1);
  return mult;
}

const FORM_KIND = { mega: "Méga-Évolution", primal: "Primo-Résurgence", gmax: "Gigamax", alola: "Forme d'Alola",
  galar: "Forme de Galar", hisui: "Forme de Hisui", paldea: "Forme de Paldea", other: "Autre forme" };
function formsHtml(p, version) {
  const here = (f) => f.vgs.includes(version.vg) || f.vgs.includes(movesVg(version));
  const forms = [...p.forms].sort((a, b) => here(b) - here(a));
  return `<div class="forms">${forms.map((f) => {
    const mult = weaknesses(f.types, version.custom ? 9 : version.gen);
    const weak = Object.keys(mult).filter((t) => mult[t] >= 2).sort((a, b) => mult[b] - mult[a]);
    const total = f.stats.reduce((a, b) => a + b, 0);
    const diff = total - p.stats.reduce((a, b) => a + b, 0);
    return `<article class="form-card${here(f) ? "" : " absent"}">
      <img crossorigin="anonymous" src="${ARTWORK(f.id)}" alt="" width="96" height="96" loading="lazy"
        onerror="this.onerror=null;this.src='https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${f.id}.png';this.classList.add('pixel')">
      <div>
        <p class="num">${FORM_KIND[f.kind]} · ${here(f) ? '<strong class="ok">dans ce jeu</strong>' : "pas dans ce jeu"}</p>
        <h3>${esc(f.name)}</h3>
        <p class="types">${f.types.map(typeBadge).join("")}</p>
        <p class="small">Statistiques : ${f.stats.map((v, i) => `<abbr title="${STAT_LABELS[i]}">${["PV", "Att", "Déf", "AtS", "DéS", "Vit"][i]}</abbr> ${v}`).join(" · ")}
          · <strong>Total ${total}</strong>${diff ? ` (${diff > 0 ? "+" : ""}${diff})` : ""}</p>
        ${f.abil.length ? `<p class="small">Talents : ${f.abil.map(([id, h]) => `<a href="#/talent/${id}">${esc(ABILITIES[id]?.[0] || "?")}</a>${h ? " (caché)" : ""}`).join(", ")}</p>` : ""}
        ${weak.length ? `<p class="small">Faible face à : ${weak.map((t) => `${typeBadge(t)}${mult[t] === 4 ? "<small>×4</small>" : ""}`).join(" ")}</p>` : ""}
      </div>
    </article>`;
  }).join("")}</div>`;
}

function abilitiesHtml(p, version) {
  if (version.gen < 3) return `<p class="muted">Les talents n'existent pas encore dans ce jeu (ils arrivent en 3<sup>e</sup> génération).</p>`;
  const list = abilitiesIn(p, version).filter(([, hidden]) => !hidden || version.gen >= 5);
  if (!list.length) return `<p class="muted">Aucun talent connu.</p>`;
  return `<ul class="abilities">${list.map(([id, hidden]) => {
    const [name, desc] = ABILITIES[id] || ["?", ""];
    return `<li><a href="#/talent/${id}"><strong>${esc(name)}</strong></a>${hidden ? ' <span class="badge">Talent caché</span>' : ""}<br><span class="muted">${esc(desc)}</span></li>`;
  }).join("")}</ul>`;
}

function breedingHtml(p, version) {
  const [capture, gender, hatch, eggs, happiness, growth] = breedIn(p, version);
  const genderText = gender < 0 ? "Asexué" : gender === 0 ? "♂ 100 %" : gender === 8 ? "♀ 100 %"
    : `♂ ${String(100 - gender * 12.5).replace(".", ",")} % · ♀ ${String(gender * 12.5).replace(".", ",")} %`;
  // Pas par cycle d'éclosion : 256 jusqu'en 4G (environ), 257 en 5G-7G, 128 depuis la 8G.
  const steps = version.gen >= 8 ? 128 : version.gen >= 5 ? 257 : 256;
  const noEggs = eggs.includes("no-eggs");
  const shiny = version.shiny ? `1 sur ${version.shiny[0].toLocaleString("fr-FR")} (1 sur ${version.shiny[1]} avec le Charme Chroma)`
    : version.gen < 2 ? "Pas de chromatiques dans ce jeu" : version.gen < 6 ? "1 sur 8 192" : "1 sur 4 096";
  const rows = [
    ["Taux de capture", `${capture} sur 255`],
    ["Sexe", genderText],
    ...(version.gen >= 2 ? [
      ["Groupes d'Œufs", eggs.map((g) => esc(DB.eggGroups[g] || g)).join(", ")],
      ["Éclosion", noEggs ? "Ne se reproduit pas" : `${hatch} cycles (environ ${(hatch * steps).toLocaleString("fr-FR")} pas)`],
      ["Bonheur de départ", happiness],
    ] : []),
    ["Courbe d'expérience", GROWTH[growth] || growth || "?"],
    ["Chance chromatique", shiny],
  ];
  return `<table class="breed">${rows.map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("")}</table>`;
}

function statsHtml(stats) {
  const total = stats.reduce((a, b) => a + b, 0);
  return `<table class="stat-table">${stats.map((s, i) => `
    <tr><th>${STAT_LABELS[i]}</th><td>${s}</td>
    <td class="bar"><span style="width:${Math.min(100, (s / 200) * 100)}%"></span></td></tr>`).join("")}
    <tr class="total"><th>Total</th><td>${total}</td><td></td></tr></table>`;
}

// ---------------------------------------------------------------- évolutions
// Choisit les conditions d'évolution valables pour le jeu : celles du groupe de
// versions exact, sinon les plus récentes antérieures au jeu.
export function detailsForGame(details, version) {
  if (!details.length) return [];
  const vg = movesVg(version);
  const exact = details.filter((d) => d.vg === vg);
  if (exact.length) return exact;
  const before = details.filter((d) => !d.vg || vgOrder(d.vg) <= version.order);
  if (!before.length) return [];
  const best = Math.max(...before.map((d) => vgOrder(d.vg)));
  return before.filter((d) => vgOrder(d.vg) === best);
}

const TIME = { day: "le jour", night: "la nuit", dusk: "au crépuscule", "full-moon": "à la pleine lune" };
const TRIGGER = {
  none: "Impossible dans ce jeu", "level-up": "Montée de niveau", trade: "Échange", "use-item": "Objet", shed: "Place libre dans l'équipe (et une Poké Ball)",
  spin: "Faire tourner le personnage", "tower-of-darkness": "Tour des Ténèbres", "tower-of-waters": "Tour des Eaux",
  "three-critical-hits": "3 coups critiques en un combat", "take-damage": "Subir des dégâts", other: "Condition spéciale",
  "agile-style-move": "Style Rapide", "strong-style-move": "Style Puissant", "recoil-damage": "Dégâts de recul",
  "use-move": "Utiliser une capacité", "gimmighoul-coins": "Pièces de Mordudor",
};

export function describeEvolution(d) {
  const parts = [];
  if (d.t === "none") parts.push(TRIGGER.none);
  else if (d.t === "level-up") parts.push(d.min_level ? `Niveau ${d.min_level}` : "Montée de niveau");
  else if (d.t === "use-item") parts.push(d.item ? `Utiliser ${esc(d.item)}` : "Utiliser un objet");
  else if (d.t === "trade") parts.push("Échange");
  else parts.push(TRIGGER[d.t] || esc(d.t || "Condition spéciale"));
  if (d.t !== "level-up" && d.min_level) parts.push(`niveau ${d.min_level} minimum`);
  if (d.held_item) parts.push(`en tenant ${esc(d.held_item)}`);
  if (d.trade_species) parts.push(`contre ${esc(species(d.trade_species)?.[1])}`);
  if (d.min_happiness) parts.push(`bonheur ≥ ${d.min_happiness}`);
  if (d.min_affection) parts.push(`affection ≥ ${d.min_affection}`);
  if (d.min_beauty) parts.push(`beauté ≥ ${d.min_beauty}`);
  if (d.known_move) parts.push(`en connaissant ${esc(MOVES[d.known_move]?.[0])}`);
  if (d.used_move) parts.push(`après avoir utilisé ${esc(MOVES[d.used_move]?.[0])}${d.min_move_count ? ` ${d.min_move_count} fois` : ""}`);
  if (d.known_move_type) parts.push(`en connaissant une attaque de type ${esc(d.known_move_type)}`);
  if (d.location) parts.push(`à ${esc(LOCS.locations[d.location]?.[0] || "un lieu précis")}`);
  if (d.region) parts.push(`(région ${esc(d.region)})`);
  if (d.time_of_day) parts.push(TIME[d.time_of_day] || esc(d.time_of_day));
  if (d.gender === 1) parts.push("femelle uniquement");
  if (d.gender === 2) parts.push("mâle uniquement");
  if (d.party_species) parts.push(`avec ${esc(species(d.party_species)?.[1])} dans l'équipe`);
  if (d.party_type) parts.push(`avec un Pokémon de type ${esc(d.party_type)} dans l'équipe`);
  if (d.relative_physical_stats === 1) parts.push("Attaque > Défense");
  if (d.relative_physical_stats === -1) parts.push("Attaque < Défense");
  if (d.relative_physical_stats === 0) parts.push("Attaque = Défense");
  if (d.needs_overworld_rain) parts.push("sous la pluie");
  if (d.turn_upside_down) parts.push("console retournée");
  if (d.min_steps) parts.push(`après ${d.min_steps} pas`);
  if (d.min_damage_taken) parts.push(`après avoir subi ${d.min_damage_taken} PV de dégâts`);
  if (d.needs_multiplayer) parts.push("en mode multijoueur");
  if (d.note) parts.push(esc(d.note));
  if (d.form_note) parts.push(`donne la ${esc(d.form_note)}`);
  if (d.no) parts.push(`<strong>objet introuvable dans ce jeu${d.t === "none" ? ` : ${esc(d.no)}` : ""}</strong>`);
  return parts.join(", ");
}

function evolutionHtml(p, version) {
  if (!p.evo) return `<p class="muted">Aucune donnée d'évolution.</p>`;
  const node = (n, isRoot, parent = null) => {
    const sp = species(n.s);
    if (!sp) return "";
    const absent = sp[4] > version.gen;
    const parentAbsent = parent && parent[4] > version.gen;
    let conds = isRoot ? [] : detailsForGame(n.d, version);
    if (!isRoot && !conds.length) conds = n.d; // pas de donnée pour ce jeu : on montre ce qu'on a
    const children = n.to.map((c) => node(c, false, sp)).filter(Boolean);
    return `<li class="${absent ? "absent" : ""}">
      ${isRoot ? "" : `<div class="evo-cond">${absent || parentAbsent ? "Pas dans ce jeu" : (conds.length ? [...new Set(conds.map(describeEvolution))].join("<br>ou ") : "Condition inconnue")}</div>`}
      <a class="evo-mon ${n.s === p.id ? "current" : ""}" href="#/pokemon/${n.s}">
        <img crossorigin="anonymous" src="${SPRITE(n.s)}" alt="" width="72" height="72" loading="lazy"><span>${esc(sp[1])}</span></a>
      ${children.length ? `<ul>${children.join("")}</ul>` : ""}
    </li>`;
  };
  if (!p.evo.to.length) return `<p class="muted">${esc(p.name)} n'évolue pas.</p>`;
  return `<ul class="evo-tree">${node(p.evo, true)}</ul>`;
}

// ---------------------------------------------------------------- lieux et carte
function encountersHtml(p, version) {
  const list = p.enc[version.key] || [];
  if (!list.length && version.custom) return customHowTo(p, version);
  // Fiche gardée hors ligne depuis une ancienne version, dont les lieux n'existent plus.
  if (list.length && !list.some(([areaId]) => LOCS.areas[areaId])) {
    return `<p class="warn">Cette fiche vient d'une ancienne version du site. Ouvrez-la une fois avec une connexion pour mettre ses lieux à jour.</p>`;
  }
  if (!list.length) {
    const known = Object.keys(p.enc).filter((k) => !HIDDEN_VERSIONS.has(k));
    const names = DB.versions.filter((v) => known.includes(v.key)).map((v) => esc(v.name));
    return `<p class="muted">Aucun lieu de capture connu dans ${esc(version.name)} (évolution, échange, ou donnée absente de PokeAPI).</p>
      ${names.length ? `<p class="muted">Lieux connus dans : ${names.join(", ")}.</p>` : ""}`;
  }
  return placesHtml(list, version);
}

// Carte et tableau des lieux d'une liste de rencontres.
// Nom que la ROM affiche pour ce lieu, s'il diffère du nom officiel (« Chutes Météore » pour Site Météore).
const romName = (id, version) => version?.custom ? LOCS.romNames?.[id] : "";
const romNameHtml = (id, version) => romName(id, version) ? `<span class="rom-name">« ${esc(romName(id, version))} » en jeu</span>` : "";

function placesHtml(list, version) {
  // Regroupe par lieu.
  const byLoc = new Map();
  for (const [areaId, method, min, max, chance, conds] of list) {
    const area = LOCS.areas[areaId];
    if (!area) continue;
    const [locId, sub] = area;
    if (!byLoc.has(locId)) byLoc.set(locId, []);
    byLoc.get(locId).push({ sub, method, min, max, chance, conds });
  }
  // Latias et Latios se promènent sur 20 routes : une seule ligne, qui les nomme toutes.
  const roads = version.custom ? [...byLoc].filter(([, es]) => es.every((e) => e.method === "stinj-roaming")) : [];
  const roamer = roads[0]?.[1][0];
  const roadName = (id) => romName(id, version) || LOCS.locations[id]?.[0] || "?";
  const roaming = roamer ? `<tr><th>Se promène sur les routes</th><td><ul class="enc"><li>${esc(DB.methods[roamer.method])} · niv. ${roamer.min}
    <span class="muted">(${roamer.conds.map(esc).join(", ")})</span></li><li>${roads.map(([id]) => `<a href="#/lieu/${id}">${esc(roadName(id).split(" / ")[0])}</a>`).join(", ")}</li></ul></td></tr>` : "";
  const rows = roaming + [...byLoc].filter(([id]) => !roads.some(([r]) => r === id)).map(([locId, entries]) => {
    const loc = LOCS.locations[locId];
    return `<tr data-loc="${locId}"><th><a href="#/lieu/${locId}">${esc(loc?.[0] || "?")}</a>${romNameHtml(locId, version)}</th><td><ul class="enc">${entries.map((e) => `
      <li>${e.sub ? `<span class="sub">${esc(floorText(e.sub))}</span> ` : ""}${esc(DB.methods[e.method] || e.method)}
        ${e.min ? `· niv. ${e.min === e.max ? e.min : `${e.min}–${e.max}`}` : ""}${e.chance && e.chance < 100 ? ` · ${String(e.chance).replace(".", ",")} %` : ""}
        ${e.conds.length ? `<span class="muted">(${e.conds.map(esc).join(", ")})</span>` : ""}</li>`).join("")}</ul></td></tr>`;
  }).join("");
  return `${mapHtml([...byLoc.keys()], version)}
    <table class="enc-table">${rows}</table>
    <p class="muted small">Le pourcentage indique la probabilité de rencontre dans la zone pour la méthode indiquée.</p>`;
}

// ROM perso, Pokémon sans lieu : les étapes (Œuf, évolutions), puis où trouver celui par qui on commence.
function howToGet(p, get, version) {
  const link = (id) => id === p.id ? `<strong>${esc(p.name)}</strong>` : `<a href="#/pokemon/${id}">${esc(species(id)?.[1])}</a>`;
  const conds = new Map(); // espèce -> conditions pour l'obtenir depuis la précédente
  const walk = (n) => { for (const c of n.to) { conds.set(c.s, [...new Set(detailsForGame(c.d, version).map(describeEvolution))].join(" ou ")); walk(c); } };
  if (get.none) {
    const [from, to, item] = get.none;
    return `<p class="warn">${esc(p.name)} ne peut pas encore être obtenu dans ${esc(version.name)} : pour faire évoluer ${link(from)} en ${link(to)}, il faut
      ${item ? `un objet que le jeu ne donne nulle part (${esc(item)})` : "être dans une région que le jeu n'a pas"}.</p>`;
  }
  walk(p.evo);
  const steps = [`Trouve ${link(get.from)} (lieux ci-dessous).`];
  if (get.egg) steps.push(`Laisse-le avec un <a href="#/pokemon/132">Métamorph</a> à la Pension : l'Œuf donne ${link(get.path[0])}.`);
  for (const id of get.path.slice(1)) steps.push(`Fais-le évoluer en ${link(id)}${conds.get(id) ? ` <span class="muted">(${conds.get(id)})</span>` : ""}.`);
  return `<p>${esc(p.name)} n'apparaît pas dans la nature. Pour l'obtenir :</p>
    <ol class="how-to">${steps.map((s) => `<li>${s}</li>`).join("")}</ol>
    <h3>Où trouver ${esc(species(get.from)?.[1])}</h3>${placesHtml(get.rows, version)}`;
}

// ROM perso, fiche d'une ancienne version (sans « get »). Sans lieu de capture, on explique comment
// (comme le menu « Où trouver un Pokémon ? » du jeu).
function customHowTo(p, version) {
  const how = p.howto?.[version.key], get = p.get?.[version.key];
  if (get) return howToGet(p, get, version);
  if (how === "non trouvé") return `<p class="muted">${esc(p.name)} n'est nulle part dans ${esc(version.name)}.</p>`;
  if (how?.startsWith("Œuf")) {
    const what = how.replace(/^Œuf\s*:\s*/, "").replace(/^laisser/, "laisse").replace("PENSION", "Pension");
    return `<p>${esc(p.name)} sort d'un Œuf : ${esc(what)}.</p>`;
  }
  const parentOf = (n, target, parent = null) => {
    if (n.s === target) return parent;
    for (const c of n.to) { const r = parentOf(c, target, n); if (r !== undefined) return r; }
    return undefined;
  };
  const nodeOf = (n, target) => n.s === target ? n : n.to.map((c) => nodeOf(c, target)).find(Boolean);
  const parent = p.evo ? parentOf(p.evo, p.id) : null;
  if (parent) return `<p>Fais évoluer <a href="#/pokemon/${parent.s}">${esc(species(parent.s)?.[1])}</a>.</p>`;
  const me = p.evo && nodeOf(p.evo, p.id);
  const kids = me ? me.to.map((c) => c.s) : [];
  if (kids.length) {
    const names = kids.map((k) => `<a href="#/pokemon/${k}">${esc(species(k)?.[1])}</a>`).join(" ou ");
    return `<p>${esc(p.name)} sort d'un Œuf : laisse un ${names} et un Métamorph à la Pension.</p>`;
  }
  return `<p class="muted">Pas de lieu de capture connu dans ${esc(version.name)}.</p>`;
}

// Cartes de région : on montre les cartes (et panneaux) du jeu choisi, plus toute
// carte qui contient un lieu où le Pokémon se trouve.
function mapHtml(locIds, version) {
  const found = new Set(locIds.map((id) => LOCS.locations[id]?.[2]).filter(Boolean));
  const inGame = new Set((LOCS.byVersion[version.key] || []).map((id) => LOCS.locations[id]?.[2]));
  const placed = new Set();
  const shown = [];
  const order = [...version.regions.filter((r) => MAPS[r]), ...Object.keys(MAPS).filter((r) => !version.regions.includes(r))];
  for (const region of order) {
    const keys = MAPS[region].nodes.map((n) => n.k);
    keys.forEach((k) => found.has(k) && placed.add(k));
    const hasFound = keys.some((k) => found.has(k));
    const ofGame = version.regions.includes(region) && keys.some((k) => inGame.has(k)) &&
      (!version.custom || (region === version.regions[0] && !found.size));
    if (hasFound || ofGame) shown.push(region);
  }
  const off = [...found].filter((k) => !placed.has(k));
  const offHtml = off.length ? `<p class="off-map"><span class="muted">Hors carte :</span> ${off.map((k) => {
    const [id, name] = LOCNAMES.get(k);
    return `<button type="button" class="chip" data-loc="${id}" data-name="${esc(name)}">${esc(name)}</button>`;
  }).join(" ")}</p>` : "";
  if (!shown.length) return offHtml;
  return `<div class="maps">${shown.map((r) => mapSvg(MAPS[r].img.title || DB.regions[r] || r, MAPS[r], LOCNAMES, found)).join("")}</div>
    <p class="map-caption muted small" id="map-caption">Touchez la carte pour voir le nom d'un lieu.</p>${offHtml}`;
}

function bindMap() {
  const caption = document.getElementById("map-caption");
  app.querySelectorAll(".region-map .hit, .region-map .mark, .off-map .chip").forEach((t) => t.addEventListener("click", () => {
    const here = app.querySelector(`.enc-table tr[data-loc="${t.dataset.loc}"]`);
    if (caption && t.dataset.name) caption.innerHTML = `<a href="#/lieu/${t.dataset.loc}">${esc(t.dataset.name)}</a>${here ? "" : " : pas de rencontre ici"}`;
    const row = app.querySelector(`.enc-table tr[data-loc="${t.dataset.loc}"]`);
    if (!row) return;
    app.querySelectorAll(".enc-table tr.hl, .mark.sel").forEach((e) => e.classList.remove("hl", "sel"));
    row.classList.add("hl"); t.classList.add("sel");
    row.scrollIntoView({ behavior: "smooth", block: "center" });
  }));
}

// ---------------------------------------------------------------- attaques
const moveCells = (id) => {
  const m = MOVES[id] || [`#${id}`];
  return `<td><a href="#/attaque/${id}">${esc(m[0])}</a></td><td>${m[1] ? typeBadge(m[1]) : ""}</td>
    <td>${esc(DAMAGE_CLASS[m[5]] || "")}</td><td>${m[2] ?? "—"}</td><td>${m[3] ?? "—"}</td><td>${m[4] ?? "—"}</td>`;
};
const MOVE_HEAD = "<th>Attaque</th><th>Type</th><th>Catégorie</th><th>Puiss.</th><th>Préc.</th><th>PP</th>";
const byName = (a, b) => (MOVES[a]?.[0] || "").localeCompare(MOVES[b]?.[0] || "", "fr");

// Attaques du jeu : par niveau, CT/CS, reproduction et tuteur (onglets).
function movesHtml(p, version) {
  const pick = (field) => field[version.vg] || field[movesVg(version)] || [];
  const level = p.moves[movesVg(version)] || p.moves[version.vg] || [];
  const mach = MACHINES[version.vg] || MACHINES[movesVg(version)] || {};
  const num = (id) => mach[id] || "";
  const rank = (id) => { const n = num(id); return n ? `${{ CT: 1, DT: 2, CS: 3 }[n.slice(0, 2)] || 4}${n.slice(2).padStart(3, "0")}` : "9"; };
  const tm = [...pick(p.tm || {})].sort((a, b) => rank(a).localeCompare(rank(b)) || byName(a, b));
  const egg = [...pick(p.egg || {})].sort(byName), tutor = [...pick(p.tutor || {})].sort(byName);
  const special = [...pick(p.special || {})].sort((a, b) => byName(a[0], b[0]));
  const tabs = [
    ["level", "Par niveau", level.length, () => `<table class="moves"><thead><tr><th>Niv.</th>${MOVE_HEAD}</tr></thead><tbody>
      ${level.map(([lvl, id]) => `<tr><td>${lvl === 0 ? "Évol." : lvl === 1 ? "Départ" : lvl}</td>${moveCells(id)}</tr>`).join("")}</tbody></table>
      <p class="muted small">« Départ » : attaque connue dès le niveau 1. « Évol. » : apprise au moment de l'évolution.</p>`],
    ["tm", "CT / CS", tm.length, () => `<table class="moves"><thead><tr><th>N°</th>${MOVE_HEAD}</tr></thead><tbody>
      ${tm.map((id) => `<tr><td>${esc(num(id)) || "—"}</td>${moveCells(id)}</tr>`).join("")}</tbody></table>`],
    ["egg", "Reproduction", egg.length, () => `<table class="moves"><thead><tr>${MOVE_HEAD}</tr></thead><tbody>
      ${egg.map((id) => `<tr>${moveCells(id)}</tr>`).join("")}</tbody></table>
      <p class="muted small">Attaques Œuf : transmises par un parent qui les connaît (à la Pension).</p>`],
    ["tutor", "Tuteur", tutor.length, () => `<table class="moves"><thead><tr>${MOVE_HEAD}</tr></thead><tbody>
      ${tutor.map((id) => `<tr>${moveCells(id)}</tr>`).join("")}</tbody></table>
      <p class="muted small">Attaques enseignées par un Donneur de Capacités.</p>`],
    ...(special.length ? [["special", "Autres", special.length, () => `<table class="moves"><thead><tr><th>Moyen</th>${MOVE_HEAD}</tr></thead><tbody>
      ${special.map(([id, how]) => `<tr><td>${esc(how)}</td>${moveCells(id)}</tr>`).join("")}</tbody></table>`]] : []),
  ];
  if (!tabs.some(([, , n]) => n)) return `<p class="muted">Aucune attaque connue pour ${esc(p.name)} dans ce jeu (absent du jeu ou donnée manquante).</p>`;
  const first = tabs.find(([, , n]) => n)[0];
  return `<div class="move-tabs" role="tablist">${tabs.map(([k, label, n]) =>
      `<button type="button" role="tab" data-tab="${k}" aria-selected="${k === first}" ${n ? "" : "disabled"}>${label} <span>${n}</span></button>`).join("")}</div>
    ${tabs.map(([k, , n, html]) => `<div class="move-panel" data-panel="${k}" ${k === first ? "" : "hidden"}>${n ? html() : ""}</div>`).join("")}`;
}

function bindMoveTabs() {
  const tabs = document.querySelectorAll(".move-tabs button");
  for (const t of tabs) t.addEventListener("click", () => {
    for (const b of tabs) b.setAttribute("aria-selected", b === t);
    for (const panel of document.querySelectorAll(".move-panel")) panel.hidden = panel.dataset.panel !== t.dataset.tab;
  });
}

// ---------------------------------------------------------------- routeur
export async function ensureMoves() { MOVES ??= await getJSON("data/moves.json"); }
export async function ensureAbilities() { ABILITIES ??= await getJSON("data/abilities.json"); }
async function ensureMachines() { MACHINES ??= await getJSON("data/machines.json"); }
export async function ensureLocations() {
  if (LOCS) return;
  LOCS = await getJSON("data/locations.json");
  LOCNAMES = new Map(Object.entries(LOCS.locations).map(([id, l]) => [l[2], [id, l[0]]]));
  const regions = await getJSON("data/maps/index.json");
  const maps = await Promise.all(regions.map((r) => getJSON(`data/maps/${r}.json`)));
  MAPS = Object.fromEntries(regions.map((r, i) => [r, maps[i]]));
}

async function route() {
  const m = location.hash.match(/^#\/(pokemon|attaque|talent|lieu)\/(\d+)/);
  const tool = location.hash.match(/^#\/(carte|objets|soluces|comparer|equipe|calcul|rom)(?:\/(.*))?$/);
  const item = location.hash.match(/^#\/objet\/([a-z0-9-]+)$/);
  for (const a of document.querySelectorAll(".mainnav a")) {
    const here = a.getAttribute("href") === (tool ? `#/${tool[1]}` : item ? "#/objets" : "#/");
    if (here) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
  document.getElementById("more")?.classList.toggle("here", !!document.querySelector('.more-panel [aria-current="page"]'));
  try {
    if (item) await renderItem(item[1]);
    else if (tool) await { carte: renderCarte, objets: renderItems, soluces: renderSoluces, comparer: renderCompare, equipe: renderTeam, calcul: renderCalc, rom: renderRom }[tool[1]](tool[2]);
    else if (!m) renderList();
    else await { pokemon: renderPokemon, attaque: renderMove, talent: renderAbility, lieu: renderPlace }[m[1]](+m[2]);
  } catch (e) {
    console.error(e);
    app.innerHTML = navigator.onLine
      ? `<p class="warn">Erreur de chargement : ${esc(e.message)}</p>`
      : `<p class="warn">Pas de connexion et cette fiche n'est pas encore enregistrée sur cet appareil. Utilisez « Tout télécharger » en bas de la liste quand vous êtes en ligne. <a href="#/">Retour à la liste</a></p>`;
  }
}

// ---------------------------------------------------------------- pages Attaque, Talent, Lieu
export const monLink = (id, extra = "") => {
  const sp = species(id);
  return `<a class="mon" href="#/pokemon/${id}"><img crossorigin="anonymous" src="${SPRITE(id)}" alt="" width="48" height="48" loading="lazy"><span>${esc(sp?.[1] || `#${id}`)}</span>${extra}</a>`;
};
export function gameSelectHtml(versions, label = "Jeu") {
  const groups = groupedVersions((v) => versions.includes(v));
  return `<label class="page-game">${label} <select id="page-game">${groups.map(([g, vs]) =>
    `<optgroup label="${g}">${vs.map((v) => `<option value="${v.key}" ${v.key === currentKey ? "selected" : ""}>${esc(v.name)}</option>`).join("")}</optgroup>`).join("")}</select></label>`;
}
export function bindPageGame(redraw) {
  const sel = document.getElementById("page-game");
  sel?.addEventListener("change", () => { setGame(sel.value); redraw(); });
}
export const backNav = `<nav class="pager"><span></span><a href="#/">Liste</a><span></span></nav>`;

async function renderMove(id) {
  await Promise.all([ensureMoves(), ensureMachines()]);
  const DESC = await getJSON("data/move_desc.json");
  const m = MOVES[id];
  if (!m) { app.innerHTML = `<p>Attaque introuvable. <a href="#/">Retour à la liste</a></p>`; return; }
  const [name, type, power, acc, pp, cls] = m;
  const [desc, gen] = DESC[id] || ["", 0];
  document.title = `${name} · PkmnDEX`;
  const versions = visibleVersions().filter((v) => v.gen >= gen);
  if (!versions.some((v) => v.key === currentKey)) setGame((versions.find((v) => v.custom) || versions[0]).key);
  app.innerHTML = `${backNav}
    <article class="sheet">
      <header class="page-head sticker">
        <p class="num">Attaque${gen ? ` · Génération ${GEN_LABEL[gen]}` : ""}</p>
        <h1>${esc(name)}</h1>
        <p class="types">${type ? typeBadge(type) : ""} <span class="badge soft">${esc(DAMAGE_CLASS[cls] || "")}</span></p>
        <p>Puissance <strong>${power ?? "—"}</strong> · Précision <strong>${acc ?? "—"}</strong> · PP <strong>${pp ?? "—"}</strong></p>
        ${desc ? `<p class="flavor">${esc(desc)}</p>` : ""}
      </header>
      <section><h2>Pokémon qui l'apprennent</h2>${gameSelectHtml(versions)}<div id="learners"><p class="loading">Chargement…</p></div></section>
    </article>`;
  const draw = async () => {
    const v = currentVersion();
    const box = document.getElementById("learners");
    let data = {};
    try { data = await getJSON(`data/learn/${movesVg(v)}.json`); } catch { /* jeu sans données */ }
    const rows = data[id] || [];
    const mach = (MACHINES[v.vg] || MACHINES[movesVg(v)] || {})[id];
    const groups = [[0, "Par niveau"], [1, mach ? `Par ${mach}` : "Par CT / CS"], [2, "Par reproduction"], [3, "Par tuteur"], [4, "Autrement (cadeau, objet, rappel…)"]]
      .map(([code, label]) => [label, rows.filter((r) => r[1] === code)]).filter(([, rs]) => rs.length);
    box.innerHTML = groups.length ? groups.map(([label, rs]) => `<h3>${label} <span class="muted">(${new Set(rs.map((r) => r[0])).size})</span></h3>
      <div class="mons">${[...new Map(rs.map((r) => [r[0], r])).values()].map(([pid, code, lvl]) =>
        monLink(pid, code === 0 ? `<small>${lvl === 0 ? "Évol." : lvl === 1 ? "Départ" : `Niv. ${lvl}`}</small>` : "")).join("")}</div>`).join("")
      : `<p class="muted">Aucun Pokémon n'apprend cette attaque dans ${esc(v.name)}.</p>`;
  };
  bindPageGame(draw);
  await draw();
  window.scrollTo(0, 0);
}

async function renderAbility(id) {
  await ensureAbilities();
  const USERS = await getJSON("data/ability_users.json");
  const a = ABILITIES[id];
  if (!a) { app.innerHTML = `<p>Talent introuvable. <a href="#/">Retour à la liste</a></p>`; return; }
  document.title = `${a[0]} · PkmnDEX`;
  const users = USERS[id] || [];
  const normal = users.filter(([, h]) => !h), hidden = users.filter(([, h]) => h);
  app.innerHTML = `${backNav}
    <article class="sheet">
      <header class="page-head sticker">
        <p class="num">Talent</p>
        <h1>${esc(a[0])}</h1>
        <p class="flavor">${esc(a[1])}</p>
      </header>
      <section><h2>Pokémon avec ce talent</h2>
        ${normal.length ? `<h3>Talent normal <span class="muted">(${normal.length})</span></h3><div class="mons">${normal.map(([pid]) => monLink(pid)).join("")}</div>` : ""}
        ${hidden.length ? `<h3>Talent caché <span class="muted">(${hidden.length})</span></h3><div class="mons">${hidden.map(([pid]) => monLink(pid)).join("")}</div>` : ""}
        ${users.length ? "" : `<p class="muted">Aucun Pokémon (forme de base) n'a ce talent.</p>`}
        <p class="muted small">Talents actuels des formes de base ; le talent caché existe depuis la 5<sup>e</sup> génération.</p>
      </section>
    </article>`;
  window.scrollTo(0, 0);
}

async function renderPlace(id) {
  await ensureLocations();
  const loc = LOCS.locations[id];
  if (!loc) { app.innerHTML = `<p>Lieu introuvable. <a href="#/">Retour à la liste</a></p>`; return; }
  document.title = `${loc[0]} · PkmnDEX`;
  const versions = visibleVersions().filter((v) => (LOCS.byVersion[v.key] || []).includes(+id));
  if (versions.length && !versions.some((v) => v.key === currentKey)) setGame((versions.find((v) => v.custom) || versions[0]).key);
  app.innerHTML = `${backNav}
    <article class="sheet">
      <header class="page-head sticker">
        <p class="num">Lieu${loc[1] ? ` · ${esc(DB.regions[loc[1]] || loc[1])}` : ""}</p>
        <h1>${esc(loc[0])}</h1>
        ${LOCS.romNames?.[id] ? `<p>« ${esc(LOCS.romNames[id])} » dans ${esc(DB.versions.find((v) => v.custom)?.name)}</p>` : ""}
      </header>
      ${versions.length ? `<section><h2>Pokémon sauvages</h2>${gameSelectHtml(versions)}<p><a href="#/carte/${currentKey}/${id}">Voir sur la carte des rencontres</a></p><div id="place"></div></section>`
        : `<p class="muted">Aucun Pokémon sauvage connu dans ce lieu.</p>`}
      <div id="place-plans"></div><div id="sol-here"></div><div id="rom-here"></div><div id="rom-shops"></div>
    </article>`;
  // Dresseurs, objets et échanges de la ROM perso à cet endroit.
  drawRomPlace(id, document.getElementById("rom-here")).catch((e) => console.warn("Guide de la ROM :", e));
  solucesAt(id).then((h) => { const box = document.getElementById("sol-here"); if (box) box.innerHTML = h; }).catch((e) => console.warn("Soluces :", e));
  romShopsAt(id).then((h) => { const box = document.getElementById("rom-shops"); if (box) box.innerHTML = h; }).catch((e) => console.warn("Boutiques de la ROM :", e));
  // Plans des étages : ceux du jeu choisi ou, sans Pokémon ici, ceux du premier jeu qui en a.
  const drawPlansHere = async () => {
    const index = await planIndex(), has = (v) => index[v.vg]?.includes(+id);
    const v = versions.length ? currentVersion() : [...visibleVersions()].sort((a, b) => !!b.custom - !!a.custom).find(has);
    const floors = v ? await plansOf(v.vg, id, v.key) : [];
    const box = document.getElementById("place-plans");
    if (!box || (versions.length && v !== currentVersion())) return;
    box.innerHTML = floors.length ? `<section><h2>${floors.length > 1 ? "Plans des étages" : "Plan"}</h2><p class="muted small">Dans ${esc(v.name)}</p><div></div></section>` : "";
    if (floors.length) drawPlans(box.querySelector("div"), floors);
  };
  const plansHere = () => drawPlansHere().catch((e) => console.warn("Plans :", e));
  if (!versions.length) { plansHere(); window.scrollTo(0, 0); return; }
  const draw = async () => {
    const v = currentVersion();
    plansHere();
    const rows = (await getJSON(`data/places/${v.key}.json`))[id] || [];
    const byMon = new Map();
    for (const [pid, area, method, mn, mx, chance, conds] of rows) {
      if (!byMon.has(pid)) byMon.set(pid, []);
      byMon.get(pid).push({ sub: LOCS.areas[area]?.[1], method, mn, mx, chance, conds });
    }
    document.getElementById("place").innerHTML = `${mapHtml([+id], v)}
      <table class="enc-table place-table">${[...byMon].map(([pid, es]) => `<tr><th>${monLink(pid)}</th><td><ul class="enc">${es.map((e) => `
        <li>${e.sub ? `<span class="sub">${esc(floorText(e.sub))}</span> ` : ""}${esc(DB.methods[e.method] || e.method)}
        ${e.mn ? `· niv. ${e.mn === e.mx ? e.mn : `${e.mn}–${e.mx}`}` : ""}${e.chance && e.chance < 100 ? ` · ${String(e.chance).replace(".", ",")} %` : ""}
        ${e.conds.length ? `<span class="muted">(${e.conds.map(esc).join(", ")})</span>` : ""}</li>`).join("")}</ul></td></tr>`).join("")}</table>`;
    bindMap();
  };
  bindPageGame(draw);
  await draw();
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- hors ligne
const OFFLINE_KEY = "pkmndex.offline", OFFLINE_VERSION = "pkmndex.offlineVersion"; // date et version du dernier « Tout télécharger »
let downloading = false;

function setupOffline() {
  const $ = (id) => document.getElementById(id);
  // Ancien index.html encore en cache : le service worker rechargera la page complète.
  if (!$("version") || !self.APP_VERSION) { navigator.serviceWorker?.register("sw.js", { updateViaCache: "none" }).catch(() => {}); return; }
  $("version").textContent = `v${self.APP_VERSION}`;
  $("version").title = `Version ${self.APP_VERSION} du ${self.APP_DATE}`;
  const canStore = "serviceWorker" in navigator && "caches" in window;
  const updateNet = () => {
    $("net").hidden = navigator.onLine;
    $("dl").hidden = !canStore || (!navigator.onLine && !localStorage.getItem(OFFLINE_KEY));
  };
  window.addEventListener("online", updateNet); window.addEventListener("offline", updateNet); updateNet();
  if (!canStore) return;
  drawOffline();
  $("dl").addEventListener("click", downloadAll);
  $("update").addEventListener("click", () => location.reload());
  setupUpdates();
}

// Nouvelle version installée : recharger tout de suite si rien n'est en cours, sinon le proposer en haut.
function setupUpdates() {
  const sw = navigator.serviceWorker;
  let known = !!sw.controller;
  sw.addEventListener("controllerchange", () => {
    if (!known) { known = true; return; } // toute première visite
    if (!downloading && scrollY < 50 && !Object.values(listState).some(Boolean)) location.reload();
    else document.getElementById("update").hidden = false;
  });
  sw.register("sw.js", { updateViaCache: "none" }).then((reg) => {
    document.addEventListener("visibilitychange", () => { if (!document.hidden) reg.update().catch(() => {}); });
  }).catch((e) => console.warn("Service worker :", e));
}

// Bouton « stockage local » de l'en-tête et détail en pied de page.
function drawOffline(message) {
  const done = localStorage.getItem(OFFLINE_KEY), btn = document.getElementById("dl");
  const old = done && localStorage.getItem(OFFLINE_VERSION) !== self.APP_VERSION;
  btn.innerHTML = old ? "⟳ En local" : done ? "✓ En local" : `⬇ En local<span class="size"> · 28 Mo</span>`;
  btn.title = done ? "Fiches stockées sur cet appareil. Toucher pour les mettre à jour." : "Stocker toutes les fiches sur cet appareil pour les lire sans internet";
  btn.classList.toggle("done", !!done && !old);
  document.getElementById("dl-status").textContent = `Version ${self.APP_VERSION} du ${self.APP_DATE}. ` + (message || (old
    ? "Les fiches stockées sur cet appareil datent d'une version précédente : touchez « En local » pour les mettre à jour."
    : done
    ? `Toutes les fiches sont stockées sur cet appareil (le ${new Date(+done).toLocaleDateString("fr-FR")}).`
    : "Les fiches déjà consultées restent disponibles hors ligne."));
}

// Enregistre un fichier de données, marqué avec la version du site comme le fait sw.js.
async function keep(cache, url) {
  if ((await cache.match(url))?.headers.get("x-pkmndex-version") === self.APP_VERSION) return;
  const res = await fetch(url, { cache: "reload" });
  if (!res.ok) throw new Error(`${url} : ${res.status}`);
  const headers = new Headers(res.headers);
  headers.set("x-pkmndex-version", self.APP_VERSION);
  await cache.put(url, new Response(await res.blob(), { headers }));
}

async function downloadAll() {
  const btn = document.getElementById("dl");
  btn.disabled = downloading = true;
  btn.textContent = "0 %";
  let failed = 0;
  try {
    navigator.storage?.persist?.().catch(() => {}); // demander au navigateur de ne pas purger
    await ensureLocations();
    const data = await caches.open("pkmndex-data"), img = await caches.open("pkmndex-img");
    const ids = DB.species.map((s) => s[0]), queue = [...ids];
    let n = 0;
    const worker = async () => {
      while (queue.length) {
        const id = queue.shift(), url = `data/pokemon/${id}.json`, sprite = SPRITE(id);
        try {
          await keep(data, url);
          if (!(await img.match(sprite))) await img.add(sprite);
        } catch { failed++; }
        n++;
        btn.textContent = `${Math.floor((n / ids.length) * 100)} %`;
      }
    };
    await Promise.all(Array.from({ length: 6 }, worker));
    // Rencontres par lieu (carte des rencontres et pages Lieu).
    for (const v of visibleVersions()) {
      const url = `data/places/${v.key}.json`;
      if (!LOCS.byVersion[v.key]?.length) continue;
      try { await keep(data, url); } catch { failed++; }
    }
    // Soluces.
    for (const url of await solucesFiles()) try { await keep(data, url); } catch { failed++; }
    // Plans des étages : ceux tirés des jeux (les plans de Poképédia se gardent quand on les ouvre).
    for (const url of await planFiles()) try { await keep(data, url); } catch { failed++; }
    const plans = await planImages();
    await Promise.all(Array.from({ length: 6 }, async () => {
      while (plans.length) { const src = plans.shift(); try { if (!(await img.match(src))) await img.add(src); } catch { failed++; } }
    }));
    // Objets : fiches, prix par jeu et images.
    await ensureItems();
    const { vgs, items } = await getJSON("data/items/index.json");
    const files = [...new Set(items.map((x) => `data/items/p${x[5]}.json`)), ...vgs.map((vg) => `data/items/jeu-${vg}.json`)];
    for (const url of files) try { await keep(data, url); } catch { failed++; }
    // Une image d'objet manquante ne rend pas le téléchargement incomplet : la fiche reste lisible.
    const sprites = [...new Set([...items.map((x) => x[4]).filter(Boolean), ...Object.keys(DB.types).filter((t) => !["unknown", "shadow", "stellar"].includes(t)).map((t) => `tm-${t}`)])];
    await Promise.all(Array.from({ length: 6 }, async () => {
      while (sprites.length) { const src = ITEM_SPRITE(sprites.shift()); try { if (!(await img.match(src))) await img.add(src); } catch { /* voir ci-dessus */ } }
    }));
    // Cartes de région.
    for (const map of Object.values(MAPS || {})) {
      try { if (!(await img.match(map.img.src))) await img.put(map.img.src, await fetch(map.img.src, { mode: "no-cors" })); } catch { failed++; }
    }
  } catch { failed++; }
  if (!failed) { localStorage.setItem(OFFLINE_KEY, Date.now()); localStorage.setItem(OFFLINE_VERSION, self.APP_VERSION); }
  btn.disabled = downloading = false;
  drawOffline(failed ? "Le téléchargement n'est pas complet. Réessayez avec une meilleure connexion." : "");
  if (failed) btn.textContent = "⚠ Réessayer";
}

// Clavier mobile : là où il recouvre la page au lieu de la réduire (iOS, anciens Android),
// la partie visible glisse et emporte les barres collées. --vv les redescend d'autant.
function followKeyboard() {
  const vv = window.visualViewport;
  if (!vv) return;
  const place = () => {
    const shift = vv.scale > 1.01 ? 0 : Math.max(0, Math.round(vv.offsetTop)); // pas pendant un zoom
    document.documentElement.style.setProperty("--vv", `${shift}px`);
  };
  vv.addEventListener("resize", place);
  vv.addEventListener("scroll", place);
}

// Barre d'onglets du téléphone : volet « Plus », retour en haut, effacement sous le clavier.
function setupNav() {
  const nav = document.querySelector(".mainnav"), more = document.getElementById("more");
  if (!more) return; // ancien index.html encore en cache
  const toggle = (open) => { nav.classList.toggle("open", open); more.setAttribute("aria-expanded", open); };
  more.addEventListener("click", () => toggle(!nav.classList.contains("open")));
  document.addEventListener("click", (e) => { if (!e.target.closest(".more-panel, #more")) toggle(false); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && nav.classList.contains("open")) { toggle(false); more.focus(); }
  });
  nav.addEventListener("click", (e) => {
    const a = e.target.closest("a");
    if (!a) return;
    toggle(false);
    // Onglet de la page déjà affichée : remonter en haut.
    if (a.getAttribute("href") === (location.hash || "#/")) { e.preventDefault(); window.scrollTo({ top: 0, behavior: "smooth" }); }
  });
  // Clavier ouvert = un champ de saisie est actif et la hauteur visible a nettement baissé.
  const vv = window.visualViewport;
  if (!vv) return;
  let full = 0, width = 0;
  const check = () => {
    if (vv.scale > 1.01) return; // pas pendant un zoom
    if (innerWidth !== width) { width = innerWidth; full = 0; } // rotation
    full = Math.max(full, vv.height);
    const field = document.activeElement?.matches("input:not([type=checkbox]):not([type=file])");
    document.documentElement.classList.toggle("typing", !!field && vv.height < full - 120);
  };
  vv.addEventListener("resize", check);
  document.addEventListener("focusin", check);
  document.addEventListener("focusout", () => setTimeout(check));
  check();
}

async function init() {
  DB = await getJSON("data/index.json");
  DB.speciesById = new Map(DB.species.map((s) => [s[0], s]));
  setupOffline();
  followKeyboard();
  setupNav();
  window.addEventListener("hashchange", route);
  route();
}
init();
