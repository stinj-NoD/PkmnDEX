// Outils : comparateur, constructeur d'équipe, calculateur de statistiques et de dégâts.
import {
  app, DB, MOVES, ABILITIES, STAT_LABELS, DAMAGE_CLASS, SPRITE, esc, norm, pad, species, typeBadge,
  loadPokemon, ensureMoves, ensureAbilities, ensureLocations, detailsForGame, describeEvolution, visibleVersions, currentVersion, inGame, movesVg,
  typesIn, abilitiesIn, weaknesses, backNav, gameSelectHtml, bindPageGame, setGame,
} from "./app.js";

const $ = (id) => document.getElementById(id);
const store = (key, fallback) => { try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch { return fallback; } };
const keep = (key, v) => localStorage.setItem(key, JSON.stringify(v));
const sum = (a) => a.reduce((x, y) => x + y, 0);
const times = (m) => ({ 0: "×0", 0.25: "×¼", 0.5: "×½", 1: "×1", 2: "×2", 4: "×4" })[m] || `×${m}`;

// ---------------------------------------------------------------- choix d'un Pokémon
// Un Pokémon choisi = { s: numéro, f: forme (0 = forme de base) }.
// Pokémon qui répondent à la saisie : numéro exact, puis début du nom, puis milieu du nom (français ou anglais).
function searchSpecies(text, ok) {
  const q = norm(text.trim()), list = DB.species.filter(ok);
  if (!q) return list;
  const num = /^#?\d+$/.test(q) ? +q.replace("#", "") : 0;
  const rank = ([id, fr, en]) => {
    const f = norm(fr), e = norm(en);
    return id === num || f === q ? 0 : e === q ? 1 : f.startsWith(q) ? 2 : e.startsWith(q) ? 3 : f.includes(q) ? 4 : e.includes(q) ? 5 : 9;
  };
  return list.map((s) => [rank(s), s]).filter(([n]) => n < 9).sort((a, b) => a[0] - b[0]).map(([, s]) => s);
}

// Champ de recherche avec sa liste de choix. Liste faite maison : celle du navigateur (<datalist>)
// ne s'affiche pas sur tous les téléphones.
const pickInput = (id, label, value = "") => `<div class="pick"><input type="search" id="${id}" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}-list"
  aria-label="${label}" placeholder="Nom ou numéro…" value="${esc(value)}" autocomplete="off" autocorrect="off" spellcheck="false">
  <ul class="pick-list" id="${id}-list" role="listbox" aria-label="Pokémon proposés" aria-live="off" hidden></ul></div>`;

// ok : espèces proposées ; pick : espèce choisie ; clear : champ vidé (sinon l'ancien nom revient).
function bindPick(id, { ok = () => true, pick, clear }) {
  const input = $(id), list = $(`${id}-list`), start = input.value;
  let found = [], active = -1, done = false;
  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); };
  const finish = (fn, arg) => { done = true; close(); input.blur(); fn(arg); };
  // La liste tient entre le champ et le clavier (ou la barre du bas) ; s'il manque de la place, le champ remonte.
  const fit = () => {
    if (list.hidden) return;
    const vv = window.visualViewport, root = document.documentElement;
    const bar = root.classList.contains("typing") ? 0 : parseFloat(getComputedStyle(root).scrollPaddingBottom) || 0;
    const room = () => (vv ? vv.offsetTop + vv.height : innerHeight) - bar - input.getBoundingClientRect().bottom - 14;
    list.style.maxHeight = "340px";
    if (room() < 230) input.parentElement.scrollIntoView({ block: "start" });
    list.style.maxHeight = `${Math.max(130, Math.min(340, room()))}px`;
  };
  const mark = (n) => {
    list.children[active]?.setAttribute("aria-selected", "false");
    active = n;
    const el = list.children[n];
    if (!el) return;
    el.setAttribute("aria-selected", "true");
    el.scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", el.id);
  };
  const open = (text) => {
    found = searchSpecies(text, ok);
    active = -1;
    input.removeAttribute("aria-activedescendant");
    list.innerHTML = found.map(([n, fr], i) => `<li role="option" id="${id}-${i}" data-i="${i}" aria-selected="false">
      <img class="pix" crossorigin="anonymous" loading="lazy" src="${SPRITE(n)}" alt="" width="40" height="40"><span>${esc(fr)}</span><small>#${pad(n)}</small></li>`).join("")
      || `<li class="none" role="presentation">Aucun Pokémon trouvé</li>`;
    list.scrollTop = 0;
    const was = list.hidden;
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    if (was) fit();
  };
  input.addEventListener("focus", () => { input.select(); open(""); });
  input.addEventListener("click", () => { if (list.hidden) open(input.value === start ? "" : input.value); });
  input.addEventListener("input", () => open(input.value));
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (list.hidden) open(input.value === start ? "" : input.value);
      if (found.length) mark(e.key === "ArrowDown" ? (active + 1) % found.length : (active > 0 ? active : found.length) - 1);
    } else if (e.key === "Enter") {
      e.preventDefault();
      const s = found[active] || (input.value.trim() && input.value !== start ? found[0] : null);
      if (s && !list.hidden) finish(pick, s);
    } else if (e.key === "Escape" && !list.hidden) { e.preventDefault(); close(); }
  });
  list.addEventListener("mousedown", (e) => e.preventDefault()); // garde le champ actif pendant le choix
  list.addEventListener("click", (e) => {
    const li = e.target.closest("[data-i]");
    if (li) finish(pick, found[+li.dataset.i]);
  });
  input.addEventListener("blur", () => {
    if (done) return;
    close();
    if (!input.value.trim() && start && clear) finish(clear);
    else input.value = start;
  });
  const vv = window.visualViewport;
  const resize = () => { if (input.isConnected) fit(); else vv.removeEventListener("resize", resize); };
  vv?.addEventListener("resize", resize);
}

// Données d'un Pokémon choisi, dans le jeu donné (ou les valeurs actuelles).
async function resolve(mon, version = null) {
  const p = await loadPokemon(mon.s);
  const form = mon.f && (p.forms || []).find((f) => f.id === mon.f);
  return {
    p, form, name: form ? form.name : p.name, sprite: SPRITE(form ? form.id : p.id), stats: form ? form.stats : p.stats,
    types: form ? form.types : version ? typesIn(p, version) : p.types,
    abil: form ? form.abil : version ? abilitiesIn(p, version) : p.abil,
  };
}
const formsHere = (p, version) => (p.forms || []).filter((f) => !version || f.vgs.includes(version.vg) || f.vgs.includes(movesVg(version)));
function formSelect(p, mon, version, attrs) {
  const forms = formsHere(p, version);
  if (!forms.length) return "";
  return `<select ${attrs} aria-label="Forme"><option value="0">Forme de base</option>${forms.map((f) =>
    `<option value="${f.id}" ${f.id === mon.f ? "selected" : ""}>${esc(f.name)}</option>`).join("")}</select>`;
}
const sprite = (r, size = 96) => `<img class="pix" crossorigin="anonymous" src="${r.sprite}" alt="" width="${size}" height="${size}">`;

// ---------------------------------------------------------------- familles et attaques
const REGIONAL = new Set(["alola", "galar", "hisui", "paldea"]);
// Espèces qui n'évoluent que d'une forme précise du Pokémon d'avant.
const FROM_FORM = { 862: "galar", 863: "galar", 864: "galar", 865: "galar", 866: "galar", 867: "galar",
  902: "white-striped", 903: "hisui", 904: "hisui", 980: "paldea" };
const isForm = (f, kind) => f.kind === kind || f.k.endsWith(`-${kind}`);
const findForm = (p, kind) => (p.forms || []).find((f) => isForm(f, kind));
const suffix = (f) => f.k.split("-").slice(1).join("-"); // « pumpkaboo-small » -> « small »

// Chemin de la base de la famille jusqu'à l'espèce : [nœuds de l'arbre d'évolution].
function evoPath(node, id) {
  if (!node) return null;
  if (node.s === id) return [node];
  for (const c of node.to) { const r = evoPath(c, id); if (r) return [node, ...r]; }
  return null;
}

// Attaques qu'une espèce (ou sa forme) apprend elle-même dans un jeu : niveau, CT/CS, reproduction, tuteur, cadeau…
function ownMoves(p, form, version) {
  const pick = (field) => (field || {})[version.vg] || (field || {})[movesVg(version)] || [];
  const ids = form?.mv ? pick(form.mv)
    : [...pick(p.moves).map(([, id]) => id), ...pick(p.tm), ...pick(p.egg), ...pick(p.tutor), ...pick(p.special).map(([id]) => id)];
  return [...new Set(ids)].filter((id) => MOVES[id]);
}

// Attaques possibles d'un Pokémon : les siennes, et celles qu'il garde en évoluant (attaques Œuf comprises).
async function movePool({ p, form }, version) {
  const own = ownMoves(p, form, version).sort(byMoveName), before = new Set();
  const path = (evoPath(p.evo, p.id) || []).slice(0, -1).reverse();
  let child = p, childForm = form;
  for (const { s } of path) {
    const parent = await loadPokemon(s).catch(() => null); // fiche absente hors ligne : on fait sans
    if (!parent) break;
    const kind = FROM_FORM[child.id] || (childForm && (REGIONAL.has(childForm.kind) ? childForm.kind : suffix(childForm)));
    const parentForm = kind ? findForm(parent, kind) : null;
    for (const id of ownMoves(parent, parentForm, version)) before.add(id);
    [child, childForm] = [parent, parentForm];
  }
  return { own, before: [...before].filter((id) => !own.includes(id)).sort(byMoveName), from: path.map(({ s }) => species(s)[1]) };
}

// Évolutions possibles dans ce jeu : [{ s, f, name, how }].
async function evolutions({ p, form }, version) {
  if (form && ["mega", "primal", "gmax"].includes(form.kind)) form = null;
  const node = evoPath(p.evo, p.id)?.at(-1);
  const home = [...version.regions.map((r) => DB.regions[r]), ...(movesVg(version) === "sword-shield" ? ["Galar"] : [])];
  // La forme de départ et celle d'arrivée se voient déjà sur la carte : inutile de les répéter dans la condition.
  const short = (x) => ({ ...x, form_note: "", region: "", note: (x.note || "").replace(/(^|, )(seulement )?depuis la forme.*$/, "") });
  const out = [];
  for (const { s, d } of node?.to || []) {
    if (s === 490) continue; // Manaphy pond Phione, mais Phione n'évolue pas
    const t = await loadPokemon(s).catch(() => null);
    if (!t) continue;
    const here = formsHere(t, version), base = inGame(species(s), version), need = FROM_FORM[s];
    const marked = (x) => !!(x.form || x.form_note || /(^|, )(seulement )?depuis la forme/.test(x.note || ""));
    const add = (f, regional) => {
      const fits = d.filter((x) => marked(x) === regional), exact = d.filter((x) => x.vg === movesVg(version));
      const inExact = exact.filter((x) => fits.includes(x));
      let how = inExact.length ? inExact : version.custom && exact.length ? exact : detailsForGame(fits, version);
      if (!how.length) how = fits.length ? fits : detailsForGame(d, version);
      if (how.length && how.every((x) => x.t === "none")) return; // impossible dans ce jeu
      out.push({ s, f: f?.id || 0, name: f ? f.name : t.name, sprite: SPRITE(f?.id || s), how: [...new Set(how.map((x) => describeEvolution(short(x))))].join(" ou ") || "Condition inconnue" });
    };
    if (need) {
      if (form && isForm(form, need) && base) add(null, REGIONAL.has(need) && !!version.custom);
    } else if (form && REGIONAL.has(form.kind)) {
      const f = here.find((x) => x.kind === form.kind);
      if (f) add(f, true);
    } else {
      // Pikachu devient Raichu d'Alola en Alola ; dans la ROM, la forme dépend de l'île.
      const local = here.find((f) => REGIONAL.has(f.kind) && !findForm(p, f.kind) && d.some((x) => version.custom
        ? x.vg === version.vg && x.form_note : x.form === f.k && home.includes(x.region)));
      const same = form && here.find((f) => f.kind === "other" && suffix(f) === suffix(form));
      if (base && (!local || version.custom)) add(same || null, false);
      if (local) add(local, true);
    }
  }
  return out;
}
const byMoveName = (a, b) => MOVES[a][0].localeCompare(MOVES[b][0], "fr");

// ---------------------------------------------------------------- comparateur
export async function renderCompare(arg) {
  document.title = "Comparer · PkmnDEX";
  const parse = (t) => { const m = /^(\d+)(?:f(\d+))?$/.exec(t || ""); return m && species(+m[1]) ? { s: +m[1], f: +(m[2] || 0) } : null; };
  const mons = (arg || "").split("/").slice(0, 2).map(parse);
  while (mons.length < 2) mons.push(null);
  const code = (m) => (m ? `${m.s}${m.f ? `f${m.f}` : ""}` : "0");
  await ensureAbilities();
  app.innerHTML = `${backNav}<article class="sheet">
    <header class="page-head sticker"><p class="num">Outil</p><h1>Comparer deux Pokémon</h1></header>
    <section class="versus" id="versus"></section></article>`;
  const draw = async () => {
    history.replaceState(null, "", `#/comparer/${mons.map(code).join("/")}`);
    const r = await Promise.all(mons.map((m) => m && resolve(m)));
    const head = (i) => `<div class="vs-col">
      ${r[i] ? `<a href="#/pokemon/${mons[i].s}">${sprite(r[i])}</a>` : `<div class="ghost">?</div>`}
      ${pickInput(`vs-${i}`, `Pokémon ${i + 1}`, r[i]?.p.name)}
      ${r[i] ? formSelect(r[i].p, mons[i], null, `data-i="${i}" class="vs-form"`) + `<p class="types">${r[i].types.map(typeBadge).join("")}</p>` : ""}</div>`;
    const row = (label, a, b, best = 0) => `<tr><td class="${best > 0 ? "best" : ""}">${a}</td><th>${label}</th><td class="${best < 0 ? "best" : ""}">${b}</td></tr>`;
    const bar = (v) => `<span class="vbar"><span style="width:${Math.min(100, v / 2)}%"></span></span>`;
    let table = `<p class="muted">Choisissez deux Pokémon pour comparer leurs statistiques, leurs faiblesses et leurs talents.</p>`;
    if (r[0] && r[1]) {
      const [a, b] = r;
      const weak = (x) => { const m = weaknesses(x.types, 9); const l = Object.keys(m).filter((t) => m[t] > 1).sort((p, q) => m[q] - m[p]);
        return `<span class="types">${l.map((t) => typeBadge(t) + (m[t] === 4 ? "<small>×4</small>" : "")).join("") || "Aucune"}</span>`; };
      const abil = (x) => x.abil.map(([id, h]) => `<a href="#/talent/${id}">${esc(ABILITIES[id]?.[0] || "?")}</a>${h ? " <small>(caché)</small>" : ""}`).join("<br>") || "—";
      table = `<table class="vs-table"><tbody>
        ${STAT_LABELS.map((l, i) => row(l, `<strong>${a.stats[i]}</strong>${bar(a.stats[i])}`, `<strong>${b.stats[i]}</strong>${bar(b.stats[i])}`, a.stats[i] - b.stats[i])).join("")}
        ${row("Total", `<strong>${sum(a.stats)}</strong>`, `<strong>${sum(b.stats)}</strong>`, sum(a.stats) - sum(b.stats))}
        ${row("Faiblesses", weak(a), weak(b))}
        ${row("Talents", abil(a), abil(b))}
        </tbody></table>
        <p class="muted small">La meilleure valeur est surlignée. Statistiques, types et talents actuels.</p>`;
    }
    $("versus").innerHTML = `<div class="vs-heads">${head(0)}<span class="vs">VS</span>${head(1)}</div>${table}`;
    for (const i of [0, 1]) bindPick(`vs-${i}`, {
      pick: (s) => { mons[i] = { s: s[0], f: 0 }; draw(); },
      clear: () => { mons[i] = null; draw(); },
    });
    for (const el of app.querySelectorAll(".vs-form")) el.addEventListener("change", () => { mons[+el.dataset.i].f = +el.value; draw(); });
  };
  await draw();
  window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- équipe
const TEAM_KEY = "pkmndex.teams"; // { clé du jeu: [{s, f, m: [attaques]}] }
const TEAM_MAX = 6;
export function addToTeam(versionKey, s) {
  const teams = store(TEAM_KEY, {});
  const team = (teams[versionKey] ??= []);
  if (team.length >= TEAM_MAX) return `L'équipe est déjà complète (${TEAM_MAX} Pokémon).`;
  team.push({ s, f: 0, m: [] });
  keep(TEAM_KEY, teams);
  return `Ajouté à l'équipe (${team.length}/${TEAM_MAX}).`;
}

export async function renderTeam() {
  document.title = "Mon équipe · PkmnDEX";
  await Promise.all([ensureMoves(), ensureAbilities(), ensureLocations()]);
  const versions = visibleVersions();
  let undo = null; // dernière évolution, annulable tant que l'équipe n'a pas changé : { i, mon, name }
  app.innerHTML = `${backNav}<article class="sheet">
    <header class="page-head sticker"><p class="num">Outil</p><h1>Mon équipe</h1>
      <p>Composez une équipe de ${TEAM_MAX} Pokémon par jeu, puis regardez ce qui lui manque. Elle est gardée sur cet appareil.</p></header>
    <section>${gameSelectHtml(versions, "Équipe dans")}<div id="team"></div></section>
    <div id="team-info"></div></article>`;
  const draw = async () => {
    const v = currentVersion(), teams = store(TEAM_KEY, {});
    const team = (teams[v.key] || []).filter((m) => species(m.s));
    const save = (evolved = null) => { undo = evolved; teams[v.key] = team; keep(TEAM_KEY, teams); return draw(); };
    const ok = (s) => inGame(s, v);
    const r = await Promise.all(team.map((m) => resolve(m, v)));
    const [pools, evos] = await Promise.all([Promise.all(r.map((x) => movePool(x, v))), Promise.all(r.map((x) => evolutions(x, v)))]);
    if (currentVersion() !== v) return; // jeu changé pendant le chargement
    const evoBtn = (e, i, k) => `<button type="button" class="evo-btn" data-evo="${i}" data-k="${k}">
      <img class="pix" crossorigin="anonymous" src="${e.sprite}" alt="" width="44" height="44"><span><strong>${esc(e.name)}</strong><small>${e.how}</small></span></button>`;
    const card = (m, i) => {
      const x = r[i], { own, before, from } = pools[i];
      const opts = (cur) => {
        const list = (ids) => ids.map((id) => `<option value="${id}" ${id === cur ? "selected" : ""}>${esc(MOVES[id][0])} (${esc(DB.types[MOVES[id][1]] || "?")})</option>`).join("");
        const lost = cur && MOVES[cur] && !own.includes(cur) && !before.includes(cur);
        return `<option value="">— attaque —</option>${lost ? `<optgroup label="Pas dans ce jeu pour ce Pokémon">${list([cur])}</optgroup>` : ""}${
          before.length ? `<optgroup label="Attaques de ${esc(x.name)}">${list(own)}</optgroup><optgroup label="Apprises avant d'évoluer (${esc(from.join(", "))})">${list(before)}</optgroup>` : list(own)}`;
      };
      return `<article class="slot"><button type="button" class="slot-x" data-rm="${i}" aria-label="Retirer ${esc(x.name)}">×</button>
        <a href="#/pokemon/${m.s}">${sprite(x, 80)}</a><h3>${esc(x.name)}</h3>
        <p class="types">${x.types.map(typeBadge).join("")}</p>
        ${undo?.i === i ? `<p class="evo-done" role="status">${esc(undo.name)} a évolué. <button type="button" id="evo-undo">Annuler</button></p>` : ""}
        ${formSelect(x.p, m, v, `data-form="${i}"`)}
        ${evos[i].length ? `<details class="evolve"><summary>Faire évoluer</summary>${evos[i].map((e, k) => evoBtn(e, i, k)).join("")}</details>` : ""}
        ${[0, 1, 2, 3].map((k) => `<select data-mv="${i}" data-k="${k}" aria-label="Attaque ${k + 1} de ${esc(x.name)}">${opts(m.m[k])}</select>`).join("")}</article>`;
    };
    $("team").innerHTML = `<div class="slots">${team.map(card).join("")}
      ${team.length < TEAM_MAX ? `<div class="slot add"><label for="team-q">Ajouter un Pokémon</label>
        ${pickInput("team-q", "Ajouter un Pokémon")}
        <p class="small muted">${team.length} / ${TEAM_MAX}</p></div>` : ""}</div>`;
    $("evo-undo")?.addEventListener("click", () => { team[undo.i] = undo.mon; save(); });
    for (const b of app.querySelectorAll("[data-evo]")) b.addEventListener("click", () => {
      const i = +b.dataset.evo, e = evos[i][+b.dataset.k], mon = team[i];
      team[i] = { ...mon, s: e.s, f: e.f }; // les attaques choisies restent
      save({ i, mon, name: r[i].name }).then(() => $("evo-undo")?.focus({ preventScroll: true }));
    });
    $("team-info").innerHTML = team.length ? teamAnalysis(team, r, v) : "";
    if (team.length < TEAM_MAX) bindPick("team-q", { ok, pick: (s) => { team.push({ s: s[0], f: 0, m: [] }); save(); } });
    for (const b of app.querySelectorAll("[data-rm]")) b.addEventListener("click", () => { team.splice(+b.dataset.rm, 1); save(); });
    for (const b of app.querySelectorAll("[data-form]")) b.addEventListener("change", () => { team[+b.dataset.form].f = +b.value; save(); });
    for (const b of app.querySelectorAll("[data-mv]")) b.addEventListener("change", () => {
      const m = team[+b.dataset.mv].m;
      m[+b.dataset.k] = +b.value || null;
      save();
    });
  };
  bindPageGame(() => { undo = null; draw(); });
  await draw();
  window.scrollTo(0, 0);
}

function teamAnalysis(team, r, v) {
  const chart = DB.typeCharts[v.gen] || DB.typeCharts[9];
  const types = Object.keys(chart);
  const def = r.map((x) => weaknesses(x.types, v.gen));
  // Types d'attaque : ceux des attaques choisies, sinon les types du Pokémon.
  const atk = team.map((m, i) => {
    const chosen = m.m.filter((id) => id && MOVES[id] && MOVES[id][5] !== "status").map((id) => MOVES[id][1]);
    return [...new Set(chosen.length ? chosen : r[i].types)].filter((t) => chart[t]);
  });
  const best = Object.fromEntries(types.map((t) => [t, Math.max(...atk.flat().map((a) => chart[a][t] ?? 1), 0)]));
  const strong = types.filter((t) => best[t] >= 2), hole = types.filter((t) => best[t] < 2);
  const danger = types.filter((t) => def.filter((d) => d[t] > 1).length > def.filter((d) => d[t] < 1).length);
  const cls = (m) => (m > 1 ? "bad" : m < 1 ? "good" : "");
  return `<section><h2>En attaque</h2>
      <table class="matchup"><tr><th>Très efficace contre</th><td><span class="types">${strong.map(typeBadge).join("") || "aucun type"}</span></td></tr>
      <tr><th>Rien de très efficace contre</th><td><span class="types">${hole.map(typeBadge).join("") || "aucun type : couverture complète !"}</span></td></tr></table>
      <p class="muted small">Calculé avec les attaques choisies ; sans attaque choisie, avec les types du Pokémon.</p></section>
    <section><h2>En défense</h2>
      <p>${danger.length ? `Types dangereux pour cette équipe (plus de Pokémon faibles que résistants) : <span class="types left">${danger.map(typeBadge).join("")}</span>` : "Aucun type ne domine cette équipe."}</p>
      <div class="scroll"><table class="grid-def"><thead><tr><th>Attaque</th>${r.map((x) => `<th><img class="pix" crossorigin="anonymous" src="${x.sprite}" alt="${esc(x.name)}" title="${esc(x.name)}" width="44" height="44"></th>`).join("")}</tr></thead>
      <tbody>${types.map((t) => `<tr><th>${typeBadge(t)}</th>${def.map((d) => `<td class="${cls(d[t])}">${d[t] === 1 ? "" : times(d[t])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      <p class="muted small">Dégâts reçus selon le type de l'attaque, sans tenir compte des talents.</p></section>`;
}

// ---------------------------------------------------------------- calculateur
// Natures : [nom, statistique augmentée, statistique diminuée] (1 Attaque … 5 Vitesse).
const NATURES = [["Hardi", 1, 1], ["Solo", 1, 2], ["Rigide", 1, 3], ["Mauvais", 1, 4], ["Brave", 1, 5],
  ["Assuré", 2, 1], ["Docile", 2, 2], ["Malin", 2, 3], ["Lâche", 2, 4], ["Relax", 2, 5],
  ["Modeste", 3, 1], ["Doux", 3, 2], ["Pudique", 3, 3], ["Foufou", 3, 4], ["Discret", 3, 5],
  ["Calme", 4, 1], ["Gentil", 4, 2], ["Prudent", 4, 3], ["Bizarre", 4, 4], ["Malpoli", 4, 5],
  ["Timide", 5, 1], ["Pressé", 5, 2], ["Jovial", 5, 3], ["Naïf", 5, 4], ["Sérieux", 5, 5]];
const SHORT = ["PV", "Atq", "Déf", "AtS", "DéS", "Vit"];
// Jeux dont les statistiques ou les dégâts suivent d'autres formules.
const OTHER_RULES = new Set(["lets-go-pikachu-lets-go-eevee", "legends-arceus", "legends-za", "mega-dimension"]);
const PHYSICAL_G3 = new Set(["normal", "fighting", "flying", "poison", "ground", "rock", "bug", "ghost", "steel"]);
const maxLevel = (v) => (v.custom ? 120 : 100);

export function statValues(base, level, iv, ev, nature) {
  const [, up, down] = NATURES[nature];
  return base.map((b, i) => {
    const core = Math.floor(((2 * b + iv[i] + Math.floor(ev[i] / 4)) * level) / 100);
    if (i === 0) return b === 1 ? 1 : core + level + 10; // Munja a toujours 1 PV
    const n = core + 5;
    if (up === down) return n;
    return i === up ? Math.floor((n * 110) / 100) : i === down ? Math.floor((n * 90) / 100) : n;
  });
}

// Multiplication en virgule fixe (1/4096), arrondie comme dans les jeux.
const mul = (d, m) => Math.floor((d * Math.round(m * 4096) + 2047) / 4096);
const stage = (stat, n) => Math.floor((stat * Math.max(2, 2 + n)) / Math.max(2, 2 - n));

// Les 16 dégâts possibles (hasard de 85 à 100 %).
export function damageRolls(o) {
  if (!o.eff || !o.power) return Array(16).fill(0);
  const atk = Math.max(1, mul(stage(o.atk, o.crit ? Math.max(0, o.atkStage) : o.atkStage), o.atkMod));
  const def = Math.max(1, mul(stage(o.def, o.crit ? Math.min(0, o.defStage) : o.defStage), o.defMod));
  let base = Math.floor(Math.floor((Math.floor((2 * o.level) / 5 + 2) * o.power * atk) / def) / 50) + 2;
  if (o.spread) base = mul(base, 0.75);
  base = mul(base, o.weather);
  if (o.crit) base = mul(base, o.critMod);
  return Array.from({ length: 16 }, (_, i) => {
    let d = Math.floor((base * (85 + i)) / 100);
    d = mul(d, o.stab); d = mul(d, o.eff);
    if (o.burn) d = mul(d, 0.5);
    if (o.screen && !o.crit) d = mul(d, 0.5);
    return Math.max(1, mul(d, o.final));
  });
}

export async function renderCalc() {
  document.title = "Calculateur · PkmnDEX";
  await ensureMoves();
  const versions = visibleVersions().filter((v) => v.gen >= 3 && !OTHER_RULES.has(movesVg(v)) && !["colosseum", "xd"].includes(v.key));
  if (!versions.includes(currentVersion())) setGame(versions.find((v) => v.custom).key);
  const blank = (s) => ({ s, f: 0, l: 50, n: 0, iv: Array(6).fill(31), ev: Array(6).fill(0), st: 0, it: "" });
  const st = { a: blank(25), d: blank(130), mv: 0, pow: null, crit: false, burn: false, screen: false, spread: false, w: "", ...store("pkmndex.calc", {}) };
  const save = () => keep("pkmndex.calc", st);
  app.innerHTML = `${backNav}<article class="sheet">
    <header class="page-head sticker"><p class="num">Outil</p><h1>Calculateur</h1>
      <p>Statistiques réelles d'un Pokémon selon son niveau, sa nature, ses IV et ses EV, et dégâts d'une attaque.</p>
      ${gameSelectHtml(versions)}</header>
    <div class="duel"><section id="calc-a"></section><section id="calc-d"></section></div>
    <section id="calc-move"></section><section id="calc-out" aria-live="polite"></section>
    <p class="muted small">Règles des jeux récents, qui sont aussi celles de la ROM Stinj. Avant la 6<sup>e</sup> génération, le résultat est approché.
      Les talents, le climat autre que soleil et pluie, et les effets spéciaux des attaques ne sont pas comptés.</p></article>`;
  let r = {};
  const num = (v, min, max) => Math.min(max, Math.max(min, Math.floor(+v) || 0));

  const side = async (k) => {
    const v = currentVersion(), m = st[k], box = $(`calc-${k}`), ok = (s) => inGame(s, v);
    if (!species(m.s) || !ok(species(m.s))) Object.assign(m, { s: DB.species.find(ok)[0], f: 0 });
    const p = await loadPokemon(m.s);
    if (m.f && !formsHere(p, v).some((f) => f.id === m.f)) m.f = 0;
    m.l = Math.min(m.l, maxLevel(v));
    r[k] = await resolve(m, v);
    if (k === "a") { const pool = await movePool(r.a, v); r.a.moves = [...pool.own, ...pool.before]; }
    const items = k === "a" ? [["", "Aucun"], ["band", "Bandeau Choix"], ["specs", "Lunettes Choix"], ["orb", "Orbe Vie"], ["belt", "Ceinture Pro"]]
      : [["", "Aucun"], ["vest", "Veste de Combat"], ["evio", "Évoluroc"]];
    box.innerHTML = `<h2>${k === "a" ? "Attaquant" : "Défenseur"}</h2>
      <div class="calc-head">${sprite(r[k], 80)}<div>
        ${pickInput(`calc-q${k}`, k === "a" ? "Pokémon attaquant" : "Pokémon défenseur", p.name)}
        ${formSelect(p, m, v, 'data-c="form"')}<p class="types left">${r[k].types.map(typeBadge).join("")}</p></div></div>
      <div class="fields">
        <label>Niveau <input type="number" data-c="l" min="1" max="${maxLevel(v)}" value="${m.l}" inputmode="numeric"></label>
        <label>Nature <select data-c="n">${NATURES.map(([n, u, d], i) => `<option value="${i}" ${i === m.n ? "selected" : ""}>${n}${u === d ? "" : ` (+${SHORT[u]} −${SHORT[d]})`}</option>`).join("")}</select></label>
        <label>Objet <select data-c="it">${items.map(([i, n]) => `<option value="${i}" ${i === m.it ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label>${k === "a" ? "Bonus d'attaque" : "Bonus de défense"} <select data-c="st">${Array.from({ length: 13 }, (_, i) => 6 - i).map((n) => `<option value="${n}" ${n === m.st ? "selected" : ""}>${n > 0 ? "+" : ""}${n}</option>`).join("")}</select></label>
      </div>
      <table class="calc-stats"><thead><tr><th></th><th>Base</th><th>IV</th><th>EV</th><th>Réel</th></tr></thead><tbody>${STAT_LABELS.map((l, i) => `<tr><th>${l}</th><td>${r[k].stats[i]}</td>
        <td><input type="number" data-c="iv" data-i="${i}" min="0" max="31" value="${m.iv[i]}" aria-label="IV ${l}" inputmode="numeric"></td>
        <td><input type="number" data-c="ev" data-i="${i}" min="0" max="252" step="4" value="${m.ev[i]}" aria-label="EV ${l}" inputmode="numeric"></td>
        <td class="real" data-real="${i}"></td></tr>`).join("")}</tbody></table>
      <p class="small muted" data-ev></p>`;
    const redo = async () => { await side(k); if (k === "a") moveBox(true); result(); };
    for (const el of box.querySelectorAll("[data-c]")) el.addEventListener(el.tagName === "SELECT" ? "change" : "input", async () => {
      const c = el.dataset.c;
      if (c === "form") m.f = +el.value;
      else if (c === "l") m.l = num(el.value, 1, maxLevel(v));
      else if (c === "iv") m.iv[+el.dataset.i] = num(el.value, 0, 31);
      else if (c === "ev") m.ev[+el.dataset.i] = num(el.value, 0, 252);
      else m[c] = c === "it" ? el.value : +el.value;
      if (c === "form") await redo();
      else result();
    });
    bindPick(`calc-q${k}`, { ok, pick: (s) => { Object.assign(m, { s: s[0], f: 0 }); redo(); } });
  };

  const moveBox = (fresh = false) => { // fresh : nouvel attaquant, on lui choisit sa meilleure attaque
    const v = currentVersion(), hits = (id) => MOVES[id] && MOVES[id][5] && MOVES[id][5] !== "status";
    const own = r.a.moves.filter(hits).sort(byMoveName);
    const others = Object.keys(MOVES).map(Number).filter((id) => hits(id) && !own.includes(id)).sort(byMoveName);
    if (!hits(st.mv) || (fresh && !own.includes(st.mv))) {
      st.mv = [...(own.length ? own : others)].sort((x, y) => (MOVES[y][2] || 0) * (r.a.types.includes(MOVES[y][1]) ? 1.5 : 1) - (MOVES[x][2] || 0) * (r.a.types.includes(MOVES[x][1]) ? 1.5 : 1))[0];
      st.pow = null;
    }
    const opt = (id) => `<option value="${id}" ${id === st.mv ? "selected" : ""}>${esc(MOVES[id][0])} (${esc(DB.types[MOVES[id][1]] || "?")}, ${MOVES[id][2] ?? "variable"})</option>`;
    const check = (k, label) => `<label class="check"><input type="checkbox" data-m="${k}" ${st[k] ? "checked" : ""}> ${label}</label>`;
    $("calc-move").innerHTML = `<h2>Attaque</h2><div class="fields">
      <label class="wide">Attaque <select data-m="mv">${own.length ? `<optgroup label="Attaques de ${esc(r.a.name)}">${own.map(opt).join("")}</optgroup>` : ""}<optgroup label="Autres attaques">${others.map(opt).join("")}</optgroup></select></label>
      <label>Puissance <input type="number" data-m="pow" min="0" max="500" value="${st.pow ?? MOVES[st.mv][2] ?? 0}" inputmode="numeric"></label>
      <label>Climat <select data-m="w">${[["", "Normal"], ["sun", "Soleil"], ["rain", "Pluie"]].map(([k, n]) => `<option value="${k}" ${k === st.w ? "selected" : ""}>${n}</option>`).join("")}</select></label></div>
      <div class="checks">${check("crit", "Coup critique")}${check("burn", "Attaquant brûlé")}${check("screen", "Protection / Mur Lumière")}${check("spread", "Touche plusieurs cibles")}</div>`;
    for (const el of $("calc-move").querySelectorAll("[data-m]")) el.addEventListener(el.type === "number" ? "input" : "change", () => {
      const k = el.dataset.m;
      if (k === "mv") { st.mv = +el.value; st.pow = null; moveBox(); }
      else if (k === "pow") st.pow = num(el.value, 0, 500);
      else st[k] = el.type === "checkbox" ? el.checked : el.value;
      result();
    });
  };

  const result = () => {
    save();
    const v = currentVersion(), real = {};
    for (const k of ["a", "d"]) {
      const m = st[k];
      real[k] = statValues(r[k].stats, m.l, m.iv, m.ev, m.n);
      for (const td of $(`calc-${k}`).querySelectorAll("[data-real]")) td.textContent = real[k][+td.dataset.real];
      const total = sum(m.ev);
      $(`calc-${k}`).querySelector("[data-ev]").textContent = `EV : ${total} / 510${total > 510 ? " (trop : le jeu n'en permet que 510)" : ""}`;
    }
    const [name, type, , , , cls] = MOVES[st.mv];
    const physical = v.gen === 3 ? PHYSICAL_G3.has(type) : cls === "physical";
    const chart = DB.typeCharts[v.gen] || DB.typeCharts[9];
    const eff = r.d.types.reduce((m, t) => m * (chart[type]?.[t] ?? 1), 1);
    const it = st.a.it, dit = st.d.it;
    const rolls = damageRolls({
      level: st.a.l, power: st.pow ?? MOVES[st.mv][2] ?? 0, atk: real.a[physical ? 1 : 3], def: real.d[physical ? 2 : 4],
      atkStage: st.a.st, defStage: st.d.st, atkMod: (physical && it === "band") || (!physical && it === "specs") ? 1.5 : 1,
      defMod: dit === "evio" || (dit === "vest" && !physical) ? 1.5 : 1, crit: st.crit, critMod: v.gen < 6 ? 2 : 1.5,
      weather: st.w === "sun" ? { fire: 1.5, water: 0.5 }[type] ?? 1 : st.w === "rain" ? { water: 1.5, fire: 0.5 }[type] ?? 1 : 1,
      stab: r.a.types.includes(type) ? 1.5 : 1, eff, burn: st.burn && physical, screen: st.screen, spread: st.spread,
      final: it === "orb" ? 5324 / 4096 : it === "belt" && eff > 1 ? 4915 / 4096 : 1,
    });
    const hp = real.d[0], min = rolls[0], max = rolls[15], ko = rolls.filter((d) => d >= hp).length;
    const pc = (d) => ((d / hp) * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
    const n = (x) => `${x} coup${x > 1 ? "s" : ""}`;
    const verdict = !max ? (eff ? "Indiquez la puissance de l'attaque." : `${esc(r.d.name)} est immunisé.`)
      : ko === 16 ? "Met K.O. en un coup, à tous les coups."
      : ko ? `Peut mettre K.O. en un coup (${Math.round((ko / 16) * 100)} % de chances si l'attaque touche).`
      : Math.ceil(hp / min) === Math.ceil(hp / max) ? `Met K.O. en ${n(Math.ceil(hp / min))}.` : `Met K.O. en ${Math.ceil(hp / max)} à ${n(Math.ceil(hp / min))}.`;
    $("calc-out").innerHTML = `<h2>Résultat</h2>
      <p><strong>${esc(name)}</strong> ${typeBadge(type)} (${DAMAGE_CLASS[physical ? "physical" : "special"].toLowerCase()}) de ${esc(r.a.name)} sur ${esc(r.d.name)} : efficacité ${times(eff)}.</p>
      <p class="dmg">${min} à ${max} PV <small>sur ${hp} (${pc(min)} à ${pc(max)} %)</small></p>
      <div class="hpbar" role="img" aria-label="PV restants"><span class="left" style="width:${Math.max(0, 100 - (max / hp) * 100)}%"></span><span class="maybe" style="width:${Math.max(0, Math.min(100, 100 - (min / hp) * 100) - Math.max(0, 100 - (max / hp) * 100))}%"></span></div>
      <p><strong>${verdict}</strong></p>`;
  };
  const all = async () => { await side("a"); await side("d"); moveBox(); result(); };
  bindPageGame(all);
  await all();
  window.scrollTo(0, 0);
}
