// Dessin des cartes de région en SVG, à partir de data/maps/<région>.json.
// Chaque lieu est une forme sur une grille : rectangle (r), cases (c), tracé (l) ou point (p).

const U = 24; // taille d'une case en pixels SVG
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

function bounds(nodes) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const add = (x, y, w = 1, h = 1) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); };
  for (const n of nodes) {
    if (n.r) add(...n.r);
    if (n.c) n.c.forEach(([x, y]) => add(x, y));
    if (n.l) n.l.forEach(([x, y]) => add(x, y));
    if (n.p) add(...n.p);
  }
  return { x0: x0 - 1, y0: y0 - 1, w: x1 - x0 + 2, h: y1 - y0 + 2 };
}

const S = (v) => +(v * U).toFixed(1);
const linePts = (l) => l.map(([x, y]) => `${S(x + 0.5)},${S(y + 0.5)}`).join(" ");

// Fond : la terre, dessinée sous chaque lieu qui n'est pas une route maritime.
function landShape(n) {
  if (n.t === "water") return "";
  if (n.r) { const [x, y, w, h] = n.r; return `<rect x="${S(x - 0.35)}" y="${S(y - 0.35)}" width="${S(w + 0.7)}" height="${S(h + 0.7)}" rx="${S(0.5)}"/>`; }
  if (n.c) return n.c.map(([x, y]) => `<rect x="${S(x - 0.08)}" y="${S(y - 0.08)}" width="${S(1.16)}" height="${S(1.16)}" rx="${S(0.25)}"/>`).join("");
  if (n.l) return `<polyline points="${linePts(n.l)}" fill="none" stroke-width="${S(1.5)}" stroke-linecap="round" stroke-linejoin="round"/>`;
  if (n.p) return `<circle cx="${S(n.p[0] + 0.5)}" cy="${S(n.p[1] + 0.5)}" r="${S(0.75)}"/>`;
  return "";
}

function nodeShape(n) {
  if (n.l) return `<polyline points="${linePts(n.l)}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
  if (n.r) {
    const [x, y, w, h] = n.r;
    const inset = n.t === "city" ? 0.12 : 0.28;
    return `<rect x="${S(x + inset)}" y="${S(y + inset)}" width="${S(w - 2 * inset)}" height="${S(h - 2 * inset)}" rx="${S(0.18)}"/>`;
  }
  if (n.c) {
    const inset = n.t === "city" ? 0.18 : n.t === "zone" ? 0.05 : 0.3;
    return n.c.map(([x, y]) => `<rect x="${S(x + inset)}" y="${S(y + inset)}" width="${S(1 - 2 * inset)}" height="${S(1 - 2 * inset)}" rx="${S(0.12)}"/>`).join("");
  }
  if (n.p) return `<circle cx="${S(n.p[0] + 0.5)}" cy="${S(n.p[1] + 0.5)}" r="${S(0.3)}"/>`;
  return "";
}

function center(n) {
  if (n.p) return [n.p[0] + 0.5, n.p[1] + 0.5];
  if (n.r) return [n.r[0] + n.r[2] / 2, n.r[1] + n.r[3] / 2];
  const pts = n.c ? n.c.map(([x, y]) => [x + 0.5, y + 0.5]) : n.l.map(([x, y]) => [x + 0.5, y + 0.5]);
  if (n.l && n.l.length === 3) return pts[1];
  return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
}

// panel : {name, nodes}; names : clé -> [id, nom]; found : Set de clés à allumer.
export function panelSvg(panel, names, found) {
  const b = bounds(panel.nodes);
  const shapes = [], labels = [];
  for (const n of panel.nodes) {
    const info = names.get(n.k);
    if (!info) continue;
    const [id, name] = info;
    const on = found.has(n.k);
    shapes.push(`<g class="node n-${n.t}${on ? " on" : ""}" data-loc="${id}" data-name="${esc(name)}" tabindex="${on ? 0 : -1}"><title>${esc(name)}</title>${nodeShape(n)}</g>`);
    if (n.t === "city" || on) {
      const [cx, cy] = center(n);
      const dy = n.t === "city" ? (n.r ? n.r[3] / 2 : 0.6) + 0.45 : 0.85;
      labels.push(`<text x="${S(cx)}" y="${S(cy + dy)}" class="${on ? "lbl on" : "lbl"}">${esc(name)}</text>`);
    }
  }
  const land = panel.nodes.map(landShape).join("");
  // Taille du texte proportionnelle à la carte, pour rester lisible une fois réduite.
  const fs = Math.max(11, (Math.max(b.w, b.h * 0.8) * U) / 60);
  return `<figure class="region-map">
    <figcaption>${esc(panel.name)}${panel.approx ? ' <span class="muted small">· positions approximatives</span>' : ""}</figcaption>
    <svg style="--fs:${fs.toFixed(1)}px" viewBox="${S(b.x0)} ${S(b.y0)} ${S(b.w)} ${S(b.h)}" role="img" aria-label="Carte : ${esc(panel.name)}">
      <rect class="sea" x="${S(b.x0)}" y="${S(b.y0)}" width="${S(b.w)}" height="${S(b.h)}" rx="10"/>
      <g class="land">${land}</g>
      <g class="nodes">${shapes.join("")}</g>
      <g class="labels">${labels.join("")}</g>
    </svg>
  </figure>`;
}
