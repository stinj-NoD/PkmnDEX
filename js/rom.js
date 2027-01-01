// Guide de la ROM « Émeraude Stinj » : dresseurs, objets et échanges
// (data/stinj/*.json, générés par scripts/build_rom_guide.py).
import { app, DB, MOVES, ABILITIES, SPRITE, esc, norm, species, monLink, backNav, getJSON, ensureMoves, ensureAbilities } from "./app.js";
import { floorText } from "./plans.js";

const $ = (id) => document.getElementById(id);
let TRAINERS = null, ITEMS = null, TRADES = null;
async function ensureRom() {
  await Promise.all([ensureMoves(), ensureAbilities()]);
  [TRAINERS, ITEMS, TRADES] = await Promise.all([
    TRAINERS || getJSON("data/stinj/trainers.json"), ITEMS || getJSON("data/stinj/items.json"), TRADES || getJSON("data/stinj/trades.json")]);
}

// Lieu : [numéro, nom, région, précision].
const place = ([id, name, , sub]) => `${id ? `<a href="#/lieu/${id}">${esc(name)}</a>` : esc(name)}${sub ? ` (${esc(floorText(sub))})` : ""}`;
const REGION_ORDER = ["hoenn", "groix", "svalbard", "hawaii", "rapanui"];

// ---------------------------------------------------------------- dresseurs
const CATS = [["top", "Combats importants"], ["arene", "Champions d'Arène"], ["ligue", "Ligue Pokémon"], ["rival", "Rivaux"],
  ["team", "Team Aqua et Magma"], ["boss", "Boss, Tyrans et Stinj"], ["autre", "Autres dresseurs"], ["", "Tous les dresseurs"]];
const parties = (t) => (t.starter ? Object.values(t.starter) : [t.party]);
const levels = (t) => { const l = parties(t)[0].map((q) => q[2]); return [Math.min(...l), Math.max(...l)]; };
const level = (t) => { const [a, b] = levels(t); return a === b ? `niv. ${a}` : `niv. ${a} à ${b}`; };

function monHtml([s, form, lvl, item, abil, nature, moves]) {
  const sp = species(s);
  return `<li><a href="#/pokemon/${s}"><img class="pix" crossorigin="anonymous" src="${SPRITE(form || s)}" alt="" width="64" height="64" loading="lazy"></a>
    <div><a href="#/pokemon/${s}"><strong>${esc(sp[1])}</strong></a> niv. ${lvl}
      ${[item && `tient ${esc(item)}`, abil && `talent ${esc(ABILITIES[abil]?.[0])}`, nature && `nature ${esc(nature)}`].filter(Boolean).map((x) => `<span class="muted small">· ${x}</span>`).join(" ")}
      <br><span class="small">${moves.map((m) => `<a href="#/attaque/${m}">${esc(MOVES[m]?.[0] || "?")}</a>`).join(", ") || "Aucune attaque"}</span></div></li>`;
}
export const partyHtml = (party) => `<ul class="party">${party.map(monHtml).join("")}</ul>`;

function trainerHtml(t, i, withPlace = true) {
  return `<details class="trainer" data-i="${i}"><summary>
      <span class="tr-name"><strong>${esc(t.name || t.cls)}</strong>${t.name ? ` <span class="muted">${esc(t.cls)}</span>` : ""}</span>
      <span class="tr-mons">${parties(t)[0].map((q) => `<img class="pix" crossorigin="anonymous" src="${SPRITE(q[1] || q[0])}" alt="${esc(species(q[0])[1])}" width="40" height="40" loading="lazy">`).join("")}</span>
      <span class="small muted">${withPlace ? `${esc(t.at[1])} · ` : ""}${level(t)}${t.double ? " · combat double" : ""}</span>
    </summary><div class="tr-body"></div></details>`;
}
function trainerBody(t) {
  return `<p class="small">Lieu : ${place(t.at)}${t.rom ? ` · affiché « ${esc(t.rom)} » en combat` : ""}${t.items ? ` · objets : ${t.items.map(esc).join(", ")}` : ""}</p>
    ${t.starter ? Object.entries(t.starter).map(([s, party]) => `<h4>Si vous avez choisi ${esc(species(+s)[1])}</h4>${partyHtml(party)}`).join("") : partyHtml(t.party)}
    ${(t.again || []).map((party, i) => `<h4>Revanche${t.again.length > 1 ? ` ${i + 1}` : ""}</h4>${partyHtml(party)}`).join("")}`;
}
// Le détail d'une équipe n'est écrit qu'à l'ouverture (plus de 500 dresseurs).
function bindTrainers(box) {
  for (const d of box.querySelectorAll("details.trainer")) d.addEventListener("toggle", () => {
    const body = d.querySelector(".tr-body");
    if (d.open && !body.innerHTML) body.innerHTML = trainerBody(TRAINERS[+d.dataset.i]);
  });
}

const state = { q: "", cat: "top", region: "" };
function trainersTab(box) {
  const regions = REGION_ORDER.filter((x) => TRAINERS.some((t) => t.at[2] === x));
  box.innerHTML = `<div class="rom-tools"><input type="search" id="tr-q" placeholder="Dresseur, lieu ou Pokémon…" aria-label="Rechercher" value="${esc(state.q)}">
      <select id="tr-cat" aria-label="Catégorie">${CATS.map(([k, n]) => `<option value="${k}" ${k === state.cat ? "selected" : ""}>${n}</option>`).join("")}</select>
      <select id="tr-region" aria-label="Région"><option value="">Toutes les régions</option>${regions.map((x) => `<option value="${x}" ${x === state.region ? "selected" : ""}>${esc(DB.regions[x])}</option>`).join("")}</select></div>
    <p class="muted small" id="tr-n"></p><div id="tr-list"></div>`;
  const draw = () => {
    Object.assign(state, { q: $("tr-q").value, cat: $("tr-cat").value, region: $("tr-region").value });
    const q = norm(state.q.trim());
    const hay = (t) => norm([t.name, t.rom, t.cls, t.at[1], ...parties(t).flat().map((m) => species(m[0])[1])].join(" "));
    const list = TRAINERS.map((t, i) => [t, i]).filter(([t]) => (!state.cat || (state.cat === "top" ? t.cat !== "autre" && t.name : t.cat === state.cat)) &&
      (!state.region || t.at[2] === state.region) && (!q || hay(t).includes(q)))
      .sort(([a], [b]) => levels(a)[1] - levels(b)[1]);
    $("tr-n").textContent = `${list.length} dresseur${list.length > 1 ? "s" : ""}, du plus faible au plus fort. Touchez un dresseur pour voir ses attaques et ses revanches.`;
    $("tr-list").innerHTML = list.map(([t, i]) => trainerHtml(t, i)).join("");
    bindTrainers($("tr-list"));
  };
  $("tr-q").addEventListener("input", draw);
  for (const id of ["tr-cat", "tr-region"]) $(id).addEventListener("change", draw);
  draw();
}

// ---------------------------------------------------------------- objets
const HOW = { sol: "au sol", cache: "caché", don: "offert" };
const spotHtml = (s, name = place(s)) => `${name} <span class="badge soft">${HOW[s[4]]}</span>${s[5] > 1 ? ` ×${s[5]}` : ""}${s[6] > 1 ? ` <span class="muted small">(${s[6]} endroits)</span>` : ""}`;
const itemName = ([name, move]) => (move ? `${esc(name)} <a href="#/attaque/${move}">${esc(MOVES[move]?.[0])}</a>` : esc(name));
function itemsTab(box) {
  box.innerHTML = `<div class="rom-tools"><input type="search" id="it-q" placeholder="Objet, attaque ou lieu…" aria-label="Rechercher">
      <select id="it-how" aria-label="Façon"><option value="">Tous</option><option value="sol">Au sol</option><option value="cache">Cachés (Cherch'Objet)</option><option value="don">Offerts</option></select></div>
    <p class="muted small" id="it-n"></p><table class="enc-table items" id="it-list"></table>`;
  const draw = () => {
    const q = norm($("it-q").value.trim()), how = $("it-how").value;
    const list = ITEMS.map(([name, move, spots]) => {
      const byName = !q || norm(`${name} ${move ? MOVES[move]?.[0] : ""}`).includes(q);
      return [name, move, spots.filter((s) => (!how || s[4] === how) && (byName || norm(s[1]).includes(q)))];
    }).filter(([, , spots]) => spots.length);
    $("it-n").textContent = `${list.length} objet${list.length > 1 ? "s" : ""}. Boutiques, prix et échanges : rubrique Objets.`;
    $("it-list").innerHTML = list.map((it) => `<tr><th>${itemName(it)}</th><td><ul class="enc">${it[2].map((s) => `<li>${spotHtml(s)}</li>`).join("")}</ul></td></tr>`).join("");
  };
  $("it-q").addEventListener("input", draw);
  $("it-how").addEventListener("change", draw);
  draw();
}

// ---------------------------------------------------------------- échanges
const tradeHtml = (t) => `<li>${monLink(t.want)} <strong>contre</strong> ${monLink(t.get)}
  <span class="small">${place(t.at)} · reçu sous le nom « ${esc(t.nick)} », tient ${esc(t.item)}</span></li>`;
function tradesTab(box) {
  box.innerHTML = `<p class="muted small">Donnez le premier Pokémon pour recevoir le second.</p><ul class="trades">${TRADES.map(tradeHtml).join("")}</ul>`;
}

const TABS = [["dresseurs", "Dresseurs", trainersTab], ["objets", "Objets", itemsTab], ["echanges", "Échanges", tradesTab]];
export async function renderRom(arg) {
  await ensureRom();
  const tab = TABS.find(([k]) => k === arg) || TABS[0];
  document.title = `${tab[1]} · Émeraude Stinj · PkmnDEX`;
  app.innerHTML = `${backNav}<article class="sheet">
    <header class="page-head sticker"><p class="num">ROM perso</p><h1>Émeraude Stinj</h1>
      <p>Les dresseurs et leurs équipes, les objets à ramasser et les échanges, lus dans le code du jeu. Attention, ça dévoile la suite !</p></header>
    <section><nav class="move-tabs" aria-label="Rubriques">${TABS.map(([k, n]) => `<a href="#/rom/${k}" ${k === tab[0] ? 'aria-current="page"' : ""}>${n}</a>`).join("")}</nav>
      <div id="rom-tab"></div></section></article>`;
  tab[2]($("rom-tab"));
  window.scrollTo(0, 0);
}

// Page Lieu : ce qu'on trouve ici dans la ROM, en plus des Pokémon sauvages.
export async function drawRomPlace(id, box) {
  await ensureRom();
  const trainers = TRAINERS.map((t, i) => [t, i]).filter(([t]) => t.at[0] === id).sort(([a], [b]) => levels(a)[1] - levels(b)[1]);
  const items = ITEMS.flatMap((it) => it[2].filter((s) => s[0] === id).map((s) => [it, s]));
  const trades = TRADES.filter((t) => t.at[0] === id);
  box.innerHTML = `${trainers.length ? `<section><h2>Dresseurs (Émeraude Stinj)</h2>${trainers.map(([t, i]) => trainerHtml(t, i, false)).join("")}</section>` : ""}
    ${items.length ? `<section><h2>Objets (Émeraude Stinj)</h2><ul class="enc">${items.map(([it, s]) => `<li><strong>${itemName(it)}</strong> ${spotHtml(s, s[3] ? esc(floorText(s[3])) : "")}</li>`).join("")}</ul></section>` : ""}
    ${trades.length ? `<section><h2>Échange (Émeraude Stinj)</h2><ul class="trades">${trades.map(tradeHtml).join("")}</ul></section>` : ""}`;
  bindTrainers(box);
  return trainers.length + items.length + trades.length;
}
