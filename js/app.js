// PkmnDEX : Pokédex statique. Toutes les données viennent de data/ (générées
// depuis PokeAPI par scripts/build_data.py), les images du dépôt PokeAPI/sprites.

const SPRITE = (id) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/${id}.png`;
const ARTWORK = (id) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/${id}.png`;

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
const STAT_LABELS = ["PV", "Attaque", "Défense", "Atq. Spé.", "Déf. Spé.", "Vitesse"];
const DAMAGE_CLASS = { physical: "Physique", special: "Spéciale", status: "Statut" };

const app = document.getElementById("app");
const gameSelect = document.getElementById("game");

let DB = null; // index.json
let MOVES = null; // moves.json (chargé à la demande)
let LOCS = null; // locations.json (chargé à la demande)
const pokemonCache = new Map();
const listState = { q: "", gen: "", type: "", onlyGame: false };

// ---------------------------------------------------------------- utilitaires
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const pad = (n) => String(n).padStart(4, "0");
const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

async function getJSON(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path} : ${r.status}`);
  return r.json();
}
async function loadPokemon(id) {
  if (!pokemonCache.has(id)) pokemonCache.set(id, getJSON(`data/pokemon/${id}.json`));
  return pokemonCache.get(id);
}
const species = (id) => DB.speciesById.get(id);
const typeBadge = (t) => `<span class="type t-${t}">${esc(DB.types[t] || t)}</span>`;

function currentVersion() {
  return DB.versions.find((v) => v.key === gameSelect.value) || DB.versions[0];
}
function movesVg(version) {
  return VG_FALLBACK[version.vg] || version.vg;
}
function vgOrder(vgName) {
  const v = DB.versions.find((x) => x.vg === vgName);
  return v ? v.order : 0;
}

// ---------------------------------------------------------------- sélecteur de jeu
function fillGameSelect() {
  const byGen = new Map();
  for (const v of DB.versions) {
    if (HIDDEN_VERSIONS.has(v.key)) continue;
    if (!byGen.has(v.gen)) byGen.set(v.gen, []);
    byGen.get(v.gen).push(v);
  }
  gameSelect.innerHTML = [...byGen].map(([gen, vs]) =>
    `<optgroup label="Génération ${GEN_LABEL[gen]}">${vs.map((v) => `<option value="${v.key}">${esc(v.name)}</option>`).join("")}</optgroup>`
  ).join("");
  gameSelect.value = localStorage.getItem("pkmndex.game") || "scarlet";
  if (!gameSelect.value) gameSelect.value = "red";
  gameSelect.addEventListener("change", () => {
    localStorage.setItem("pkmndex.game", gameSelect.value);
    route();
  });
}

// ---------------------------------------------------------------- liste
function renderList() {
  document.title = "PkmnDEX · Pokédex";
  const version = currentVersion();
  const typeOptions = Object.entries(DB.types)
    .filter(([k]) => !["unknown", "shadow", "stellar"].includes(k))
    .map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  app.innerHTML = `
    <section class="filters">
      <input id="q" type="search" placeholder="Nom ou numéro…" autocomplete="off" value="${esc(listState.q)}">
      <select id="gen"><option value="">Toutes les générations</option>${GEN_LABEL.slice(1).map((g, i) => `<option value="${i + 1}">Génération ${g}</option>`).join("")}</select>
      <select id="type"><option value="">Tous les types</option>${typeOptions}</select>
      <label class="check"><input id="only" type="checkbox" ${listState.onlyGame ? "checked" : ""}> Présents dans ${esc(version.name)}</label>
    </section>
    <p id="count" class="muted"></p>
    <ul id="grid" class="grid"></ul>`;
  const $ = (id) => document.getElementById(id);
  $("gen").value = listState.gen;
  $("type").value = listState.type;
  const update = () => {
    listState.q = $("q").value; listState.gen = $("gen").value;
    listState.type = $("type").value; listState.onlyGame = $("only").checked;
    drawGrid();
  };
  ["q", "gen", "type", "only"].forEach((id) => $(id).addEventListener("input", update));
  drawGrid();
  $("q").focus({ preventScroll: true });
}

function drawGrid() {
  const version = currentVersion();
  const vgId = DB.versionGroups[movesVg(version)];
  const q = norm(listState.q.trim());
  const list = DB.species.filter(([id, fr, en, types, gen, vgs]) => {
    if (listState.gen && gen !== +listState.gen) return false;
    if (listState.type && !types.includes(listState.type)) return false;
    if (listState.onlyGame && !vgs.includes(vgId)) return false;
    if (q && !(norm(fr).includes(q) || norm(en).includes(q) || String(id) === q.replace(/^#?0*/, ""))) return false;
    return true;
  });
  document.getElementById("count").textContent = `${list.length} Pokémon`;
  document.getElementById("grid").innerHTML = list.map(([id, fr, , types]) => `
    <li><a class="card" href="#/pokemon/${id}">
      <img src="${SPRITE(id)}" alt="" loading="lazy" width="96" height="96">
      <span class="num">#${pad(id)}</span>
      <span class="name">${esc(fr)}</span>
      <span class="types">${types.map(typeBadge).join("")}</span>
    </a></li>`).join("");
}

// ---------------------------------------------------------------- fiche
async function renderPokemon(id) {
  const sp = species(id);
  if (!sp) { app.innerHTML = `<p>Pokémon introuvable. <a href="#/">Retour à la liste</a></p>`; return; }
  app.innerHTML = `<p class="loading">Chargement de ${esc(sp[1])}…</p>`;
  const [p] = await Promise.all([loadPokemon(id), ensureMoves(), ensureLocations()]);
  const version = currentVersion();
  document.title = `${p.name} · PkmnDEX`;
  const prev = species(id - 1), next = species(id + 1);
  const notYet = p.gen > version.gen;

  app.innerHTML = `
    <nav class="pager">
      ${prev ? `<a href="#/pokemon/${prev[0]}">← #${pad(prev[0])} ${esc(prev[1])}</a>` : "<span></span>"}
      <a href="#/">Liste</a>
      ${next ? `<a href="#/pokemon/${next[0]}">#${pad(next[0])} ${esc(next[1])} →</a>` : "<span></span>"}
    </nav>
    <article class="sheet">
      <header class="hero">
        <img src="${ARTWORK(id)}" alt="${esc(p.name)}" width="220" height="220">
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
      <p class="game-banner">Informations pour <strong>Pokémon ${esc(version.name)}</strong>. Changez de jeu en haut de la page.</p>
      ${notYet ? `<p class="warn">${esc(p.name)} n'existe pas encore dans ce jeu (il apparaît en génération ${GEN_LABEL[p.gen]}).</p>` : ""}
      <section><h2>Évolutions</h2>${evolutionHtml(p, version)}</section>
      <section><h2>Où le capturer</h2>${encountersHtml(p, version)}</section>
      <section><h2>Attaques apprises par niveau</h2>${movesHtml(p, version)}</section>
    </article>`;
  bindMap();
  window.scrollTo(0, 0);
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
function detailsForGame(details, version) {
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
  "level-up": "Montée de niveau", trade: "Échange", "use-item": "Objet", shed: "Place libre dans l'équipe (et une Poké Ball)",
  spin: "Faire tourner le personnage", "tower-of-darkness": "Tour des Ténèbres", "tower-of-waters": "Tour des Eaux",
  "three-critical-hits": "3 coups critiques en un combat", "take-damage": "Subir des dégâts", other: "Condition spéciale",
  "agile-style-move": "Style Rapide", "strong-style-move": "Style Puissant", "recoil-damage": "Dégâts de recul",
  "use-move": "Utiliser une capacité", "gimmighoul-coins": "Pièces de Mordudor",
};

function describeEvolution(d) {
  const parts = [];
  if (d.t === "level-up") parts.push(d.min_level ? `Niveau ${d.min_level}` : "Montée de niveau");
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
      ${isRoot ? "" : `<div class="evo-cond">${absent || parentAbsent ? "Pas dans ce jeu" : (conds.length ? conds.map(describeEvolution).join("<br>ou ") : "Condition inconnue")}</div>`}
      <a class="evo-mon ${n.s === p.id ? "current" : ""}" href="#/pokemon/${n.s}">
        <img src="${SPRITE(n.s)}" alt="" width="72" height="72" loading="lazy"><span>${esc(sp[1])}</span></a>
      ${children.length ? `<ul>${children.join("")}</ul>` : ""}
    </li>`;
  };
  if (!p.evo.to.length) return `<p class="muted">${esc(p.name)} n'évolue pas.</p>`;
  return `<ul class="evo-tree">${node(p.evo, true)}</ul>`;
}

// ---------------------------------------------------------------- lieux et carte
function encountersHtml(p, version) {
  const list = p.enc[version.key] || [];
  if (!list.length) {
    const known = Object.keys(p.enc).filter((k) => !HIDDEN_VERSIONS.has(k));
    const names = DB.versions.filter((v) => known.includes(v.key)).map((v) => esc(v.name));
    return `<p class="muted">Aucun lieu de capture connu dans ${esc(version.name)} (évolution, échange, ou donnée absente de PokeAPI).</p>
      ${names.length ? `<p class="muted">Lieux connus dans : ${names.join(", ")}.</p>` : ""}`;
  }
  // Regroupe par lieu.
  const byLoc = new Map();
  for (const [areaId, method, min, max, chance, conds] of list) {
    const area = LOCS.areas[areaId];
    if (!area) continue;
    const [locId, sub] = area;
    if (!byLoc.has(locId)) byLoc.set(locId, []);
    byLoc.get(locId).push({ sub, method, min, max, chance, conds });
  }
  const rows = [...byLoc].map(([locId, entries]) => {
    const loc = LOCS.locations[locId];
    return `<tr data-loc="${locId}"><th>${esc(loc?.[0] || "?")}</th><td><ul class="enc">${entries.map((e) => `
      <li>${e.sub ? `<span class="sub">${esc(e.sub.toUpperCase())}</span> ` : ""}${esc(DB.methods[e.method] || e.method)}
        · niv. ${e.min === e.max ? e.min : `${e.min}–${e.max}`}${e.chance && e.chance < 100 ? ` · ${e.chance} %` : ""}
        ${e.conds.length ? `<span class="muted">(${e.conds.map(esc).join(", ")})</span>` : ""}</li>`).join("")}</ul></td></tr>`;
  }).join("");
  return `${mapHtml([...byLoc.keys()], version)}
    <table class="enc-table">${rows}</table>
    <p class="muted small">Le pourcentage indique la probabilité de rencontre dans la zone pour la méthode indiquée.</p>`;
}

// Carte schématique : PokeAPI ne donne pas de coordonnées. On représente tous les
// lieux de la région (villes, routes, autres lieux) et on allume ceux où le
// Pokémon se trouve.
function mapHtml(locIds, version) {
  const found = new Set(locIds.map(String));
  const regions = new Set(version.regions);
  for (const id of found) { const r = LOCS.locations[id]?.[1]; if (r) regions.add(r); }
  const blocks = [...regions].map((region) => {
    // Seulement les lieux où ce jeu a des rencontres connues (sinon toute la région).
    const inGame = new Set((LOCS.byVersion[version.key] || []).map(String));
    const locs = Object.entries(LOCS.locations).filter(([id, l]) => l[1] === region && (!inGame.size || inGame.has(id) || found.has(id)));
    if (!locs.length) return "";
    const kind = ([, l]) => /(^|-)(city|town|village)$/.test(l[2]) || /^(Bourg|Ville)/.test(l[0]) ? 0 : /route|sea-route/.test(l[2]) ? 1 : 2;
    const routeNum = (l) => +(l[0].match(/\d+/)?.[0] || 999);
    const groups = [[], [], []];
    for (const e of locs) groups[kind(e)].push(e);
    groups[1].sort((a, b) => routeNum(a[1]) - routeNum(b[1]));
    groups[0].sort((a, b) => a[1][0].localeCompare(b[1][0], "fr"));
    groups[2].sort((a, b) => (found.has(b[0]) - found.has(a[0])) || a[1][0].localeCompare(b[1][0], "fr"));
    const tiles = (g, cls) => g.map(([id, l]) => `<button type="button" class="tile ${cls} ${found.has(id) ? "on" : ""}" data-loc="${id}" title="${esc(l[0])}" ${found.has(id) ? "" : "tabindex=-1"}>${esc(cls === "route" ? (l[0].match(/\d+/)?.[0] || l[0]) : l[0])}</button>`).join("");
    const count = locs.filter(([id]) => found.has(id)).length;
    return `<div class="map-region">
      <h3>${esc(DB.regions[region] || region)} <span class="muted">· ${count} lieu${count > 1 ? "x" : ""}</span></h3>
      ${groups[0].length ? `<div class="map-row"><span class="map-label">Villes</span><div class="tiles">${tiles(groups[0], "city")}</div></div>` : ""}
      ${groups[1].length ? `<div class="map-row"><span class="map-label">Routes</span><div class="tiles">${tiles(groups[1], "route")}</div></div>` : ""}
      ${groups[2].length ? `<div class="map-row"><span class="map-label">Lieux</span><div class="tiles">${tiles(groups[2], "place")}</div></div>` : ""}
    </div>`;
  }).join("");
  return `<div class="map" aria-label="Carte schématique des lieux">${blocks}</div>`;
}

function bindMap() {
  app.querySelectorAll(".tile.on").forEach((t) => t.addEventListener("click", () => {
    const row = app.querySelector(`.enc-table tr[data-loc="${t.dataset.loc}"]`);
    if (!row) return;
    app.querySelectorAll(".enc-table tr.hl, .tile.sel").forEach((e) => e.classList.remove("hl", "sel"));
    row.classList.add("hl"); t.classList.add("sel");
    row.scrollIntoView({ behavior: "smooth", block: "center" });
  }));
}

// ---------------------------------------------------------------- attaques
function movesHtml(p, version) {
  const vg = movesVg(version);
  const list = p.moves[vg];
  if (!list) return `<p class="muted">${esc(p.name)} n'apprend aucune attaque par niveau dans ce jeu (absent du jeu ou donnée manquante).</p>`;
  return `<table class="moves"><thead><tr><th>Niv.</th><th>Attaque</th><th>Type</th><th>Catégorie</th><th>Puiss.</th><th>Préc.</th><th>PP</th></tr></thead><tbody>
    ${list.map(([lvl, id]) => {
      const m = MOVES[id] || [`#${id}`];
      return `<tr><td>${lvl === 0 ? "Évol." : lvl === 1 ? "Départ" : lvl}</td><td>${esc(m[0])}</td><td>${m[1] ? typeBadge(m[1]) : ""}</td>
        <td>${esc(DAMAGE_CLASS[m[5]] || "")}</td><td>${m[2] ?? "—"}</td><td>${m[3] ?? "—"}</td><td>${m[4] ?? "—"}</td></tr>`;
    }).join("")}</tbody></table>
    <p class="muted small">« Départ » : attaque connue dès le niveau 1. « Évol. » : apprise au moment de l'évolution.</p>`;
}

// ---------------------------------------------------------------- routeur
async function ensureMoves() { MOVES ??= await getJSON("data/moves.json"); }
async function ensureLocations() { LOCS ??= await getJSON("data/locations.json"); }

async function route() {
  const m = location.hash.match(/^#\/pokemon\/(\d+)/);
  try {
    if (m) await renderPokemon(+m[1]);
    else renderList();
  } catch (e) {
    console.error(e);
    app.innerHTML = `<p class="warn">Erreur de chargement : ${esc(e.message)}</p>`;
  }
}

async function init() {
  DB = await getJSON("data/index.json");
  DB.speciesById = new Map(DB.species.map((s) => [s[0], s]));
  fillGameSelect();
  window.addEventListener("hashchange", route);
  route();
}
init();
