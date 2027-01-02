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
  return floors.map((f, i) => ({ ...f, i, loc: +loc })).filter((f) => !version || !f.v || f.v.includes(version));
}

// Noms d'étages du code des jeux (« B1F salle 2 ») en français. « 1F » est le rez-de-chaussée.
const nth = (n) => (n === 1 ? "1er" : `${n}e`);
export const floorText = (text) => (text || "")
  .replace(/\bB(\d+)F\b/g, (_, n) => `${nth(+n)} sous-sol`)
  .replace(/\b(\d+)F\b/g, (_, n) => (+n === 1 ? "RDC" : `${nth(+n - 1)} étage`))
  .replace(/^(RDC|\d+(?:er|e) (?:étage|sous-sol)|Marée (?:basse|haute)) (?=salle)/, "$1 · ");

// Obstacles du décor : [capacité, un, plusieurs, image].
const OBSTACLES = { f: ["Force", "rocher à pousser", "rochers à pousser", "pushable-boulder"], r: ["Éclate-Roc", "rocher à casser", "rochers à casser", "breakable-rock"],
  c: ["Coupe", "arbre à couper", "arbres à couper", "cuttable-tree"], w: ["Cascade", "cascade à remonter", "cascades à remonter", ""] };

// « 2e sous-sol » est le B2 (ou B2F) des jeux : dire les deux.
export const withCode = (n) => n.replace(/(\d+)(er|e) sous-sol/, "$& (B$1)");

const ZOOMS = [1, 1.6, 2.5, 4];
const local = (f) => f.src.startsWith("assets/");
const img = (f, lazy) => `<img src="${esc(f.src)}" width="${f.w}" height="${f.h}" alt="" ${lazy ? 'loading="lazy"' : ""} class="${local(f) ? "pix" : ""}">`;
const ARROWS = { u: "↑", d: "↓", l: "←", r: "→" };
// Grand plan d'extérieur : il s'ouvre à une taille lisible et se fait glisser ; le premier cran le montre en entier.
const big = (f) => !!f?.t && (f.w > 640 || f.h > 1000);
const startZoom = (f) => (big(f) ? 1 : 0);
const isExit = (x) => x[0] === "";
const links = (f) => (f.x || []).filter((x) => !isExit(x));
// Passage : [repère, x, y, étage d'arrivée, x, y, sorte, repère à l'arrivée, 1 si sans retour].
const KIND = { t: "Téléporteur", h: "Trou", g: "Jet de vapeur", l: "Point de chute" };
const kindName = (x) => KIND[x[6]] || "Passage";
// Endroit du plan en mots : « en haut à droite ».
const where = (x, y, f) => {
  const h = x < f.w / 3 ? "à gauche" : x > (f.w * 2) / 3 ? "à droite" : "", v = y < f.h / 3 ? "en haut" : y > (f.h * 2) / 3 ? "en bas" : "";
  return v && h ? `${v} ${h}` : v || h ? `${v || h} au milieu`.replace("à gauche au milieu", "au milieu à gauche").replace("à droite au milieu", "au milieu à droite") : "au centre";
};
const at = (x, y, f) => `left:${((x / f.w) * 100).toFixed(2)}%;top:${((y / f.h) * 100).toFixed(2)}%`;

// Dessine les plans dans « box ». Options : floor (rang affiché, -1 = vue d'ensemble), note(f) (texte
// court sous le nom), more (autres choix : [[clé, nom]]), nameOf(f), onFloor(clé) à chaque changement.
// Rend { show(clé) }.
export function drawPlans(box, floors, { floor = -1, note = () => "", more = [], nameOf: named = (f) => f.n, onFloor = () => {}, link = (loc) => `#/lieu/${loc}` } = {}) {
  const byRank = new Map(floors.map((f) => [f.i, f])), one = floors.length === 1;
  const nameOf = (f) => withCode(named(f));
  const routes = floors.flatMap((f) => f.r || []).filter((r) => r.s.every(([i]) => byRank.has(i)));
  let zoom = startZoom(one ? floors[0] : byRank.get(floor)), current = floor, follow = -1, step = -1; // chemin suivi et étape en cours

  const destinations = (f) => [...new Set(links(f).filter((x) => x[6] !== "l" && x[3] !== f.i).map((x) => x[3]))].map((i) => byRank.get(i)).filter(Boolean);
  const cardHtml = (f) => {
    const to = destinations(f);
    return `<li><button type="button" class="plan-card" data-floor="${f.i}">
      <span class="plan-thumb">${img(f, true)}</span>
      <span class="plan-info"><b>${esc(nameOf(f))}</b>${f.e ? ` <span class="badge">Entrée</span>` : ""}
        ${note(f) ? `<small>${esc(note(f))}</small>` : ""}
        ${f.k ? `<small>À prévoir : ${Object.keys(OBSTACLES).filter((k) => f.k.some((b) => b[4] === k)).map((k) => OBSTACLES[k][0]).join(", ")}</small>` : ""}
        ${to.length ? `<small class="muted">Mène à : ${to.map((t) => esc(nameOf(t))).join(", ")}</small>` : ""}</span></button></li>`;
  };

  // « Téléporteur A1 : envoie sur A2, en bas à droite. »
  function target(x, f) {
    const to = byRank.get(x[3]), place = to.i === f.i ? where(x[4], x[5], to) : `${nameOf(to)}, ${where(x[4], x[5], to)}`;
    if (x[6] === "l") return `Point de chute ${x[0]} : on y tombe depuis ${nameOf(to)}`;
    return `${kindName(x)} ${x[0]} vers ${x[7] ? `${x[7]}, ` : ""}${place}${x[8] ? " (sans retour)" : ""}`;
  }
  // Liste sous le plan : escaliers et portes en bref, téléporteurs un par un avec leur destination.
  function wayList(f, ways) {
    const button = (x, text) => `<li><button type="button" data-way="${f.x.indexOf(x)}"><i${x[6] ? ` class="way-${x[6]}"` : ""}>${x[0]}</i> <span>${text}</span></button></li>`;
    const to = (x) => byRank.get(x[3]);
    const doors = ways.filter((x) => x[6] !== "t"), pads = ways.filter((x) => x[6] === "t");
    const doorText = (x) => esc(x[6] === "l" ? `point de chute depuis ${nameOf(to(x))}` : `${x[6] ? `${kindName(x).toLowerCase()} : ` : ""}${x[3] === f.i ? where(x[4], x[5], f) : nameOf(to(x))}`)
      + (x[8] && !x[6] ? ` <small class="muted">sans retour</small>` : "");
    return `${doors.length ? `${pads.length || f.k ? "<h4>Escaliers et portes</h4>" : ""}<ul class="plan-ways">${doors.map((x) => button(x, doorText(x))).join("")}</ul>` : ""}
      ${pads.length ? `<h4>Téléporteurs (${pads.length})</h4><p class="muted small">Touchez un téléporteur, ici ou sur le plan, pour voir où il envoie.</p>
        <ul class="plan-ways pads">${pads.map((x) => button(x, `<b aria-hidden="true">→</b> ${x[7] ? `<i class="way-t">${x[7]}</i> ` : ""}${esc(x[3] === f.i ? where(x[4], x[5], f) : nameOf(to(x)))}${x[8] ? ` <small class="muted">sans retour</small>` : ""}`)).join("")}</ul>` : ""}`;
  }

  // Chemins pas à pas : chaque étape montre le passage à prendre sur son plan.
  function routesHtml() {
    return routes.map((r, k) => `<details class="plan-route" data-route="${k}" ${k === follow ? "open" : ""}><summary>${esc(r.t)} (${r.s.length} passages)</summary>
      <ol>${r.s.map(([i, j], n) => { const x = byRank.get(i).x[j]; return `<li><button type="button" data-step="${n}" data-of="${k}" ${k === follow && n === step ? 'aria-current="step"' : ""}>
        <i class="${x[6] ? `way-${x[6]}` : ""}">${x[0]}</i> <span>${esc(nameOf(byRank.get(i)))}</span></button></li>`; }).join("")}</ol></details>`).join("");
  }
  function takeStep(k, n) {
    follow = k; step = n;
    const [i, j] = routes[k].s[n], f = byRank.get(i), x = f.x[j], to = byRank.get(x[3]);
    go(i, [x[1], x[2], `Étape ${n + 1} sur ${routes[k].s.length} : prenez ${x[6] === "t" ? "le téléporteur" : "le passage"} ${x[0]}. Il mène ${
      to.i === f.i ? where(x[4], x[5], f) : `ici : ${nameOf(to)}`}.${n === routes[k].s.length - 1 ? " C'est le dernier !" : ""}`]);
  }

  // Extérieur : portes des bâtiments et des grottes (lettres), bords vers les lieux voisins (flèches).
  function groundList(f) {
    const goTo = (loc, name) => (loc ? `<a href="${link(loc)}">${esc(name)}</a>` : esc(name));
    const ways = [...new Map((f.g || []).map((x) => [x[0] + x[3], x])).values()];
    return `${f.g ? `<p class="small plan-go"><b>Vers :</b> ${ways.map((x) => `<span>${ARROWS[x[0]]} ${goTo(x[4], x[3])}</span>`).join(" ")}</p>` : ""}
      ${f.d ? `<h4>Bâtiments et grottes</h4><ul class="plan-ways">${f.d.map((d, i) => `<li><button type="button" data-door="${i}"><i class="way-d">${d[0]}</i> <span>${esc(d[3])}</span></button></li>`).join("")}</ul>` : ""}`;
  }

  function blockList(blocks) {
    const rows = Object.entries(OBSTACLES).map(([k, t]) => [k, t, blocks.filter((b) => b[4] === k).length]).filter((r) => r[2]);
    return rows.length ? `<h4>Capacités à prévoir ici</h4><ul class="plan-ways">${rows.map(([k, t, n]) => `<li><button type="button" class="block-${k}" data-block="${k}" aria-pressed="false">
      ${t[3] ? `<img class="pix" src="assets/obstacles/${t[3]}.png" width="24" height="24" alt="">` : ""}<span><b>${t[0]}</b> : ${n} ${t[n > 1 ? 2 : 1]}</span></button></li>`).join("")}</ul>` : "";
  }

  function floorHtml(f) {
    const k = floors.indexOf(f), up = floors[k - 1], down = floors[k + 1];
    const exits = (f.x || []).filter(isExit), objects = f.o || [], blocks = f.k || [];
    const ways = links(f).filter((x) => byRank.has(x[3]));
    return `<div class="plan-head"><h3>${esc(nameOf(f))}${f.e ? ` <span class="badge">Entrée</span>` : ""}</h3>
        ${one ? "" : `<span class="plan-step"><button type="button" data-floor="${up?.i}" ${up ? `aria-label="Plan précédent : ${esc(nameOf(up))}"` : "disabled aria-label=\"Plan précédent\""}>▲</button>
          <span class="small muted">${k + 1} / ${floors.length}</span>
          <button type="button" data-floor="${down?.i}" ${down ? `aria-label="Plan suivant : ${esc(nameOf(down))}"` : "disabled aria-label=\"Plan suivant\""}>▼</button></span>`}
        <span class="plan-step"><button type="button" data-zoom="-1" aria-label="Dézoomer le plan">−</button><button type="button" data-zoom="1" aria-label="Zoomer sur le plan">+</button></span></div>
      <div class="plan-scroll"><div class="plan-img">${img(f)}
        ${blocks.map((b) => `<span class="plan-block block-${b[4]}" style="left:${(b[0] / f.w) * 100}%;top:${(b[1] / f.h) * 100}%;width:${(b[2] / f.w) * 100}%;height:${(b[3] / f.h) * 100}%" title="${OBSTACLES[b[4]][0]}"></span>`).join("")}
        ${objects.map((o, i) => `<button type="button" class="plan-item${o[3] === 2 ? " trap" : o[3] ? " hidden-item" : ""}" data-item="${i}" style="${at(o[0], o[1], f)}" aria-label="${esc(o[2])}${o[3] === 1 ? " (caché)" : ""}" title="${esc(o[2])}${o[3] === 1 ? " (caché)" : ""}"></button>`).join("")}
        ${exits.map((x) => `<span class="plan-exit" style="${at(x[1], x[2], f)}" title="Sortie : ${esc(x[3])}">⌂</span>`).join("")}
        ${(f.g || []).map((x) => `<span class="plan-edge edge-${x[0]}" style="${at(x[1], x[2], f)}" title="Vers ${esc(x[3])}">${ARROWS[x[0]]}</span>`).join("")}
        ${(f.d || []).map((d, i) => `<button type="button" class="plan-way way-d" data-door="${i}" style="${at(d[1], d[2], f)}" aria-label="${esc(d[3])}" title="${esc(d[3])}">${d[0]}</button>`).join("")}
        ${ways.map((x) => `<button type="button" class="plan-way${x[6] ? ` way-${x[6]}` : ""}" data-way="${f.x.indexOf(x)}" style="${at(x[1], x[2], f)}" aria-label="${esc(target(x, f))}" title="${esc(target(x, f))}">${x[0]}</button>`).join("")}
      </div></div>
      ${big(f) ? `<p class="muted small">Faites glisser le plan pour voir la suite, ou touchez − pour le voir en entier.</p>` : ""}
      <p class="plan-said small" aria-live="polite"></p>
      ${step >= 0 && step < routes[follow].s.length - 1 ? `<p><button type="button" class="plan-next" data-step="${step + 1}" data-of="${follow}">Étape suivante (${step + 2} / ${routes[follow].s.length})</button></p>` : ""}
      ${blockList(blocks)}
      ${groundList(f)}
      ${f.s === undefined || !byRank.has(f.s) ? "" : `<p class="plan-other"><button type="button" data-floor="${f.s}">Voir l'autre partie de cet étage : ${esc(nameOf(byRank.get(f.s)))}</button></p>`}
      ${wayList(f, ways)}
      ${exits.length ? `<p class="small"><span class="plan-exit key">⌂</span> Sortie : ${[...new Set(exits.map((x) => x[3]))].map(esc).join(", ")}</p>` : ""}
      ${objects.length ? `<details class="plan-items"><summary>Objets à cet étage (${objects.length})</summary><ul>${objects.map((o, i) =>
        `<li><button type="button" data-find="${i}"><span class="plan-item key${o[3] === 2 ? " trap" : o[3] ? " hidden-item" : ""}"></span> ${esc(o[2])}${o[3] === 1 ? ` <span class="muted">caché</span>` : ""}</button></li>`).join("")}</ul></details>` : ""}
      ${f.c ? `<p class="muted small">${esc(f.c)}</p>` : ""}
      <p class="muted plan-credit">${local(f) ? "Plan tiré du jeu." : `Plan : <a href="https://www.pokepedia.fr/" target="_blank" rel="noopener">Poképédia</a>.`}</p>`;
  }

  function draw(arrival) {
    const f = byRank.get(current) || (one ? floors[0] : null);
    const tab = (key, name) => `<button type="button" class="game-chip" data-floor="${key}" aria-pressed="${String(key) === String(current)}">${esc(name)}</button>`;
    const extra = more.some(([k]) => String(k) === String(current));
    box.className = "plans";
    box.innerHTML = `${one && !more.length ? "" : `<div class="plan-tabs" role="group" aria-label="Étage">${one ? "" : tab(-1, "Tous les étages")}${floors.map((x) => tab(x.i, nameOf(x))).join("")}${more.map(([k, n]) => tab(k, withCode(n))).join("")}</div>`}
      ${routesHtml()}
      ${f ? floorHtml(f) : extra ? `<p class="muted small">Pas de plan pour cette partie du lieu.</p>`
        : `<p class="muted small">${floors.length} plans, du plus haut au plus bas. Touchez un étage pour l'agrandir.</p><ol class="plan-list">${floors.map(cardHtml).join("")}</ol>`}`;
    const row = box.querySelector(".plan-tabs"), on = row?.querySelector('[aria-pressed="true"]');
    if (on) row.scrollLeft = on.offsetLeft - row.offsetLeft - (row.clientWidth - on.offsetWidth) / 2;
    if (f) {
      size(f);
      // Plan plus large que haut : commencer sur un bâtiment ou au milieu, pas sur un bord vide.
      if (big(f) && f.w > f.h) {
        const s = box.querySelector(".plan-scroll"), d = f.d?.[0] || ["", f.w / 2, f.h / 2];
        s.scrollTo((d[1] / f.w) * s.scrollWidth - s.clientWidth / 2, (d[2] / f.h) * s.scrollHeight - s.clientHeight / 2);
      }
      if (arrival) ping(arrival[0], arrival[1], f, arrival[2]); }
  }

  // À taille normale, le plan tient dans la largeur ; un petit plan n'est pas agrandi au-delà du double.
  function size(f) {
    const wrap = box.querySelector(".plan-img");
    const fit = `min(100%, ${f.w * (local(f) ? 2 : 1)}px, ${((62 * f.w) / f.h).toFixed(1)}vh)`;
    wrap.style.width = big(f) ? (zoom ? `max(${fit}, ${Math.round(f.w * 0.62 * ZOOMS[zoom - 1])}px)` : fit) : `calc(${fit} * ${ZOOMS[zoom]})`;
    box.querySelector('[data-zoom="1"]').disabled = zoom === ZOOMS.length - 1;
    box.querySelector('[data-zoom="-1"]').disabled = !zoom;
  }
  // Montre un point du plan : le fait clignoter et l'amène au milieu de la vue.
  function ping(x, y, f, said) {
    const scroll = box.querySelector(".plan-scroll"), wrap = box.querySelector(".plan-img");
    for (const el of wrap.querySelectorAll(".plan-ping, .plan-trace")) el.remove();
    wrap.insertAdjacentHTML("beforeend", `<span class="plan-ping" style="${at(x, y, f)}"></span>`);
    scroll.scrollTo((x / f.w) * wrap.offsetWidth - scroll.clientWidth / 2, (y / f.h) * wrap.offsetHeight - scroll.clientHeight / 2);
    box.querySelector(".plan-said").textContent = said || "";
    const r = scroll.getBoundingClientRect();
    if (r.top < 60 || r.top > innerHeight * 0.7) window.scrollBy({ top: r.top - 130, behavior: "smooth" });
  }
  // Passage qui reste sur le même étage : le trajet est dessiné, du départ à l'arrivée.
  function trace(x, f) {
    ping(x[4], x[5], f, `${target(x, f)}.`);
    const wrap = box.querySelector(".plan-img");
    wrap.querySelector(".plan-trace")?.remove();
    wrap.insertAdjacentHTML("beforeend", `<svg class="plan-trace" viewBox="0 0 ${f.w} ${f.h}" preserveAspectRatio="none" aria-hidden="true">
      <line class="under" x1="${x[1]}" y1="${x[2]}" x2="${x[4]}" y2="${x[5]}"/><line x1="${x[1]}" y1="${x[2]}" x2="${x[4]}" y2="${x[5]}"/></svg>`);
    for (const b of box.querySelectorAll("[data-way]")) b.classList.toggle("on", b.dataset.way === String(f.x.indexOf(x)));
  }
  function go(key, arrival) {
    current = key;
    zoom = startZoom(byRank.get(key));
    draw(arrival);
    onFloor(key);
  }

  box.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b || !box.contains(b)) return;
    const f = byRank.get(current) || (one ? floors[0] : null), d = b.dataset;
    if (d.step) takeStep(+d.of, +d.step);
    else if (d.floor) {
      const inList = b.classList.contains("plan-card");
      go(/^-?\d+$/.test(d.floor) ? +d.floor : d.floor);
      if (inList && box.getBoundingClientRect().top < 60) box.scrollIntoView({ block: "start" });
    } else if (d.way) {
      const x = f.x[d.way];
      if (x[6] === "l") {
        go(x[3], [x[4], x[5], `C'est d'ici que l'on tombe sur ${nameOf(f)}, au point ${x[0]}.`]);
      } else if (x[3] === f.i) {
        trace(x, f);
      } else go(x[3], [x[4], x[5], `Vous arrivez ici depuis ${nameOf(f)}, par le ${kindName(x).toLowerCase()} ${x[0]}.${x[8] ? " Pas de retour par ici." : ""}`]);
    } else if (d.block) { // fait ressortir tous les obstacles de cette sorte
      const on = b.getAttribute("aria-pressed") !== "true";
      for (const el of box.querySelectorAll("[data-block]")) el.setAttribute("aria-pressed", String(on && el === b));
      for (const el of box.querySelectorAll(".plan-block")) el.classList.toggle("on", on && el.classList.contains(`block-${d.block}`));
      if (on && big(f)) { zoom = 0; size(f); } // tous visibles d'un coup
      if (on) box.querySelector(".plan-head").scrollIntoView({ block: "nearest", behavior: "smooth" });
    } else if (d.door) {
      const x = f.d[d.door];
      ping(x[1], x[2], f, x[3]);
      if (x[4] && x[4] !== f.loc) box.querySelector(".plan-said").insertAdjacentHTML("beforeend", ` · <a href="${link(x[4])}">Voir ce lieu</a>`);
    } else if (d.find || d.item) {
      const o = f.o[d.find ?? d.item];
      ping(o[0], o[1], f, `${o[2]}${o[3] === 1 ? " (caché)" : ""}`);
    } else if (d.zoom) {
      const s = box.querySelector(".plan-scroll"), cx = (s.scrollLeft + s.clientWidth / 2) / s.scrollWidth, cy = (s.scrollTop + s.clientHeight / 2) / s.scrollHeight;
      zoom = Math.max(0, Math.min(ZOOMS.length - 1, zoom + +d.zoom));
      size(f);
      s.scrollTo(cx * s.scrollWidth - s.clientWidth / 2, cy * s.scrollHeight - s.clientHeight / 2);
    }
  };
  draw();
}
