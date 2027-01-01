// Objets : liste par jeu (#/objets) et fiche d'un objet (#/objet/<clé>) avec prix et lieux.
// Jeux officiels : data/items/ (scripts/build_items.py, Poképédia et PokeAPI).
// Émeraude Stinj : data/stinj/objets.json (scripts/build_rom_items.py, code de la ROM).
import { app, DB, MOVES, esc, norm, getJSON, ensureMoves, currentVersion, setGame, movesVg, visibleVersions, groupedVersions, monLink, typeBadge, species } from "./app.js";
import { floorText } from "./plans.js";

const ROM = "emeraude-stinj";
const $ = (id) => document.getElementById(id);
export const ITEM_SPRITE = (name) => `https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/items/${name}.png`;
const WIKI = (title) => `https://www.pokepedia.fr/${encodeURIComponent(title.replace(/ /g, "_"))}`;
// Jeux dont les noms officiels des deux versions se lisent mal bout à bout.
const vgName = (vg) => {
  if (vg === ROM) return "Émeraude Stinj";
  const names = visibleVersions().filter((v) => v.vg === vg).map((v) => v.name);
  return names.join(" · ");
};

let INDEX = null; // { cats, vgs, items: [objet], byKey }
let ROMITEMS = null; // clé -> données de la ROM
let loading = null;
export function ensureItems() {
  return loading ??= (async () => {
    const [index, rom] = await Promise.all([getJSON("data/items/index.json"), getJSON("data/stinj/objets.json"), ensureMoves()]);
    ROMITEMS = rom;
    const items = index.items.map(([key, name, en, cat, img, pack, sum, moves]) => ({ key, name, en, cat, img, pack, sum, moves }));
    const byKey = new Map(items.map((x) => [x.key, x]));
    for (const [key, r] of Object.entries(rom)) {
      if (r.n) items.push({ key, name: r.n, en: "", cat: index.cats.findIndex(([c]) => c === r.c), img: r.i || "", sum: r.d, only: true });
      byKey.set(key, byKey.get(key) || items.at(-1));
    }
    items.sort((a, b) => a.name.localeCompare(b.name, "fr", { numeric: true }));
    INDEX = { ...index, items, byKey };
  })().catch((e) => { loading = null; throw e; });
}
// Premier lieu d'un objet de la ROM, en une phrase, avec le nombre d'autres lieux.
function romBrief(r) {
  const [w] = r.w;
  if (!w) return r.held?.length ? `Tenu par ${species(r.held[0][0])[1]} (${r.held[0][1]} %)${r.held.length > 1 ? ` (+ ${r.held.length - 1})` : ""}` : "";
  const label = { boutique: "en boutique", echange: "à échanger", don: "offert", sol: "au sol", cache: "caché", baie: "arbre à Baies", ramassage: "talent Ramassage", triche: "menu de triche" }[w[0]];
  const note = w[2].replace(/ \(hors combat : [^)]*\)/, ""), place = w[1] ? w[1][1] + (w[1][3] ? ` (${floorText(w[1][3])})` : "") : "";
  // « offerte par… » dit déjà la façon.
  const text = [place, /^offert/i.test(note) ? "" : label, note].filter(Boolean).join(", ");
  return text[0].toUpperCase() + text.slice(1) + (r.w.length > 1 ? ` (+ ${r.w.length - 1})` : "");
}
const prices = new Map(); // groupe -> { clé: [achat, vente, lieu en bref] }
async function gamePrices(vg) {
  if (vg === ROM) return Object.fromEntries(Object.entries(ROMITEMS).map(([k, r]) => [k, [...r.p, romBrief(r)]]));
  if (!prices.has(vg)) prices.set(vg, await getJSON(`data/items/jeu-${vg}.json`));
  return prices.get(vg);
}
const packs = new Map();
const EMPTY = { vgs: [], price: {}, where: {}, effect: [], desc: [], held: {} };
async function details(x) {
  if (x.only) return EMPTY;
  if (!packs.has(x.pack)) packs.set(x.pack, await getJSON(`data/items/p${x.pack}.json`));
  // Paquet gardé hors ligne par une version plus ancienne du site : l'objet n'y est pas encore.
  return packs.get(x.pack)[x.key] || EMPTY;
}

const moveIn = (x, vg) => (vg === ROM ? ROMITEMS[x.key]?.m : x.moves?.[vg]);
function icon(x, size, vg) {
  let src = x.img && ITEM_SPRITE(x.img);
  if (x.moves) src = ITEM_SPRITE(`tm-${MOVES[moveIn(x, vg) || Object.values(x.moves).at(-1)]?.[1] || "normal"}`);
  if (x.key === "bombe-de-peinture") src = "assets/bombe-peinture.png";
  return src ? `<img class="it-img" ${src.startsWith("http") ? 'crossorigin="anonymous"' : ""} src="${src}" alt="" width="${size}" height="${size}" loading="lazy">`
    : `<span class="it-img it-none" style="width:${size}px;height:${size}px" aria-hidden="true"></span>`;
}
// Objet de la ROM en lien, avec son image et son nombre (à appeler après ensureItems).
export const romItemLink = (key, n = 1) => { const x = INDEX.byKey.get(key);
  return `<a class="item-link" href="#/objet/${key}">${icon(x, 30, ROM)}<span>${esc(x.name)}${n > 1 ? ` <strong>×${n}</strong>` : ""}</span></a>`; };
const title = (x, vg) => { const m = moveIn(x, vg); return `${esc(x.name)}${m ? ` <span class="it-move">${esc(MOVES[m]?.[0])}</span>` : ""}`; };

// ---------------------------------------------------------------- liste
const state = { q: "", cat: "", sort: "" };
// « 1 200 ₽, 40 Watts » : le premier montant en ₽ sert au tri, le reste passe après.
const amount = (s) => { if (s === "Gratuit") return 0; const m = /([\d ]+) ₽/.exec(s || ""); return m ? +m[1].replace(/ /g, "") : null; };

const PIN = `<svg viewBox="0 0 24 24" width="14" height="14" role="img" aria-label="Où le trouver"><path d="M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7zm0 9.6A2.6 2.6 0 1 1 12 6.4a2.6 2.6 0 0 1 0 5.2z"/></svg>`;
function rowHtml(x, vg, p) {
  const [buy, sell, spot] = p || [];
  const [first, ...more] = (buy || "").split(", ");
  const sum = moveIn(x, vg) ? DB.types[MOVES[moveIn(x, vg)]?.[1]] && `Type ${DB.types[MOVES[moveIn(x, vg)][1]]}` : (vg === ROM && ROMITEMS[x.key]?.d) || x.sum;
  return `<li><a class="it-row" href="#/objet/${x.key}">${icon(x, 40, vg)}
    <span class="it-text"><strong>${title(x, vg)}</strong><span class="it-sum">${esc(sum || "")}</span>
      <span class="it-spot${spot ? "" : " none"}">${PIN}<span>${esc(spot || "Lieu non renseigné")}</span></span></span>
    <span class="it-price">${buy ? `<b>${esc(first)}</b>${more.length ? `<small>ou ${esc(more[0])}</small>` : ""}` : sell ? `<small>non vendu</small>` : ""}${sell ? `<small>revente ${esc(sell.split(", ")[0])}</small>` : ""}</span></a></li>`;
}

// #/objets/cs : la liste ouverte sur une catégorie.
export async function renderItems(arg) {
  await ensureItems();
  const asked = INDEX.cats.findIndex(([c]) => c === arg);
  if (asked >= 0) state.cat = String(asked);
  document.title = "Objets · PkmnDEX";
  app.innerHTML = `
    <section class="filters it-filters" aria-label="Recherche et filtres">
      <input id="it-q" type="search" placeholder="Objet, attaque ou lieu…" aria-label="Rechercher un objet" autocomplete="off" value="${esc(state.q)}">
      <select id="it-game" aria-label="Jeu">${groupedVersions().map(([g, vs]) => `<optgroup label="${g}">${vs.filter((v) => v.vg === movesVg(v)).map((v) => `<option value="${v.key}">${esc(v.name)}</option>`).join("")}</optgroup>`).join("")}</select>
      <select id="it-cat" aria-label="Catégorie"><option value="">Catégorie</option>${INDEX.cats.map(([, n], i) => `<option value="${i}">${esc(n)}</option>`).join("")}</select>
      <select id="it-sort" aria-label="Tri"><option value="">Par catégorie</option><option value="name">Nom (A à Z)</option><option value="low">Prix croissant</option><option value="high">Prix décroissant</option></select>
    </section>
    <p id="count" class="muted" role="status"></p><div id="it-list"></div>`;
  const base = visibleVersions().find((v) => v.vg === movesVg(currentVersion()));
  $("it-game").value = base.key; $("it-cat").value = state.cat; $("it-sort").value = state.sort;
  let turn = 0;
  const draw = async () => {
    const mine = ++turn, vg = movesVg(currentVersion()), table = await gamePrices(vg);
    if (mine !== turn || !$("it-list")) return; // un autre jeu a été choisi, ou la page a changé
    const q = norm(state.q.trim());
    const list = INDEX.items.filter((x) => table[x.key] && (state.cat === "" || x.cat === +state.cat) &&
      (!q || norm(`${x.name} ${x.en} ${MOVES[moveIn(x, vg)]?.[0] || ""} ${table[x.key][2] || ""}`).includes(q)));
    if (state.sort === "low" || state.sort === "high") {
      const dir = state.sort === "low" ? 1 : -1, val = (x) => amount(table[x.key][0]);
      list.sort((a, b) => { const x = val(a), y = val(b); return x === y ? 0 : x === null ? 1 : y === null ? -1 : (x - y) * dir; });
    }
    $("count").textContent = `${list.length} objet${list.length > 1 ? "s" : ""} dans ${vgName(vg)}`;
    const ul = (xs) => `<ul class="it-list">${xs.map((x) => rowHtml(x, vg, table[x.key])).join("")}</ul>`;
    $("it-list").innerHTML = !list.length ? `<p class="muted">Aucun objet ne correspond dans ce jeu.</p>`
      : state.sort ? ul(list)
        : INDEX.cats.map(([, n], i) => [n, list.filter((x) => x.cat === i)]).filter(([, xs]) => xs.length)
          .map(([n, xs]) => `<h2 class="it-cat">${esc(n)} <small>${xs.length}</small></h2>${ul(xs)}`).join("");
  };
  const update = async () => {
    Object.assign(state, { q: $("it-q").value, cat: $("it-cat").value, sort: $("it-sort").value });
    if ($("it-game").value !== base.key || movesVg(currentVersion()) !== base.vg) setGame($("it-game").value);
    await draw();
    // Filtré en cours de défilement : revenir au premier résultat, juste sous la barre.
    const gap = $("count") ? $("count").getBoundingClientRect().top - app.querySelector(".filters").getBoundingClientRect().bottom - 8 : 0;
    if (gap < 0) window.scrollBy(0, gap);
  };
  for (const id of ["it-q", "it-game", "it-cat", "it-sort"]) $(id).addEventListener("input", update);
  await draw();
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- fiche
const HOW = [["boutique", "En boutique"], ["echange", "À échanger"], ["don", "Offert"], ["sol", "Au sol"], ["cache", "Caché (Cherch'Objet)"],
  ["baie", "Arbres à Baies"], ["ramassage", "Talent Ramassage"], ["triche", "Menu de triche"]];
const placeHtml = ([id, name, , sub]) => `${id ? `<a href="#/lieu/${id}">${esc(name)}</a>` : esc(name)}${sub ? ` <span class="muted">(${esc(sub)})</span>` : ""}`;
const romRow = (r, main, showPrice) => `<li>${[r[1] && placeHtml(r[1]), r[2] && esc(r[2])].filter(Boolean).join(" · ")}${showPrice && r[3] ? ` <b class="cost">${esc(r[3])}</b>` : ""}</li>`;
function romWhere(r) {
  return HOW.map(([k, label]) => {
    const rows = r.w.filter((x) => x[0] === k);
    // Même prix partout en boutique : il est déjà affiché au-dessus.
    const show = k !== "boutique" || new Set(rows.map((x) => x[3])).size > 1;
    return rows.length ? `<h4>${label}</h4><ul>${rows.map((x) => romRow(x, r.p[0], show)).join("")}</ul>` : "";
  }).join("");
}
const heldHtml = (held) => `<ul class="it-held">${held.map(([id, rate]) => `<li>${monLink(id, `<span class="badge soft">${rate} %</span>`)}</li>`).join("")}</ul>`;
const priceHtml = (label, text, none) => `<div class="it-tile"><span>${label}</span>${text ? text.split(/, (?=\d)/).map((p, i) => `<strong class="${i ? "alt" : ""}">${esc(p)}</strong>`).join("") : `<em>${none}</em>`}</div>`;

export async function renderItem(key) {
  await ensureItems();
  const x = INDEX.byKey.get(key);
  if (!x) { app.innerHTML = `<p>Objet introuvable. <a href="#/objets">Retour aux objets</a></p>`; return; }
  const d = await details(x), rom = ROMITEMS[key];
  const vgs = [...(rom ? [ROM] : []), ...d.vgs];
  if (!vgs.length) vgs.push(movesVg(currentVersion()));
  let vg = movesVg(currentVersion());
  if (!vgs.includes(vg)) vg = vgs[0];
  document.title = `${x.name} · Objets · PkmnDEX`;
  const groups = groupedVersions((v) => vgs.includes(v.vg)).map(([g, vs]) => [g, [...new Set(vs.map((v) => v.vg))]]);
  app.innerHTML = `<nav class="pager"><span></span><a href="#/objets">Tous les objets</a><span></span></nav>
    <article class="sheet item-sheet">
      <header class="page-head sticker it-head"><span id="it-icon"></span>
        <div><p class="num">${esc(INDEX.cats[x.cat][1])}</p><h1 id="it-title"></h1>
          ${x.en ? `<p class="muted small">En anglais : ${esc(x.en)}</p>` : ""}<p id="it-desc"></p></div></header>
      <div class="it-cols"><section class="games it-games"><h2>Jeux</h2>
        <select id="it-vg" aria-label="Jeu">${groups.map(([g, list]) => `<optgroup label="${g}">${list.map((k) => `<option value="${k}">${esc(vgName(k))}</option>`).join("")}</optgroup>`).join("")}</select><div class="game-groups">${groups.map(([g, list]) => `
        <div class="game-group${list[0] === ROM ? " rom" : ""}"><span class="game-gen">${g.replace("Génération ", "Gén. ")}</span>
          ${list.map((k) => `<button type="button" class="game-chip" data-vg="${k}">${esc(vgName(k))}</button>`).join("")}</div>`).join("")}</div></section>
      <div id="it-game-info"></div></div>
      ${d.effect.length ? `<section class="wiki"><h2>Effet</h2>${d.effect.map(([v, sub, h]) => `${sub || v.length ? `<h4>${esc(sub || v.map(vgName).join(" · "))}</h4>` : ""}${h}`).join("")}</section>` : ""}
      ${d.every ? `<section class="wiki"><h2>Dans tous les jeux</h2>${d.every}</section>` : ""}
      ${d.wiki ? `<p class="muted small it-source">Prix, lieux et effet des jeux officiels : <a href="${WIKI(d.wiki)}" target="_blank" rel="noopener">${esc(d.wiki)} sur Poképédia</a>,
        licence <a href="https://creativecommons.org/licenses/by-nc-sa/3.0/deed.fr" target="_blank" rel="noopener">CC BY-NC-SA 3.0</a>, texte remis en forme.</p>` : ""}
    </article>`;
  const draw = () => {
    const isRom = vg === ROM, move = moveIn(x, vg);
    const [buy, sell] = (isRom ? rom.p : d.price[vg]) || [];
    const desc = isRom ? rom.d : d.desc.find(([v]) => v.includes(vg))?.[1] || x.sum;
    const where = isRom ? romWhere(rom) : d.where[vg] || "", held = (isRom ? rom.held : d.held[vg]) || [];
    $("it-icon").innerHTML = icon(x, 72, vg);
    $("it-title").innerHTML = title(x, vg);
    $("it-desc").innerHTML = `${move ? `${typeBadge(MOVES[move][1])} <a href="#/attaque/${move}">Voir l'attaque ${esc(MOVES[move][0])}</a><br>` : ""}${esc(desc || "")}`;
    $("it-vg").value = vg;
    for (const b of app.querySelectorAll(".game-chip")) b.setAttribute("aria-pressed", b.dataset.vg === vg);
    // Sans ligne de prix (Baies, Colosseum…), ne pas affirmer que l'objet ne se vend pas.
    const known = isRom || !!d.price[vg];
    $("it-game-info").innerHTML = `
      <section><h2>Prix <small>${esc(vgName(vg))}</small></h2><div class="it-tiles">
        ${priceHtml("Achat", buy, known ? "Pas en vente" : "Non renseigné")}${priceHtml("Revente", sell, known ? "Ne se revend pas" : "Non renseigné")}</div></section>
      <section class="wiki"><h2>Où l'obtenir <small>${esc(vgName(vg))}</small></h2>${where || (held.length ? "" : `<p class="muted">Lieu non renseigné pour ce jeu.</p>`)}
        ${held.length ? `<h4>Tenu par des Pokémon sauvages</h4>${heldHtml(held)}` : ""}</section>`;
  };
  const pick = (k) => { vg = k; setGame(visibleVersions().find((v) => v.vg === vg).key); draw(); };
  for (const b of app.querySelectorAll(".game-chip")) b.addEventListener("click", () => pick(b.dataset.vg));
  $("it-vg").addEventListener("input", (e) => pick(e.target.value));
  draw();
  window.scrollTo(0, 0);
}

// Page Lieu : boutiques et échanges de la ROM à cet endroit.
export async function romShopsAt(id) {
  await ensureItems();
  const rows = Object.entries(ROMITEMS).flatMap(([key, r]) => r.w.filter((w) => w[1]?.[0] === id && (w[0] === "boutique" || w[0] === "echange")).map((w) => ({ x: INDEX.byKey.get(key), w })));
  if (!rows.length) return "";
  rows.sort((a, b) => a.x.cat - b.x.cat || a.x.name.localeCompare(b.x.name, "fr", { numeric: true }));
  return `<section><h2>Boutiques et échanges (Émeraude Stinj)</h2><ul class="it-shop">${rows.map(({ x, w }) =>
    `<li><a href="#/objet/${x.key}">${icon(x, 30, ROM)}<span>${title(x, ROM)}${w[2] || w[1][3] ? `<small>${esc([floorText(w[1][3]), w[2]].filter(Boolean).join(" · "))}</small>` : ""}</span></a><b>${esc(w[3])}</b></li>`).join("")}</ul></section>`;
}
