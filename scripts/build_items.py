#!/usr/bin/env python3
"""Objets des jeux officiels : prix, lieux, effet et description, jeu par jeu.

    python3 scripts/build_items.py /chemin/vers/api-data [dossier de cache]

À lancer après build_data.py (lieux, attaques et espèces servent à poser les liens), et avant
build_rom_items.py. Sources :
- Poképédia (https://www.pokepedia.fr, CC BY-NC-SA 3.0) : tableau « Prix et rangement », lieux et effet
  de chaque page d'objet, plus les pages CT, CS et DT. Chaque fiche renvoie à la page d'origine ;
- PokeAPI : descriptions du jeu, catégories, images, objets tenus par les Pokémon sauvages.
Les lieux qui manquent à Poképédia sont écrits à la main dans scripts/objets_lieux.txt.
Les pages sont lues par l'API de Poképédia et gardées dans le dossier de cache
(/tmp/pokepedia par défaut) ; le supprimer pour les relire.

Sorties :
- data/items/index.json : {cats, vgs, items: [[clé, nom, nom anglais, catégorie, image, paquet, résumé, attaques?]]} ;
- data/items/jeu-<groupe>.json : {clé: [achat, vente, lieu en bref]} pour la liste d'un jeu ;
- data/items/p<n>.json : fiches détaillées, réparties en paquets.
"""
import html
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
OUT = DATA / "items"
WIKI = "https://www.pokepedia.fr"
PACKS = 40
EXTRA = Path(__file__).resolve().parent / "objets_lieux.txt"

# ---------------------------------------------------------------- jeux
# Groupes de versions, dans l'ordre de sortie.
VGS = ["red-blue", "yellow", "gold-silver", "crystal", "ruby-sapphire", "firered-leafgreen", "emerald", "colosseum", "xd",
       "diamond-pearl", "platinum", "heartgold-soulsilver", "black-white", "black-2-white-2", "x-y",
       "omega-ruby-alpha-sapphire", "sun-moon", "ultra-sun-ultra-moon", "lets-go-pikachu-lets-go-eevee", "sword-shield",
       "brilliant-diamond-shining-pearl", "legends-arceus", "scarlet-violet", "legends-za"]
GENS = {1: VGS[0:2], 2: VGS[2:4], 3: VGS[4:9], 4: VGS[9:12], 5: VGS[12:14], 6: VGS[14:16], 7: VGS[16:19], 8: VGS[19:22], 9: VGS[22:24]}
GEN_OF = {vg: g for g, vgs in GENS.items() for vg in vgs}
ORDINALS = ["première", "deuxième", "troisième", "quatrième", "cinquième", "sixième", "septième", "huitième", "neuvième"]
REGIONS = {"red-blue": ["kanto"], "yellow": ["kanto"], "gold-silver": ["johto", "kanto"], "crystal": ["johto", "kanto"],
           "ruby-sapphire": ["hoenn"], "emerald": ["hoenn"], "omega-ruby-alpha-sapphire": ["hoenn"], "colosseum": ["orre"], "xd": ["orre"],
           "firered-leafgreen": ["kanto"], "diamond-pearl": ["sinnoh"], "platinum": ["sinnoh"], "brilliant-diamond-shining-pearl": ["sinnoh"],
           "heartgold-soulsilver": ["johto", "kanto"], "black-white": ["unova"], "black-2-white-2": ["unova"], "x-y": ["kalos"],
           "sun-moon": ["alola"], "ultra-sun-ultra-moon": ["alola"], "lets-go-pikachu-lets-go-eevee": ["kanto"],
           "sword-shield": ["galar"], "legends-arceus": ["hisui"], "scarlet-violet": ["paldea"], "legends-za": ["kalos"]}
# Abréviations de Poképédia : code -> (groupes de versions, nom affiché). Une version seule garde son nom.
_rb, _y, _gs, _c, _rs, _frlg, _e, _colo, _xd, _dp, _pt, _hgss, _bw, _b2w2, _xy, _oras, _sm, _usum, _lgpe, _swsh, _bdsp, _pla, _sv, _za = VGS
CODES = {
    "rb": ([_rb], "Rouge et Bleu"), "rv": ([_rb], "Rouge et Vert"), "rbj": ([_rb, _y], "Rouge, Bleu et Jaune"), "j": ([_y], "Jaune"),
    "r": ([_rb], "Rouge"), "b": ([_rb], "Bleu"), "v": ([_rb], "Vert"),
    "oa": ([_gs], "Or et Argent"), "oac": ([_gs, _c], "Or, Argent et Cristal"), "c": ([_c], "Cristal"), "o": ([_gs], "Or"), "a": ([_gs], "Argent"),
    "rs": ([_rs], "Rubis et Saphir"), "rse": ([_rs, _e], "Rubis, Saphir et Émeraude"), "e": ([_e], "Émeraude"), "ru": ([_rs], "Rubis"), "s": ([_rs], "Saphir"),
    "rfvf": ([_frlg], "Rouge Feu et Vert Feuille"), "rf": ([_frlg], "Rouge Feu"), "vf": ([_frlg], "Vert Feuille"),
    "colo": ([_colo], "Colosseum"), "xd": ([_xd], "XD"),
    "dp": ([_dp], "Diamant et Perle"), "dpp": ([_dp, _pt], "Diamant, Perle et Platine"), "pt": ([_pt], "Platine"), "d": ([_dp], "Diamant"), "p": ([_dp], "Perle"),
    "hgss": ([_hgss], "HeartGold et SoulSilver"), "hg": ([_hgss], "HeartGold"), "ss": ([_hgss], "SoulSilver"),
    "nb": ([_bw], "Noir et Blanc"), "no": ([_bw], "Noir"), "bl": ([_bw], "Blanc"), "n": ([_bw], "Noir"),
    "n2b2": ([_b2w2], "Noir 2 et Blanc 2"), "nb2": ([_b2w2], "Noir 2 et Blanc 2"), "no2": ([_b2w2], "Noir 2"), "bl2": ([_b2w2], "Blanc 2"), "n2": ([_b2w2], "Noir 2"), "b2": ([_b2w2], "Blanc 2"),
    "xy": ([_xy], "X et Y"), "x": ([_xy], "X"), "y": ([_xy], "Y"),
    "rosa": ([_oras], "Rubis Oméga et Saphir Alpha"), "ruo": ([_oras], "Rubis Oméga"), "ro": ([_oras], "Rubis Oméga"), "saa": ([_oras], "Saphir Alpha"), "sa": ([_oras], "Saphir Alpha"),
    "sl": ([_sm], "Soleil et Lune"), "so": ([_sm], "Soleil"), "lu": ([_sm], "Lune"),
    "usul": ([_usum], "Ultra-Soleil et Ultra-Lune"), "us": ([_usum], "Ultra-Soleil"), "ul": ([_usum], "Ultra-Lune"),
    "lgpe": ([_lgpe], "Let's Go, Pikachu et Let's Go, Évoli"), "lgp": ([_lgpe], "Let's Go, Pikachu"), "lge": ([_lgpe], "Let's Go, Évoli"),
    "eb": ([_swsh], "Épée et Bouclier"), "ep": ([_swsh], "Épée"), "bo": ([_swsh], "Bouclier"),
    "deps": ([_bdsp], "Diamant Étincelant et Perle Scintillante"), "de": ([_bdsp], "Diamant Étincelant"), "ps": ([_bdsp], "Perle Scintillante"),
    "lpa": ([_pla], "Légendes : Arceus"), "ev": ([_sv], "Écarlate et Violet"), "ec": ([_sv], "Écarlate"), "vi": ([_sv], "Violet"),
    "lpza": ([_za], "Légendes : Z-A"), "legendes pokemon : z-a": ([_za], "Légendes : Z-A"),
}


def plain(s):
    return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower().strip()


def code(c):
    return CODES.get(plain(c.split("|")[0]))


def is_single(c):
    """Code d'une seule version d'un groupe (« X », « Écarlate »)."""
    e = code(c)
    return bool(e) and " et " not in e[1] and plain(c) not in {"j", "c", "e", "pt", "colo", "xd", "lpa", "lpza"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- lecture de Poképédia
def api(**params):
    data = urllib.parse.urlencode({"format": "json", "action": "query", **params}).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request(WIKI + "/api.php", data=data, headers={"User-Agent": "Mozilla/5.0"})
            return json.load(urllib.request.urlopen(req, timeout=90))
        except OSError as e:
            err = e
            time.sleep(3 * (attempt + 1))
    raise err


def fetch(titles):
    out = {}
    def one(chunk):
        d = api(prop="revisions", rvprop="content", titles="|".join(chunk))
        return {p["title"]: p["revisions"][0]["*"] for p in d["query"]["pages"].values() if "revisions" in p}
    with ThreadPoolExecutor(3) as pool:
        for r in pool.map(one, [titles[i:i + 50] for i in range(0, len(titles), 50)]):
            out.update(r)
    return out


def wiki_pages(cache):
    cache.mkdir(parents=True, exist_ok=True)
    f_items, f_ct = cache / "pages.json", cache / "ct.json"
    if not f_items.exists():
        titles = set()
        for model in ("Modèle:Infobox Objet", "Modèle:Infobox Baie"):
            cont = {}
            while cont is not None:
                d = api(list="embeddedin", eititle=model, eilimit=500, einamespace=0, **cont)
                titles |= {p["title"] for p in d["query"]["embeddedin"]}
                cont = d.get("continue")
        dump(f_items, fetch(sorted(titles)))
    if not f_ct.exists():
        dump(f_ct, fetch([f"CT{i:03d}" for i in range(240)] + [f"CS{i:02d}" for i in range(1, 9)] + [f"DT{i:02d}" for i in range(100)]))
    pages, f_missions = load(f_items), cache / "missions.json"
    if not f_missions.exists():
        # {{Mission|P009|LPZA}} : titre de la mission, développé par Poképédia.
        raw = sorted({m for w in pages.values() if in_scope("", w) for m in re.findall(r"\{\{\s*mission\s*\|[^{}]*\}\}", w, re.I)})
        out = {}
        for i in range(0, len(raw), 100):
            text = api(action="expandtemplates", prop="wikitext", text="\n".join(raw[i:i + 100]))["expandtemplates"]["wikitext"]
            for k, v in zip(raw[i:i + 100], text.split("\n"), strict=True):
                out[k] = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", v)
        dump(f_missions, out)
    MISSIONS.update({re.sub(r"\s", "", k).lower(): v for k, v in load(f_missions).items()})
    return pages, load(f_ct)


# ---------------------------------------------------------------- liens internes
class Links:
    def __init__(self):
        index = load(DATA / "index.json")
        locs = load(DATA / "locations.json")
        self.species = {s[1]: s[0] for s in index["species"]}
        self.moves = {m[0]: int(i) for i, m in load(DATA / "moves.json").items()}
        self.items = {}  # titre de page -> clé (rempli par main)
        self.places = defaultdict(dict)
        for lid, loc in locs["locations"].items():
            if loc[1]:
                self.places[loc[1]].setdefault(plain(loc[0]), int(lid))

    def of(self, target, vgs):
        target = target.split("#")[0].strip().replace("_", " ")
        target = target[:1].upper() + target[1:]
        if target in self.items:
            return f"#/objet/{self.items[target]}"
        name = re.sub(r"\s*\([^)]*\)$", "", target)
        if name in self.species:
            return f"#/pokemon/{self.species[name]}"
        for region in dict.fromkeys(r for vg in vgs for r in REGIONS[vg]):
            # « Route 2 (Kanto) » ne doit pas mener à la Route 2 d'une autre région.
            paren = re.search(r"\((Kanto|Johto|Hoenn|Sinnoh|Unys|Kalos|Alola|Galar)\)", target)
            if paren and {"Unys": "unova"}.get(paren[1], paren[1].lower()) != region:
                continue
            if plain(name) in self.places[region]:
                return f"#/lieu/{self.places[region][plain(name)]}"
        if name in self.moves:
            return f"#/attaque/{self.moves[name]}"
        return None


LINKS = None
MISSIONS = {}


# ---------------------------------------------------------------- wikitexte -> HTML simple
TPL = re.compile(r"\{\{([^{}]*)\}\}")


def template(body):
    parts = [p.strip() for p in re.split(r"\|(?![^\[]*\]\])", body)]  # pas les « | » d'un lien
    name, args = plain(parts[0]), [p for p in parts[1:] if not re.match(r"^\w+\s*=", p)]
    if name == "p":
        return " ₽"
    if name in ("jeu", "abreviation", "serie"):
        e = code(args[0]) if args else None
        return e[1] if e else (args[0] if args else "")
    if name == "sup" and args:
        e = code(args[0])
        return f"\x01{e[1] if e else args[0]}\x02"
    if name in ("infobulle", "tt") and len(args) > 1:
        return f"\x01{args[1]}\x02" if args[0] in ("*", "") else f"{args[0]} ({args[1]})"
    if name in ("etoile", "etoiles"):
        return f"{args[0]}★" if args and args[0].isdigit() else "★"
    if name == "pcap":
        return args[0] if args else ""
    if name == "mission":
        return MISSIONS.get(re.sub(r"\s", "", "{{" + body + "}}").lower(), "mission")
    if name == "objet" and args:
        return f"[[{args[0]}]]"
    if name in ("ps", "da") and args:
        return args[0]
    if name == "tableaupokemonsauvage" and len(args) > 3:
        return f"\n* [[{args[1]}]] : niv. {args[2]}, {args[3]} %\n"
    if name == "!":
        return "|"
    if name == "?":
        return "?"
    return ""


def strip_blocks(w):
    w = re.sub(r"<!--.*?-->", "", w, flags=re.S)
    w = re.sub(r"<ref[^>/]*/>|<ref.*?</ref>|<gallery.*?</gallery>|<math>.*?</math>", "", w, flags=re.S | re.I)
    w = re.sub(r"\[\[(?:Fichier|File|Image)\s*:(?:[^\[\]]|\[\[[^\[\]]*\]\])*\]\]", "", w, flags=re.I)
    w = re.sub(r"\[\[(?:Catégorie|Category|[a-z]{2,3})\s*:[^\]]*\]\]", "", w)
    prev = None
    while prev != w:
        prev, w = w, TPL.sub(lambda m: template(m[1]), w)
    return w


def inline(s, vgs):
    """Une ligne de wikitexte (modèles déjà développés) -> HTML sûr."""
    s = re.sub(r"<br\s*/?>", " · ", s, flags=re.I)
    ordinal = []
    s = re.sub(r"<sup>(.*?)</sup>", lambda m: (ordinal.append(m[1]) or f"\x03{len(ordinal) - 1}\x04"), s, flags=re.I | re.S)
    s = html.unescape(re.sub(r"</?[A-Za-zÀ-ÿ][^>]*>", "", s)).replace("\xa0", " ")
    s = re.sub(r"'{2,5}", "", s)
    out, pos = [], 0
    for m in re.finditer(r"\[\[([^\[\]|]+)(?:\|([^\[\]]*))?\]\]", s):
        out.append(html.escape(s[pos:m.start()], quote=False))
        text = html.escape((m[2] if m[2] is not None else m[1]).strip(), quote=False)
        href = LINKS.of(m[1], vgs)
        out.append(f'<a href="{href}">{text}</a>' if href else text)
        pos = m.end()
    out.append(html.escape(s[pos:], quote=False))
    s = "".join(out)
    s = re.sub(r"\[https?://\S+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\x03(\d+)\x04", lambda m: f"<sup>{html.escape(ordinal[int(m[1])], quote=False)}</sup>", s)
    s = re.sub(r"\s*\x01\s*\(?(.*?)\)?\s*\x02", r' <span class="only">\1</span>', s)
    s = re.sub(r"(\d) {2,}₽", r"\1 ₽", re.sub(r"\s+", " ", s))
    s = re.sub(r"(?: · )+", " · ", s)
    return s.strip(" ·;")


def table_rows(block, vgs):
    """Tableau wiki -> une ligne de texte par rangée, cellules vides ou décoratives retirées."""
    rows, cur, head = [], None, []
    for line in block.split("\n")[1:]:
        line = line.strip()
        if line.startswith("|}"):
            break
        if line.startswith("|+"):
            continue
        if line.startswith("|-"):
            cur = None
        elif line[:1] in "|!" and line:
            if cur is None:
                cur = []
                rows.append(cur)
            sep = r"\|\||!!" if line[0] == "!" else r"\|\|"
            for cell in re.split(sep, line[1:]):
                attrs, text = "", cell
                m = re.match(r"^((?:\s*[\w-]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s|]+))+)\s*\|(?!\|)(.*)$", cell, re.S)
                if m:
                    attrs, text = m[1], m[2]
                span = lambda k: int((re.search(k + r"\s*=\s*[\"']?(\d+)", attrs) or [0, 1])[1])
                cur.append([line[0], text, span("rowspan"), span("colspan")])
        elif cur:
            cur[-1][1] += " \x05 " + line  # suite d'une cellule sur plusieurs lignes
    out, carry = [], {}
    for row in rows:
        cells, col, it = [], 0, iter(row)
        while True:
            if carry.get(col, (0,))[0] > 0:
                n, text, kind = carry[col]
                carry[col] = (n - 1, text, kind)
                cells.append((kind, text)); col += 1
                continue
            c = next(it, None)
            if c is None:
                if any(k > col and v[0] > 0 for k, v in carry.items()):
                    col += 1
                    continue
                break
            text = " · ".join(filter(None, (inline(re.sub(r"^[*:#]+\s*", "", x.strip()), vgs) for x in c[1].split("\x05"))))
            for i in range(c[3]):
                if c[2] > 1:
                    carry[col] = (c[2] - 1, text if i == 0 else "", c[0])
                col += 1
            cells.append((c[0], text))
        if cells and all(k == "!" for k, _ in cells):
            continue
        texts = list(dict.fromkeys(t for _, t in cells if t and t not in ("-", "—", "–")))
        if texts:
            first = texts[0]
            out.append(f"<strong>{first}</strong>" + (f" : {' · '.join(texts[1:])}" if len(texts) > 1 else ""))
    return out


def blocks(w, vgs):
    """Texte d'une partie -> liste HTML de paragraphes et de puces."""
    out, lines, i = [], w.split("\n"), 0
    def item(text):
        if not text or len(re.sub(r"<[^>]+>|\W", "", text)) < 3:
            return
        if out and out[-1].startswith("<ul"):
            out[-1] = out[-1][:-5] + f"<li>{text}</li></ul>"
        else:
            out.append(f"<ul><li>{text}</li></ul>")
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("{|"):
            depth, j = 0, i
            while j < len(lines):
                depth += lines[j].strip().startswith("{|") - lines[j].strip().startswith("|}")
                if depth <= 0:
                    break
                j += 1
            for r in table_rows("\n".join(lines[i:j + 1]), vgs):
                item(r)
            i = j + 1
            continue
        if re.match(r"^[*#:]", line):
            item(inline(re.sub(r"^(?:[*#:;]+\s*)+", "", line), vgs))
        elif line and not line.startswith(("|", "!", "----", "__")):
            t = inline(line.lstrip(";"), vgs)
            if len(re.sub(r"<[^>]+>|\W", "", t)) >= 3:
                out.append(f"<p>{t}</p>")
        i += 1
    # Une phrase d'introduction (« Certains Pokémon en tiennent : ») sans suite n'apprend rien.
    keep = []
    for k, b in enumerate(out):
        if b.startswith("<p>") and b.endswith(" :</p>") and not (k + 1 < len(out) and out[k + 1].startswith("<ul")):
            continue
        keep.append(b)
    return "".join(keep)


# ---------------------------------------------------------------- parties d'une page
def section(w, names):
    m = re.search(rf"^==\s*(?:{names})\s*==\s*$(.*?)(?=^==[^=]|\Z)", w, re.S | re.M | re.I)
    return m[1] if m else ""


JEU = re.compile(r"\{\{\s*(?:jeu|abréviation|série)\s*\|\s*([^{}|]+?)\s*(?:\|[^{}]*)?\}\}", re.I)
SPINOFF = re.compile(r"donjon|ranger|masters|jeux secondaires|stadium|\bgo\b|conquest|conquête|dash|radar pok|battle revolution|champions|manga|anim", re.I)


def heading_games(title):
    """Titre de partie -> (groupes de versions, versions seules) ; None s'il ne parle pas d'un jeu ; [] pour un jeu écarté."""
    raw = JEU.findall(title)
    if raw:
        found = [c for c in raw if code(c)]
        if not found:
            return [], []
        vgs = [vg for c in found for vg in code(c)[0]]
        text = JEU.sub("§", title)
        if len(found) == 2 and re.search(r"§\s*(?:à|jusqu'à)\s*§", text):
            a, b = min(map(VGS.index, vgs)), max(map(VGS.index, vgs))
            vgs = VGS[a:b + 1]
        elif len(found) == 1 and re.search(r"(?:à partir de|depuis)\s*§", text, re.I):
            vgs = VGS[min(map(VGS.index, vgs)):]
        solo = [code(c)[1] for c in found if is_single(c)]
        # « X et Y » désigne tout le groupe : pas de mention à ajouter.
        return list(dict.fromkeys(vgs)), solo if len(solo) == 1 and len(found) == 1 else []
    low = plain(title)
    gens = [i + 1 for i, o in enumerate(ORDINALS) if re.search(rf"\b{plain(o)}\b", low)]
    if gens:
        if len(gens) == 2 and re.search(r"\bde la\b.*\ba la\b", low):
            gens = list(range(gens[0], gens[1] + 1))
        elif len(gens) == 1 and "a partir" in low:
            gens = list(range(gens[0], 10))
        return [vg for g in gens for vg in GENS[g]], []
    if SPINOFF.search(title) and "pokéwalker" not in title.lower():
        return [], []
    return None


def by_game(text, default):
    """Découpe une partie selon ses titres : [(groupes, versions seules, sous-titre, wikitexte)]."""
    parts, stack, buf = [], [(2, default, [], "")], []
    def flush():
        body = "\n".join(buf).strip()
        if body:
            _, vgs, solo, sub = stack[-1]
            parts.append((vgs, solo, sub, body))
        buf.clear()
    for line in text.split("\n"):
        h = re.match(r"^(=+)\s*(.*?)\s*\1\s*$", line)
        d = re.match(r"^;\s*(.*)$", line) if not h else None
        if h or (d and JEU.search(d[1])):
            flush()
            level = len(h[1]) if h else 9
            title = h[2] if h else d[1].split("{{")[0] + d[1][len(d[1].split("{{")[0]):]
            while stack[-1][0] >= level:
                stack.pop()
            _, vgs, solo, sub = stack[-1]
            g = heading_games(title)
            stack.append((level, vgs, solo, re.sub(r"'{2,}|\[\[(?:[^|\]]*\|)?|\]\]", "", strip_blocks(title)).strip()) if g is None else (level, g[0], g[1], ""))
            continue
        buf.append(line)
    flush()
    return parts


NAME_VGS = {e[1]: e[0] for e in CODES.values()}


def own_game(h, vg):
    """Retire les lignes marquées pour un autre jeu et les mentions qui désignent tout le jeu affiché."""
    def li(m):
        spans = re.findall(r'<span class="only">([^<]*)</span>', m[1])
        if len(spans) == 1 and spans[0] in NAME_VGS and vg not in NAME_VGS[spans[0]] and re.search(r"</span>[\s.]*$", m[1]):
            return ""
        return m[0]
    h = re.sub(r"<li>(.*?)</li>", li, h).replace("<ul></ul>", "")
    pair = {e[1] for c, e in CODES.items() if vg in e[0] and not is_single(c)}
    return re.sub(r' ?<span class="only">([^<]*)</span>', lambda m: "" if m[1] in pair else m[0], h)


def split_games(text, default, known):
    """Partie par jeu -> {groupe: HTML}. Les groupes hors de `known` sont ignorés."""
    out = defaultdict(list)
    for vgs, solo, sub, body in by_game(text, default):
        vgs = [v for v in vgs if v in known]
        if not vgs:
            continue
        clean = strip_blocks(body)
        for vg in vgs:
            h = own_game(blocks(clean, [vg]), vg)
            if h:
                label = " · ".join(filter(None, [f"{solo[0]} uniquement" if solo else "", sub]))
                out[vg].append((f"<h4>{html.escape(label, quote=False)}</h4>" if label else "") + h)
    return {vg: "".join(v) for vg, v in out.items()}


# ---------------------------------------------------------------- prix
def price(s):
    more = "{{tt" in s and "If the player" in s  # Légendes Arceus : le prix monte à chaque achat
    s = re.sub(r"\{\{tt.*", " P", s, flags=re.S) if more else strip_blocks(s).replace("}}", "")
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", html.unescape(re.sub(r"\x01.*?\x02", "", s))).strip().split("|")[0].strip()
    s = re.sub(r"\(\s*indisponible\s*\)", "", s).strip()
    if s.startswith("Varies"):
        return "Aux enchères"
    if not re.search(r"\d|[Vv]ariable|[Aa]chat", s):
        return ""
    s = re.sub(r"(\d)\s*(?:P|₽)(?![\w])", r"\1 ₽", s) + (", puis de plus en plus cher" if more else "")
    s = re.sub(r"(\d)([^\W\d_])", r"\1 \2", s)
    s = re.sub(r"\b[Jj]eton", "Jeton", re.sub(r"\bPco\b", "PCo", s)).replace("PokéCoupons", "Pokécoupons")
    s = re.sub(r"tesson(s?) (\w)(\w+)", lambda m: f"Tesson{m[1]} {m[2].upper()}{m[3]}", s)
    return re.sub(r"(?<=\d)(?=(\d{3})+(?!\d))", " ", re.sub(r"(?<=\d) (?=\d{3}\b)", "", s))


def price_table(w):
    m = re.search(r"Tableau Objet\|donnees\|(.*?)\n\}\}", w, re.S)
    rows, gone = {}, set()
    for line in (m[1].strip().split("\n") if m else []):
        cells = [c.strip() for c in re.split(r"\s+/\s+|\s/\s*$", line.strip())]
        game, _, state = cells[0].partition(",")
        e = CODES.get(plain(game))
        if not e:
            continue
        for vg in e[0]:
            if "indisponible" in state:
                gone.add(vg)
            else:
                rows[vg] = [price(cells[2]) if len(cells) > 2 else "", price(cells[3]) if len(cells) > 3 else ""]
    return rows, gone


# ---------------------------------------------------------------- PokeAPI
CATS = [["cs", "CS"], ["soin", "Soins"], ["ball", "Poké Balls"], ["ct", "CT et DT"], ["evo", "Évolution"], ["tenu", "Objets tenus"], ["combat", "Combat"],
        ["stats", "Entraînement"], ["baie", "Baies et Noigrumes"], ["mega", "Méga-Gemmes et Cristaux Z"], ["tresor", "À vendre"], ["fossile", "Fossiles"],
        ["cuisine", "Cuisine et ingrédients"], ["craft", "Fabrication"], ["cle", "Objets rares"], ["divers", "Divers"]]
CAT_OF = {
    **dict.fromkeys(["healing", "status-cures", "revival", "pp-recovery"], "soin"),
    **dict.fromkeys(["standard-balls", "special-balls", "apricorn-balls"], "ball"),
    **dict.fromkeys(["held-items", "choice", "effort-training", "bad-held-items", "training", "plates", "species-specific", "type-enhancement", "scarves", "jewels", "memories"], "tenu"),
    "evolution": "evo", **dict.fromkeys(["stat-boosts", "flutes", "miracle-shooter"], "combat"),
    **dict.fromkeys(["vitamins", "nature-mints", "species-candies"], "stats"),
    **dict.fromkeys(["effort-drop", "medicine", "other", "in-a-pinch", "picky-healing", "type-protection", "baking-only", "apricorn-box", "catching-bonus"], "baie"),
    **dict.fromkeys(["mega-stones", "z-crystals"], "mega"),
    **dict.fromkeys(["loot", "collectibles", "relic"], "tresor"), "dex-completion": "fossile",
    **dict.fromkeys(["curry-ingredients", "sandwich-ingredients", "picnic"], "cuisine"),
    **dict.fromkeys(["tm-materials", "dynamax-crystals", "tera-shard"], "craft"),
    **dict.fromkeys(["plot-advancement", "gameplay", "event-items", "data-cards", "apricorn-box"], "cle"), "all-machines": "ct",
    **dict.fromkeys(["spelunking", "mulch", "all-mail"], "divers"),
}
POCKET_CAT = [(r"rare|inaccessible", "cle"), (r"ball|capture", "ball"), (r"m[ée]ga|cristaux", "mega"), (r"soin|pv/pp|m[ée]dic", "soin"), (r"tr[ée]sor", "tresor"),
              (r"pique-nique|ingr", "cuisine"), (r"combat|puissance|stats|d[ée]fense", "combat")]


class PokeAPI:
    def __init__(self, root):
        root = Path(root) / "data/api/v2" if (Path(root) / "data").exists() else Path(root)
        self.by_en, self.by_fr = {}, {}
        for f in sorted((root / "item").glob("*/index.json"), key=lambda p: int(p.parent.name) if p.parent.name.isdigit() else 0):
            d = load(f)
            if "names" not in d:
                continue
            names = {n["language"]["name"]: n["name"] for n in d["names"]}
            for table, name in ((self.by_en, names.get("en")), (self.by_fr, names.get("fr"))):
                if name:
                    table.setdefault(self.key(name), d)
            self.by_en.setdefault(self.key(d["name"]), d)
        self.versions = {v["key"]: v["vg"] for v in load(DATA / "index.json")["versions"]}

    @staticmethod
    def key(name):
        return re.sub(r"[^a-z0-9+]", "", plain(name))

    def find(self, en, fr):
        return self.by_en.get(self.key(en)) if en and self.key(en) in self.by_en else self.by_fr.get(self.key(re.sub(r"\s*\(.*\)$", "", fr)))

    def flavors(self, d):
        out = {}
        for f in d["flavor_text_entries"]:
            if f["language"]["name"] == "fr" and f["version_group"]["name"] in GEN_OF:
                out[f["version_group"]["name"]] = re.sub(r"\s+", " ", f["text"]).strip()
        return out

    def held(self, d):
        """Pokémon sauvages qui tiennent l'objet : {groupe: [[espèce, taux]]}."""
        out = defaultdict(dict)
        for h in d["held_by_pokemon"]:
            pid = int(h["pokemon"]["url"].rstrip("/").split("/")[-1])
            if pid > 10000:
                continue
            for v in h["version_details"]:
                vg = self.versions.get(v["version"]["name"])
                if vg in GEN_OF:
                    out[vg][pid] = max(out[vg].get(pid, 0), v["rarity"])
        return {vg: sorted(([p, r] for p, r in m.items()), key=lambda x: (-x[1], x[0])) for vg, m in out.items()}


# ---------------------------------------------------------------- objets
def slug(title):
    s = title.replace("œ", "oe").replace("Œ", "OE").replace("♂", " m").replace("♀", " f").replace("+", " plus")
    return re.sub(r"[^a-z0-9]+", "-", plain(s)).strip("-")


def infobox(w, field):
    m = re.search(rf"^\s*\|\s*{re.escape(field)}\s*=[ \t]*(.*)$", w, re.M)
    return m[1].strip() if m else ""


LOC_NAMES = r"localisations?|lieux?|obtentions?|obtention et fonctionnement|moyens? d'obtention"


# Pages au modèle « Objet » qui n'en sont pas dans la série principale.
NOT_ITEMS = {"ROM", "Sac", "Système de Stockage Pokémon", "Sceau", "Emblème des Dominants", "Chaussures de Sport"}


def in_scope(title, w):
    if "{{Infobox Baie" in w:
        return True
    if "Tableau Objet|donnees" in w:
        return True
    if re.search(r"Donjon Mystère|Rhode|Ranger|Pokémon GO|\(Conquest", title) or re.search(r"secondaire|donjon|ranger", infobox(w, "série"), re.I):
        return False
    if title in NOT_ITEMS or SPINOFF.search(infobox(w, "jeu")):
        return False
    return any(g and g[0] for g in (heading_games(h) for h in re.findall(r"^=+\s*(.*?)\s*=+\s*$", section(w, LOC_NAMES), re.M))) or "principa" in infobox(w, "série").lower()


def first_sentence(h):
    text = html.unescape(re.sub(r"<[^>]+>", "", h)).strip()
    m = re.match(r"(.{20,150}?[.!?])(?:\s|$)", text)
    return m[1] if m else (text[:140].rsplit(" ", 1)[0] + "…" if len(text) > 150 else text)


def build_item(title, w, dex):
    d, berry = dex.find(infobox(w, "nom-en"), title), "{{Infobox Baie" in w
    prices, gone = price_table(w)
    held = dex.held(d) if d else {}
    loc_text = section(w, LOC_NAMES)
    if prices or gone:
        known = [vg for vg in VGS if vg in prices]
        # Colosseum et XD n'ont pas de ligne de prix : ils comptent s'ils ont un lieu.
        named = {vg for vgs, _, _, _ in by_game(loc_text, []) for vg in vgs}
        gens = {g for h in re.findall(r"^=+\s*(.*?)\s*=+\s*$", loc_text, re.M) for g in JEU.findall(h)}
        known += [vg for vg in (_colo, _xd) if vg in named and any(code(c) and vg in code(c)[0] for c in gens)]
    else:
        named = {vg for vgs, _, _, _ in by_game(loc_text, []) for vg in vgs}
        known = [vg for vg in VGS if vg in named] or [vg for g in range(1, 10) if infobox(w, f"gén-{g}") == "oui" for vg in GENS[g] if vg not in (_colo, _xd)]
    known = [vg for vg in VGS if vg in known]
    if not known:
        return None
    # Texte avant le premier titre : commun à tous les jeux, affiché à part s'il y a des titres.
    first = re.search(r"^(?:=+[^=\n].*=+|;.*\{\{jeu.*)\s*$", loc_text, re.M | re.I)
    every = ""
    if first and loc_text[:first.start()].strip():
        every, loc_text = blocks(strip_blocks(loc_text[:first.start()]), known), loc_text[first.start():]
    where = split_games(loc_text, known, set(known))
    effect = []
    for vgs, solo, sub, body in by_game(section(w, r"utilisations? et effets?|effets?|utilisation|utilité|fonctionnement"), known):
        if not [v for v in vgs if v in known]:
            continue
        body = re.sub(r"\{\{TableauEvolution[^{}]*\}\}", "", body)
        body = re.sub(r"\{\|.*?^\|\}", "", body, flags=re.S | re.M)
        h = blocks(strip_blocks(body), known)
        if h:
            names = [] if len(vgs) >= len(known) else vgs
            effect.append([names, solo[0] if solo else sub, h])
    if berry and infobox(w, "effet"):
        effect = [[[], "", blocks(strip_blocks(infobox(w, "effet")), known)]] + effect
    flavors = dex.flavors(d) if d else {}
    # Descriptions absentes de PokeAPI (premières générations, jeux récents) : Poképédia.
    for vgs, _, _, body in by_game(section(w, "descriptions?"), known):
        text = html.unescape(re.sub(r"<[^>]+>", "", blocks(strip_blocks(body), known))).strip()
        for vg in vgs:
            if vg in known and text and vg not in flavors:
                flavors[vg] = text
    pocket = re.search(r"Tableau Objet\|donnees\|(.*?)\n\}\}", w, re.S)
    last = pocket[1].strip().split("\n")[-1].split(" / ")[1:2] if pocket else [infobox(w, "rangement")]
    if last and "ombat" in last[0] and " / " in (pocket[1] if pocket else ""):
        last = [pocket[1].strip().split("\n")[0].split(" / ")[1]] if pocket[1].strip().split("\n")[0].count(" / ") else last
    cat = CAT_OF.get(d["category"]["name"]) if d else None
    if cat is None or cat == "divers":
        cat = next((c for rx, c in POCKET_CAT if last and re.search(rx, last[0], re.I)), "divers")
    if re.match(r"Baie |Noigrume ", title):
        cat = "baie"
    summary = next((flavors[vg] for vg in reversed(VGS) if vg in flavors), "") or first_sentence(effect[0][2] if effect else "")
    return {
        "title": title, "name": re.sub(r"\s*\((?:objet|série principale)\)$", "", title), "en": infobox(w, "nom-en") or (next((n["name"] for n in d["names"] if n["language"]["name"] == "en"), "") if d else ""),
        "cat": cat, "img": d["name"] if d and (d.get("sprites") or {}).get("default") else "", "api": d["name"] if d else "", "sum": summary, "vgs": known,
        "price": {vg: p for vg, p in prices.items() if any(p)}, "where": where, "every": every, "effect": effect,
        "desc": group_text({vg: flavors[vg] for vg in known if vg in flavors}), "held": {vg: h for vg, h in held.items() if vg in known},
    }


def group_text(by_vg):
    """{groupe: texte} -> [[groupes, texte]] : les textes identiques sont réunis."""
    out = {}
    for vg, t in by_vg.items():
        out.setdefault(t, []).append(vg)
    return [[v, t] for t, v in out.items()]


TM_KEYS = {**{k: v[0] for k, v in CODES.items()}}


def tables(w):
    """Contenu des tableaux Capsule et Disque : la fermeture « }} » suit parfois le dernier champ sur la même ligne."""
    for m in re.finditer(r"\{\{#invoke:(?:Capsule|Disque)\|tableau\s*\n", w):
        depth = 1
        for t in re.finditer(r"\{\{|\}\}", w[m.end():]):
            depth += 1 if t[0] == "{{" else -1
            if not depth:
                yield w[m.end():m.end() + t.start()].rstrip()
                break


def build_machine(title, w, moves, machines):
    """Page CT026, CS03 ou DT10 : l'attaque, l'emplacement et le prix changent selon le jeu."""
    prefix, num = title[:2], title[2:]
    prices, where, mv = {}, defaultdict(list), {}
    for body in tables(w):
        f = {k.strip(): v.strip() for k, v in re.findall(r"^\|\s*([^=|]+?)\s*=\s*(.*(?:\n(?![|}]).*)*)", body, re.M)}
        mid = moves.get(strip_blocks(f.get("capacité", "")).strip())
        for k, vgs in TM_KEYS.items():
            pick = lambda what: next((v for kk, v in f.items() if plain(kk) == f"{k}-{what}"), "")
            spot, buy, unit, sell = pick("emplacement"), pick("achat"), pick("achat-unite"), pick("vente")
            if not (spot or buy or sell):
                continue
            for vg in vgs:
                if mid:
                    mv[vg] = mid
                if spot:
                    h = "".join(f"<li>{t}</li>" for t in (inline(strip_blocks(x).lstrip("*: "), [vg]) for x in re.split(r"<br\s*/?>|\n", spot)) if t)
                    if h:
                        where[vg].append((f"<h4>{CODES[k][1]} uniquement</h4>" if is_single(k) else "") + f"<ul>{h}</ul>")
                recipe = [x for x in (f"{pick('recette-pl')} PL" if pick("recette-pl") else "", re.sub(r"\s[x×]\s?(\d)", r" ×\1", pick("recette-echantillons"))) if x]
                if recipe:
                    cond = pick("recette-condition")
                    where[vg].append(f"<h4>Fabrication à la Machine à CT</h4><ul><li>{inline(strip_blocks(', '.join(recipe)), [vg])}</li>"
                                     + (f"<li>Condition : {inline(strip_blocks(cond), [vg])}</li>" if cond else "") + "</ul>")
                amount = lambda v, u: price(f"{v} {u}") if re.fullmatch(r"[\d  ]+", v) else price(strip_blocks(v))
                if buy or sell:
                    prices[vg] = [amount(buy, unit or "P"), amount(sell, "P")]
    # Jeux où la CT existe sans détail sur Poképédia : numéro et attaque depuis PokeAPI.
    for vg, table in machines.items():
        for mid, label in table.items():
            if vg in GEN_OF and re.fullmatch(rf"{prefix}0*{int(num)}", label):
                mv[vg] = int(mid)
    known = [vg for vg in VGS if vg in mv]
    if not known:
        return None
    return {"title": title, "name": f"{prefix}{int(num):02d}", "en": "", "cat": "cs" if prefix == "CS" else "ct", "img": "", "api": "", "sum": "", "vgs": known,
            "price": {vg: p for vg, p in prices.items() if any(p) and vg in known}, "where": {vg: "".join(v) for vg, v in where.items() if vg in known},
            "effect": [], "desc": [], "held": {}, "moves": {vg: mv[vg] for vg in known}}


# ---------------------------------------------------------------- lieux ajoutés à la main, résumé pour la liste
def add_places(items):
    """Complète les fiches sans lieu avec scripts/objets_lieux.txt (format en tête du fichier)."""
    for n, line in enumerate(EXTRA.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        keys, vgs, text = (x.strip() for x in line.split("|", 2))
        used = False
        for k in keys.split():
            x = items[k]
            for vg in vgs.split():
                if vg not in x["vgs"]:
                    continue
                if text == "x":
                    used = True
                    x["vgs"] = [v for v in x["vgs"] if v != vg]
                    for field in ("price", "where", "held", "moves"):
                        x.get(field, {}).pop(vg, None)
                elif text.startswith("! ") or vg not in x["where"]:
                    used = True
                    text = text.removeprefix("! ")
                    x["where"][vg] = "<ul>" + "".join(f"<li>{inline(t, [vg])}</li>" for t in text.split(" // ")) + "</ul>"
        if not used:
            print(f"  objets_lieux.txt, ligne {n} : plus utile, Poképédia donne ce lieu")
    for k in [k for k, x in items.items() if not x["vgs"]]:
        del items[k]


def brief(x, vg, names):
    """Le premier lieu d'une fiche, en texte court, avec le nombre d'autres lieux."""
    h = re.sub(r"<h4>.*?</h4>", "", x["where"].get(vg) or x.get("every", ""))
    rows = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<(?:li|p)>(.*?)</(?:li|p)>", h)]
    if len(rows) > 1 and rows[0].endswith(":"):
        rows[:2] = [f"{rows[0]} {rows[1]}"]
    if not rows:
        held = x["held"].get(vg)
        return f"Tenu par {names[held[0][0]]} ({held[0][1]} %)" + (f" (+ {len(held) - 1})" if len(held) > 1 else "") if held else ""
    # Le badge est donné sur la fiche : la liste ne garde que le lieu.
    text = re.sub(r"\s*\(n[ée]cc?es?s?ite [^)]*\)?", "", rows[0]).strip(" ,;.")
    if len(text) > 130:
        text = text[:130].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"
    return text + (f" (+ {len(rows) - 1})" if len(rows) > 1 else "")


def main():
    global LINKS
    dex = PokeAPI(sys.argv[1])
    pages, tms = wiki_pages(Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/pokepedia"))
    LINKS = Links()
    scope = [t for t in sorted(pages) if in_scope(t, pages[t])]
    keys = {}
    for t in scope:
        LINKS.items[t] = keys[t] = slug(t)
    for t in tms:
        keys[t] = slug(f"{t[:2]}{int(t[2:]):02d}")
        LINKS.items[t] = keys[t]
    items = {keys[t]: x for t in scope if (x := build_item(t, pages[t], dex))}
    moves, machines = LINKS.moves, load(DATA / "machines.json")
    items |= {keys[t]: x for t in sorted(tms) if (x := build_machine(t, tms[t], moves, machines))}

    add_places(items)
    names = {i: n for n, i in LINKS.species.items()}

    # Liens vers des pages sans fiche (objet hors jeu, page vide) : garder le texte seul.
    dead = {f"#/objet/{k}" for k in LINKS.items.values()} - {f"#/objet/{k}" for k in items}
    def fix(h):
        return re.sub(r'<a href="([^"]+)">(.*?)</a>', lambda m: m[2] if m[1] in dead else m[0], h)
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.json"):
        old.unlink()
    packs, rows, games = defaultdict(dict), [], defaultdict(dict)
    order = {c[0]: i for i, c in enumerate(CATS)}
    for k, x in sorted(items.items(), key=lambda kv: plain(kv[1]["name"])):
        pack = zlib.crc32(k.encode()) % PACKS  # stable : une fiche ne change pas de paquet d'une version à l'autre
        rows.append([k, x["name"], x["en"], order[x["cat"]], x["img"], pack, x["sum"], *([x["moves"]] if "moves" in x else [])])
        packs[pack][k] = {"wiki": x["title"], "api": x["api"], "vgs": x["vgs"], "price": x["price"], "where": {vg: fix(h) for vg, h in x["where"].items()},
                          "every": fix(x.get("every", "")), "effect": [[a, b, fix(h)] for a, b, h in x["effect"]], "desc": x["desc"], "held": x["held"]}
        for vg in x["vgs"]:
            games[vg][k] = [*x["price"].get(vg, ["", ""]), brief(x, vg, names)]
    dump(OUT / "index.json", {"cats": CATS, "vgs": [vg for vg in VGS if vg in games], "items": rows})
    for n, p in packs.items():
        dump(OUT / f"p{n}.json", p)
    for vg, table in games.items():
        dump(OUT / f"jeu-{vg}.json", table)
    size = sum(f.stat().st_size for f in OUT.glob("*.json"))
    n_where = sum(len(x["where"]) for x in items.values())
    print(f"{len(items)} objets, {n_where} fiches de lieux par jeu, {size / 1e6:.1f} Mo")
    for vg in VGS:
        have = [x for x in items.values() if vg in x["vgs"]]
        print(f"  {vg}: {len(have)} objets, {sum(vg in x['where'] or vg in x['held'] for x in have)} avec lieu, {sum(vg in x['price'] for x in have)} avec prix")


if __name__ == "__main__":
    main()
