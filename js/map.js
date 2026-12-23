// Cartes de région : l'image de la carte du jeu (hébergée par Poképédia) avec,
// par-dessus, les lieux où le Pokémon se trouve. Les positions sont en pixels de
// l'image (voir scripts/build_maps.py).

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function shape(n, pad) {
  if (n.l) return `<polyline points="${n.l.map((p) => p.join(",")).join(" ")}"/>`;
  if (n.c) return n.c.map(([x0, y0, x1, y1]) => `<rect x="${x0}" y="${y0}" width="${x1 - x0}" height="${y1 - y0}" rx="${pad}"/>`).join("");
  if (n.b) {
    const [x0, y0, x1, y1] = n.b;
    return `<rect x="${x0 - pad}" y="${y0 - pad}" width="${x1 - x0 + 2 * pad}" height="${y1 - y0 + 2 * pad}" rx="${pad * 1.5}"/>`;
  }
  return "";
}

// map : {img, nodes}; names : clé -> [id, nom]; found : Set des clés à mettre en avant.
export function mapSvg(title, map, names, found) {
  const { img } = map;
  const u = Math.max(...(img.vb ? img.vb.slice(2) : [img.w, img.h])) / 100; // unité relative à la taille de l'image
  const hits = [], marks = [], labels = [];
  for (const n of map.nodes) {
    const info = names.get(n.k);
    if (!info) continue;
    const [id, name] = info;
    const on = found.has(n.k);
    const [x, y] = n.p;
    // Zone cliquable (invisible) pour tous les lieux, afin d'afficher leur nom.
    hits.push(`<circle class="hit" cx="${x}" cy="${y}" r="${(u * 1.6).toFixed(1)}" data-loc="${id}" data-name="${esc(name)}"><title>${esc(name)}</title></circle>`);
    if (!on) continue;
    marks.push(`<g class="mark" data-loc="${id}" data-name="${esc(name)}" tabindex="0"><title>${esc(name)}</title>
      <g class="area" style="stroke-width:${(u * 0.9).toFixed(1)}px">${shape(n, u * 0.4)}</g>
      <circle class="pin" cx="${x}" cy="${y}" r="${(u * 1.1).toFixed(1)}" style="stroke-width:${(u * 0.35).toFixed(1)}px"/></g>`);
    labels.push({ x, y, name });
  }
  // Étiquettes : on essaie au-dessus, au-dessous, à droite puis à gauche du repère, et on
  // n'affiche pas celles qui chevaucheraient une autre (le nom reste visible au toucher).
  const fs = u * 2.6, placed = [], texts = [];
  const free = (r) => r[0] >= 0 && r[2] <= (img.vb ? img.vb[0] + img.vb[2] : img.w) && r[1] >= 0 &&
    placed.every((q) => r[2] < q[0] || r[0] > q[2] || r[3] < q[1] || r[1] > q[3]);
  for (const { x, y } of labels) placed.push([x - u * 1.2, y - u * 1.2, x + u * 1.2, y + u * 1.2]); // les repères
  for (const { x, y, name } of labels) {
    const w = name.length * fs * 0.56, h = fs;
    const tries = [
      [x - w / 2, y - u * 1.6 - h, "middle", x, y - u * 1.8],
      [x - w / 2, y + u * 1.6, "middle", x, y + u * 1.6 + h * 0.85],
      [x + u * 1.6, y - h / 2, "start", x + u * 1.6, y + h * 0.35],
      [x - u * 1.6 - w, y - h / 2, "end", x - u * 1.6, y + h * 0.35],
    ];
    for (const [rx, ry, anchor, tx, ty] of tries) {
      const r = [rx, ry, rx + w, ry + h];
      if (!free(r)) continue;
      placed.push(r);
      texts.push(`<text x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" text-anchor="${anchor}" style="font-size:${fs.toFixed(1)}px;stroke-width:${(u * 0.7).toFixed(1)}px">${esc(name)}</text>`);
      break;
    }
  }
  const [, , vw, vh] = img.vb || [0, 0, img.w, img.h];
  // Les cartes hautes (Galar) ne doivent pas dépasser l'écran : on limite la largeur.
  const fit = `width:min(100%, calc(78vh * ${(vw / vh).toFixed(3)}))`;
  return `<figure class="region-map">
    <figcaption>${esc(title)}</figcaption>
    <svg viewBox="${(img.vb || [0, 0, img.w, img.h]).join(" ")}" style="${fit}" role="img" aria-label="Carte : ${esc(title)}">
      <image href="${img.src}" x="0" y="0" width="${img.w}" height="${img.ih || img.h}" preserveAspectRatio="none" ${img.pixel ? 'style="image-rendering:pixelated"' : ""}/>
      <g class="hits">${hits.join("")}</g>
      <g class="marks">${marks.join("")}</g>
      <g class="labels">${texts.join("")}</g>
    </svg>
    <span class="credit">Carte : ${esc(img.credit)}${img.local ? "" : `, via <a href="https://www.pokepedia.fr/" target="_blank" rel="noopener">Poképédia</a>`}</span>
  </figure>`;
}
