// Soluces : le chemin de chaque jeu, étape par étape (#/soluces/<groupe>/<chapitre>).
// Données : data/soluces/ (scripts/build_soluces.py, textes dans scripts/soluces/).
// Les étapes cochées restent sur l'appareil.
import { app, DB, LOCS, LOCNAMES, MAPS, SPRITE, esc, species, getJSON, ensureMoves, ensureAbilities, ensureLocations, currentVersion, setGame, movesVg, visibleVersions, groupedVersions } from "./app.js";
import { mapSvg } from "./map.js";
import { partyHtml } from "./rom.js";
import { drawPlans, plansOf } from "./plans.js";

const $ = (id) => document.getElementById(id);
const KEY = "pkmndex.soluces"; // { groupe: [numéros d'étape] }
let DONE = (() => {
  try { return Object.fromEntries(Object.entries(JSON.parse(localStorage.getItem(KEY)) || {}).map(([k, v]) => [k, new Set(v)])); }
  catch { return {}; }
})();
const save = () => localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(Object.entries(DONE).map(([k, v]) => [k, [...v]]))));

export const ensureSoluces = () => getJSON("data/soluces/index.json");
export const solucesFiles = async () => (await ensureSoluces()).vgs.map((vg) => `data/soluces/${vg}.json`);
const vgName = (vg) => (vg === "emeraude-stinj" ? "Émeraude Stinj" : visibleVersions().filter((v) => v.vg === vg).map((v) => v.name).join(" · "));

const steps = (c) => c.s.filter((s) => s.id);
const levels = (party) => { const l = party.map((q) => q[2]), a = Math.min(...l), b = Math.max(...l); return a === b ? `niv. ${a}` : `niv. ${a} à ${b}`; };

function bossHtml(b, c, i) {
  return `<details class="trainer sol-boss" data-c="${c}" data-i="${i}"><summary>
      <span class="tr-name"><strong>${esc(b.n)}</strong>${b.v ? ` <span class="badge soft">${esc(b.v)}</span>` : ""}</span>
      <span class="tr-mons">${b.p[0].map((q) => `<img class="pix" crossorigin="anonymous" src="${SPRITE(q[1] || q[0])}" alt="${esc(species(q[0])[1])}" width="40" height="40" loading="lazy">`).join("")}</span>
      <span class="small muted">${levels(b.p[0])}${b.p.length > 1 ? ` · ${b.w || "selon votre starter"}` : ""}</span>
    </summary><div class="tr-body"></div></details>`;
}
// Le Pokémon qui nomme une variante : le dernier que les autres équipes n'ont pas toutes.
const own = (b, party) => party.findLast((q) => !b.p.every((p) => p.some((x) => x[0] === q[0]))) || party.at(-1);
const bossBody = (b) => `${b.i ? `<p class="small">Objets : ${esc(b.i)}</p>` : ""}${b.p.map((party) =>
  `${b.p.length > 1 ? `<h4>Équipe avec ${esc(species(own(b, party)[0])[1])}</h4>` : ""}${partyHtml(party)}`).join("")}`;

function chapterHtml(c, i, done) {
  const list = steps(c), n = list.filter((s) => done.has(s.id)).length;
  return `<details class="sol-chap${n === list.length ? " done" : ""}" id="chap-${i}" data-i="${i}">
    <summary><span class="sol-num" aria-hidden="true">${i + 1}</span><h2>${esc(c.t)}</h2><span class="sol-count">${n} / ${list.length}</span></summary>
    <div class="sol-body"></div></details>`;
}
function bodyHtml(c, i, done) {
  const found = new Set(c.at.map((id) => LOCS.locations[id]?.[2]));
  const regions = Object.keys(MAPS).filter((r) => MAPS[r].nodes.some((n) => found.has(n.k)));
  return `<p class="sol-places">${c.at.map((id) => `<a class="chip" href="#/lieu/${id}">${esc(LOCS.locations[id][0])}</a>`).join("")}</p>
    <div class="sol-cols"><div class="sol-steps">${c.s.map((s, j) => s.k === "!" ? bossHtml(s, i, j)
      : s.k === "*" ? `<p class="sol-tip"><strong>Conseil</strong> ${s.h}</p>`
        : `<div class="sol-step"><input type="checkbox" id="s-${s.id}" data-id="${s.id}" ${done.has(s.id) ? "checked" : ""}><label for="s-${s.id}">${s.h}</label></div>`).join("")}
      <button type="button" class="sol-all">${steps(c).every((s) => done.has(s.id)) ? "Tout décocher" : "Chapitre terminé"}</button></div>
    ${regions.length ? `<div class="maps sol-map">${regions.map((r) => mapSvg(MAPS[r].img.title || DB.regions[r] || r, MAPS[r], LOCNAMES, found)).join("")}</div>` : ""}</div>
    <div class="sol-plans"></div>`;
}
// Plans des étages des lieux du chapitre, repliés ; dessinés à l'ouverture.
async function addPlans(box, vg, c) {
  for (const id of c.at) {
    const floors = await plansOf(vg, id);
    if (!floors.length) continue;
    const el = document.createElement("details"), view = document.createElement("div");
    el.className = "sol-plan";
    el.innerHTML = `<summary>${floors.length > 1 ? `Plans des étages : ${esc(LOCS.locations[id][0])} (${floors.length})` : `Plan : ${esc(LOCS.locations[id][0])}`}</summary>`;
    el.append(view);
    const nameOf = (f) => f.n + (f.v ? ` (${f.v.map((k) => DB.versions.find((v) => v.key === k)?.name || k).join(", ")})` : "");
    el.addEventListener("toggle", () => { if (el.open && !view.innerHTML) drawPlans(view, floors, { nameOf }); });
    box.append(el);
  }
}

export async function renderSoluces(arg) {
  const [index] = await Promise.all([ensureSoluces(), ensureLocations(), ensureMoves(), ensureAbilities()]);
  const [wanted, chap] = (arg || "").split("/");
  const versions = index.vgs.map((vg) => visibleVersions().find((v) => v.vg === vg));
  let vg = index.vgs.includes(wanted) ? wanted : movesVg(currentVersion());
  if (!index.vgs.includes(vg)) vg = index.vgs[0];
  if (movesVg(currentVersion()) !== vg) setGame(versions.find((v) => v.vg === vg).key);
  const guide = await getJSON(`data/soluces/${vg}.json`);
  const done = (DONE[vg] ??= new Set()), all = guide.flatMap(steps);
  document.title = `Soluce ${vgName(vg)} · PkmnDEX`;
  app.innerHTML = `
    <section class="filters sol-bar" aria-label="Jeu et progression">
      <select id="sol-game" aria-label="Jeu">${groupedVersions((v) => versions.includes(v)).map(([g, vs]) => `<optgroup label="${g}">${vs.map((v) =>
        `<option value="${v.vg}" ${v.vg === vg ? "selected" : ""}>${esc(vgName(v.vg))}</option>`).join("")}</optgroup>`).join("")}</select>
      <div class="sol-progress"><span id="sol-n"></span><div class="progress"><span id="sol-fill"></span></div></div>
      <button type="button" id="sol-next"></button>
    </section>
    <h1 class="sol-title">Soluce <span>${esc(vgName(vg))}</span></h1>
    <p class="muted">Cochez les étapes au fur et à mesure : elles restent enregistrées sur cet appareil. Attention, la soluce dévoile l'histoire.</p>
    <div id="sol-list">${guide.map((c, i) => chapterHtml(c, i, done)).join("")}</div>
    <p class="muted small">Textes écrits pour PkmnDEX. ${vg === "emeraude-stinj" ? "Équipes des dresseurs lues dans le code du jeu." : `Équipes des dresseurs : <a href="https://www.pokepedia.fr/" target="_blank" rel="noopener">Poképédia</a>, licence
      <a href="https://creativecommons.org/licenses/by-nc-sa/3.0/deed.fr" target="_blank" rel="noopener">CC BY-NC-SA 3.0</a>.`}</p>`;

  const list = $("sol-list"), box = (i) => $(`chap-${i}`);
  const next = () => guide.findIndex((c) => steps(c).some((s) => !done.has(s.id)));
  const progress = () => {
    const n = all.filter((s) => done.has(s.id)).length, i = next();
    $("sol-n").textContent = `${n} / ${all.length} étapes`;
    $("sol-fill").style.width = `${(n / all.length) * 100}%`;
    $("sol-next").textContent = i < 0 ? "Terminé !" : n ? "Reprendre" : "Commencer";
    $("sol-next").disabled = i < 0;
  };
  const refresh = (i) => {
    const mine = steps(guide[i]), n = mine.filter((s) => done.has(s.id)).length, el = box(i);
    el.classList.toggle("done", n === mine.length);
    el.querySelector(".sol-count").textContent = `${n} / ${mine.length}`;
    el.querySelector(".sol-all").textContent = n === mine.length ? "Tout décocher" : "Chapitre terminé";
    progress();
  };
  // Le contenu d'un chapitre (carte et équipes) n'est écrit qu'à l'ouverture.
  const fill = (i) => { const b = box(i).querySelector(".sol-body"); if (b.innerHTML) return;
    b.innerHTML = bodyHtml(guide[i], i, done);
    addPlans(b.querySelector(".sol-plans"), vg, guide[i]).catch((e) => console.warn("Plans :", e));
  };
  const open = (i) => {
    fill(i);
    box(i).open = true;
    const step = steps(guide[i]).find((s) => !done.has(s.id));
    const target = done.size && step ? $(`s-${step.id}`).parentElement : box(i);
    const top = target.getBoundingClientRect().top + scrollY;
    const bar = app.querySelector(".sol-bar"), sticky = parseFloat(getComputedStyle(bar).top) || 0;
    window.scrollTo({ top: Math.max(0, top - bar.offsetHeight - sticky - 12) });
  };
  // « toggle » ne remonte pas dans la page : l'écouter à la descente.
  list.addEventListener("toggle", (e) => {
    const el = e.target;
    if (!el.open) return;
    if (el.classList.contains("sol-chap")) fill(+el.dataset.i);
    const body = el.classList.contains("sol-boss") && el.querySelector(".tr-body");
    if (body && !body.innerHTML) body.innerHTML = bossBody(guide[+el.dataset.c].s[+el.dataset.i]);
  }, true);
  list.addEventListener("change", (e) => {
    const id = e.target.dataset.id;
    if (!id) return;
    if (e.target.checked) done.add(id); else done.delete(id);
    save();
    refresh(+e.target.closest(".sol-chap").dataset.i);
  });
  list.addEventListener("click", (e) => {
    const place = e.target.closest(".region-map [data-loc]");
    if (place) { location.hash = `#/lieu/${place.dataset.loc}`; return; }
    if (!e.target.closest(".sol-all")) return;
    const el = e.target.closest(".sol-chap"), i = +el.dataset.i, mine = steps(guide[i]), on = mine.some((s) => !done.has(s.id));
    for (const s of mine) { if (on) done.add(s.id); else done.delete(s.id); $(`s-${s.id}`).checked = on; }
    save();
    refresh(i);
  });
  $("sol-next").addEventListener("click", () => open(next()));
  $("sol-game").addEventListener("change", (e) => { location.hash = `#/soluces/${e.target.value}`; });
  progress();
  window.scrollTo(0, 0);
  if (chap && guide[+chap]) { fill(+chap); box(+chap).open = true; box(+chap).scrollIntoView(); }
  else if (next() >= 0) { fill(next()); box(next()).open = true; }
}

// Page Lieu : chapitres des soluces qui passent ici.
export async function solucesAt(id) {
  const { places } = await ensureSoluces();
  const rows = places[id] || [];
  if (!rows.length) return "";
  const guides = new Map(await Promise.all([...new Set(rows.map(([vg]) => vg))].map(async (vg) => [vg, await getJSON(`data/soluces/${vg}.json`)])));
  return `<section><h2>Dans les soluces</h2><ul class="sol-at">${[...guides].map(([vg, guide]) =>
    `<li><strong>${esc(vgName(vg))}</strong> ${rows.filter(([k]) => k === vg).map(([, i]) => `<a href="#/soluces/${vg}/${i}">${esc(guide[i].t)}</a>`).join(", ")}</li>`).join("")}</ul></section>`;
}
