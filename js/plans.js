// Plans des lieux à plusieurs étages : un vrai plan par étage, et les passages numérotés
// qui les relient (le même numéro des deux côtés). Servi dans Carte, Lieu et Soluces.
// Données : data/plans/<groupe>.json (scripts/build_plans.py).
import { esc, getJSON } from "./app.js";

const cache = new Map();
const load = (path) => {
  if (!cache.has(path)) cache.set(path, getJSON(path).catch((e) => { cache.delete(path); throw e; }));
  return cache.get(path);
};
export const planIndex = () => load("data/plans/index.json");
export async function planFiles() { return Object.keys(await planIndex()).map((vg) => `data/plans/${vg}.json`); }
// Images des plans rangées sur le site (celles de Poképédia ne sont gardées qu'une fois vues).
export async function planImages() {
  const all = await Promise.all((await planFiles()).map(load));
  return [...new Set(all.flatMap((places) => Object.values(places).flat().map((f) => f.src)).filter((s) => s.startsWith("assets/")))];
}

// Étages d'un lieu, du plus haut au plus bas. « version » : ne garder que ceux de ce jeu ;
// sans version, le nom du jeu reste à dire (nameOf). « i » : rang dans le fichier, visé par les passages.
export async function plansOf(vg, loc, version) {
  if (!((await planIndex())[vg] || []).includes(+loc)) return [];
  const floors = (await load(`data/plans/${vg}.json`))[loc] || [];
  return floors.map((f, i) => ({ ...f, i })).filter((f) => !version || !f.v || f.v.includes(version));
}

// Noms d'étages du code des jeux (« B1F salle 2 ») en français. « 1F » est le rez-de-chaussée.
const nth = (n) => (n === 1 ? "1er" : `${n}e`);
export const floorText = (text) => (text || "")
  .replace(/\bB(\d+)F\b/g, (_, n) => `${nth(+n)} sous-sol`)
  .replace(/\b(\d+)F\b/g, (_, n) => (+n === 1 ? "RDC" : `${nth(+n - 1)} étage`))
  .replace(/^(RDC|\d+(?:er|e) (?:étage|sous-sol)|Marée (?:basse|haute)) (?=salle)/, "$1 · ");

const ZOOMS = [1, 1.6, 2.5, 4];
const local = (f) => f.src.startsWith("assets/");
const img = (f, lazy) => `<img src="${esc(f.src)}" width="${f.w}" height="${f.h}" alt="" ${lazy ? 'loading="lazy"' : ""} class="${local(f) ? "pix" : ""}">`;
const isExit = (x) => x[0] === "";
const links = (f) => (f.x || []).filter((x) => !isExit(x));
const at = (x, y, f) => `left:${((x / f.w) * 100).toFixed(2)}%;top:${((y / f.h) * 100).toFixed(2)}%`;

// Dessine les plans dans « box ». Options : floor (rang affiché, -1 = vue d'ensemble), note(f) (texte
// court sous le nom), more (autres choix : [[clé, nom]]), nameOf(f), onFloor(clé) à chaque changement.
// Rend { show(clé) }.
export function drawPlans(box, floors, { floor = -1, note = () => "", more = [], nameOf = (f) => f.n, onFloor = () => {} } = {}) {
  const byRank = new Map(floors.map((f) => [f.i, f])), one = floors.length === 1;
  let zoom = 0, current = floor;

  const destinations = (f) => [...new Set(links(f).map((x) => x[3]))].map((i) => byRank.get(i)).filter(Boolean);
  const cardHtml = (f) => {
    const to = destinations(f);
    return `<li><button type="button" class="plan-card" data-floor="${f.i}">
      <span class="plan-thumb">${img(f, true)}</span>
      <span class="plan-info"><b>${esc(nameOf(f))}</b>${f.e ? ` <span class="badge">Entrée</span>` : ""}
        ${note(f) ? `<small>${esc(note(f))}</small>` : ""}
        ${to.length ? `<small class="muted">Mène à : ${to.map((t) => esc(nameOf(t))).join(", ")}</small>` : ""}</span></button></li>`;
  };

  function floorHtml(f) {
    const k = floors.indexOf(f), up = floors[k - 1], down = floors[k + 1];
    const exits = (f.x || []).filter(isExit), objects = f.o || [];
    const ways = links(f).filter((x) => byRank.has(x[3]));
    return `<div class="plan-head"><h3>${esc(nameOf(f))}${f.e ? ` <span class="badge">Entrée</span>` : ""}</h3>
        ${one ? "" : `<span class="plan-step"><button type="button" data-floor="${up?.i}" ${up ? `aria-label="Plan précédent : ${esc(nameOf(up))}"` : "disabled aria-label=\"Plan précédent\""}>▲</button>
          <span class="small muted">${k + 1} / ${floors.length}</span>
          <button type="button" data-floor="${down?.i}" ${down ? `aria-label="Plan suivant : ${esc(nameOf(down))}"` : "disabled aria-label=\"Plan suivant\""}>▼</button></span>`}
        <span class="plan-step"><button type="button" data-zoom="-1" aria-label="Dézoomer le plan">−</button><button type="button" data-zoom="1" aria-label="Zoomer sur le plan">+</button></span></div>
      <div class="plan-scroll"><div class="plan-img">${img(f)}
        ${objects.map((o, i) => `<button type="button" class="plan-item${o[3] ? " hidden-item" : ""}" data-item="${i}" style="${at(o[0], o[1], f)}" aria-label="${esc(o[2])}${o[3] ? " (caché)" : ""}" title="${esc(o[2])}${o[3] ? " (caché)" : ""}"></button>`).join("")}
        ${exits.map((x) => `<span class="plan-exit" style="${at(x[1], x[2], f)}" title="Sortie : ${esc(x[3])}">⌂</span>`).join("")}
        ${ways.map((x) => `<button type="button" class="plan-way" data-way="${(f.x).indexOf(x)}" style="${at(x[1], x[2], f)}" aria-label="Passage ${x[0]} vers ${esc(nameOf(byRank.get(x[3])))}" title="Vers ${esc(nameOf(byRank.get(x[3])))}">${x[0]}</button>`).join("")}
      </div></div>
      <p class="plan-said small" aria-live="polite"></p>
      ${ways.length ? `<ul class="plan-ways">${ways.map((x) => `<li><button type="button" data-way="${f.x.indexOf(x)}"><i>${x[0]}</i> ${esc(nameOf(byRank.get(x[3])))}</button></li>`).join("")}</ul>` : ""}
      ${exits.length ? `<p class="small"><span class="plan-exit key">⌂</span> Sortie : ${[...new Set(exits.map((x) => x[3]))].map(esc).join(", ")}</p>` : ""}
      ${objects.length ? `<details class="plan-items"><summary>Objets à cet étage (${objects.length})</summary><ul>${objects.map((o, i) =>
        `<li><button type="button" data-find="${i}"><span class="plan-item key${o[3] ? " hidden-item" : ""}"></span> ${esc(o[2])}${o[3] ? ` <span class="muted">caché</span>` : ""}</button></li>`).join("")}</ul></details>` : ""}
      ${f.c ? `<p class="muted small">${esc(f.c)}</p>` : ""}
      <p class="muted plan-credit">${local(f) ? "Plan tiré du jeu." : `Plan : <a href="https://www.pokepedia.fr/" target="_blank" rel="noopener">Poképédia</a>.`}</p>`;
  }

  function draw(arrival) {
    const f = byRank.get(current) || (one ? floors[0] : null);
    const tab = (key, name) => `<button type="button" class="game-chip" data-floor="${key}" aria-pressed="${String(key) === String(current)}">${esc(name)}</button>`;
    const extra = more.some(([k]) => String(k) === String(current));
    box.className = "plans";
    box.innerHTML = `${one && !more.length ? "" : `<div class="plan-tabs" role="group" aria-label="Étage">${one ? "" : tab(-1, "Tous les étages")}${floors.map((x) => tab(x.i, nameOf(x))).join("")}${more.map(([k, n]) => tab(k, n)).join("")}</div>`}
      ${f ? floorHtml(f) : extra ? `<p class="muted small">Pas de plan pour cette partie du lieu.</p>`
        : `<p class="muted small">${floors.length} plans, du plus haut au plus bas. Touchez un étage pour l'agrandir.</p><ol class="plan-list">${floors.map(cardHtml).join("")}</ol>`}`;
    const row = box.querySelector(".plan-tabs"), on = row?.querySelector('[aria-pressed="true"]');
    if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
    if (f) { size(f); if (arrival) ping(arrival[0], arrival[1], f, arrival[2]); }
  }

  // À taille normale, le plan tient dans la largeur ; un petit plan n'est pas agrandi au-delà du double.
  function size(f) {
    const wrap = box.querySelector(".plan-img");
    wrap.style.width = `calc(min(100%, ${f.w * (local(f) ? 2 : 1)}px, ${((62 * f.w) / f.h).toFixed(1)}vh) * ${ZOOMS[zoom]})`;
    box.querySelector('[data-zoom="1"]').disabled = zoom === ZOOMS.length - 1;
    box.querySelector('[data-zoom="-1"]').disabled = !zoom;
  }
  // Montre un point du plan : le fait clignoter et l'amène au milieu de la vue.
  function ping(x, y, f, said) {
    const scroll = box.querySelector(".plan-scroll"), wrap = box.querySelector(".plan-img");
    wrap.querySelector(".plan-ping")?.remove();
    wrap.insertAdjacentHTML("beforeend", `<span class="plan-ping" style="${at(x, y, f)}"></span>`);
    scroll.scrollTo((x / f.w) * wrap.offsetWidth - scroll.clientWidth / 2, (y / f.h) * wrap.offsetHeight - scroll.clientHeight / 2);
    box.querySelector(".plan-said").textContent = said || "";
    const r = scroll.getBoundingClientRect();
    if (r.top < 60 || r.top > innerHeight * 0.7) window.scrollBy({ top: r.top - 130, behavior: "smooth" });
  }
  function go(key, arrival) {
    current = key;
    zoom = 0;
    draw(arrival);
    onFloor(key);
  }

  box.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b || !box.contains(b)) return;
    const f = byRank.get(current) || (one ? floors[0] : null), d = b.dataset;
    if (d.floor) {
      const inList = b.classList.contains("plan-card");
      go(/^-?\d+$/.test(d.floor) ? +d.floor : d.floor);
      if (inList && box.getBoundingClientRect().top < 60) box.scrollIntoView({ block: "start" });
    } else if (d.way) {
      const x = f.x[d.way];
      go(x[3], [x[4], x[5], `Vous arrivez ici depuis ${nameOf(f)}, par le passage ${x[0]}.`]);
    } else if (d.find || d.item) {
      const o = f.o[d.find ?? d.item];
      ping(o[0], o[1], f, `${o[2]}${o[3] ? " (caché)" : ""}`);
    } else if (d.zoom) {
      const s = box.querySelector(".plan-scroll"), cx = (s.scrollLeft + s.clientWidth / 2) / s.scrollWidth, cy = (s.scrollTop + s.clientHeight / 2) / s.scrollHeight;
      zoom = Math.max(0, Math.min(ZOOMS.length - 1, zoom + +d.zoom));
      size(f);
      s.scrollTo(cx * s.scrollWidth - s.clientWidth / 2, cy * s.scrollHeight - s.clientHeight / 2);
    }
  };
  draw();
}
