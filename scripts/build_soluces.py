#!/usr/bin/env python3
"""Soluces : du texte de scripts/soluces/*.txt aux fichiers data/soluces/.

    python3 scripts/build_soluces.py [dossier de cache]

À lancer après build_items.py et build_rom_guide.py. Les textes sont écrits pour ce site. Les équipes des
dresseurs viennent de Poképédia (https://www.pokepedia.fr, CC BY-NC-SA 3.0) et, pour Émeraude Stinj, de
data/stinj/trainers.json. Le script s'arrête si un lien ou un dresseur est introuvable.

Format d'un fichier :
    = code=groupe ...       jeux du fichier ; « [code code] » devant une ligne la réserve à ces jeux
    # Titre                 chapitre
    @ Lieu; Lieu            lieux du chapitre (allumés sur la carte)
    - Texte                 étape à cocher ; [[Nom]] ou [[Nom|texte affiché]] pose un lien (lieu, objet,
                            Pokémon ou attaque)
    * Texte                 conseil
    ! Page ~50 | Précision  dresseur : page de Poképédia (ou nom dans la ROM), niveau maximum de l'équipe
                            si la page a plusieurs combats, et mot affiché à côté du nom ; « ~44.2 »
                            prend le deuxième tableau de ce niveau ; « =groupe » prend
                            l'équipe d'un autre jeu, quand elle est identique et absente de la page

Sorties : data/soluces/<groupe>.json et data/soluces/index.json (jeux, et chapitres de chaque lieu).
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import zlib
from itertools import islice
from pathlib import Path

from build_items import CODES, REGIONS, plain

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data"
OUT = DATA / "soluces"
ROM = "emeraude-stinj"
CACHE = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/pokepedia_dresseurs")

# Pages au titre ambigu sur Poképédia, et noms des mêmes dresseurs dans la ROM.
PAGES = {"Teck": "Teck (Rhode)", "Millie": "Millie (Illumis)", "Chaz": "Chaz (Galar)", "Bianca": "Bianca (Unys)", "Carolina": "Carolina (Unys)", "Iris": "Iris (Unys)", "Violette": "Violette (Kalos)", "Flora": "Flora (Hoenn)",
         "Olga": "Olga (Conseil 4)", "Agatha": "Agatha (Conseil 4)", "Silver": "Silver (Johto)", "Bastien": "Bastien (Champion)",
         "Marc": "Marc (Hoenn)", "Damien": "Damien (Conseil 4)", "Brice": "Brice (Hoenn)", "Max": "Max (Team Magma)",
         "Arthur": "Arthur (Team Aqua)", "Charles": "Charles (Champion)", "Aaron": "Aaron (Conseil 4)", "Terry": "Terry (Conseil 4)"}
ROM_NAMES = {"Brice": "Flora ou Brice", "Pierre Rochard": "Pierre"}
LABELS = {"Boro": "Boro ou Cety", "Menzi": "Votre rivale, Menzi", "Tili": "Votre rival, Tili", "Trace": "Votre rival, Trace", "Nabil": "Votre rival, Nabil", "Kalem": "Votre rival, Kalem ou Serena", "Matis": "Votre rival, Matis",
          "Brice": "Votre rival, Brice ou Flora", "Silver": "Votre rival", "Blue": "Votre rival", "René": "Votre rival, Barry",
          "Lévy et Tatia": "Lévy et Tatia", "Galonne": "Général Galonné", "Brouillard": "Amiral Brouillard", "Béton": "Baron Béton",
          "Censure": "Comtesse Censure", "Propagande": "Madame Propagande", "Pétrole": "Duc Pétrole", "Manitou": "Grand Manitou",
          "Milliardor": "Monsieur Milliardor", "Vitrine": "Magnat Vitrine", "Toutàmoi": "Madame Toutàmoi"}
# Les tableaux de la 2e génération communs aux trois jeux portent le code « O ».
GAMES = {k: set(v[0]) for k, v in CODES.items()} | {"o": {"gold-silver", "crystal"}, "sl": {"sun-moon"}}

# Noms d'attaques et de talents d'avant la 6e génération, encore employés dans les tableaux.
OLD_NAMES = {"Vol-Force": "Vole-Force", "Change-Vitesse": "Chgt Vitesse", "Danse Flamme": "Danse Flammes", "Force Cosmik": "Force Cosmique", "Bomb-Beurk": "Bombe Beurk", "Bomb Beurk": "Bombe Beurk", "Aile d'Acier": "Ailes d'Acier", "Appel Attak": "Appel Attaque",
             "Appel Défens": "Appel Défense", "Bomb'Œuf": "Bombe Œuf", "Bombaimant": "Bombe Aimant", "Glue": "Glu", "Minus": "Moins",
             "Pied Confus": "Pieds Confus", "Écaille Spé.": "Écaille Spéciale", "Feuil. Garde": "Feuille Garde",
             "Cru-Aile": "Cru-Ailes", "Danse-Fleur": "Danse Fleurs", "Danse-Plume": "Danse Plumes", "Danseflamme": "Danse Flammes",
             "Fléau": "Gigotage", "Intimidation": "Regard Médusant", "Lance-Flamme": "Lance-Flammes", "Poing Météor": "Poing Météore",
             "Poing de Feu": "Poing Feu", "Poinglace": "Poing Glace", "Pouv.Antique": "Pouvoir Antique", "Prlvt Destin": "Lien du Destin",
             "Tempêtesable": "Tempête de Sable", "Ténèbres": "Ombre Nocturne", "Vit. Extrême": "Vitesse Extrême", "Vit.Extrême": "Vitesse Extrême",
             "Vol-Vie": "Vole-Vie", "Végé-Attak": "Végé-Attaque", "Absorb Eau": "Absorbe-Eau", "Absorb Volt": "Absorbe-Volt", "Chlorophyle": "Chlorophylle"}

load = lambda name: json.loads((DATA / name).read_text())
key = lambda s: re.sub(r"[^a-z0-9♀♂]+", " ", plain(s.replace("’", "'").replace("♂", " M").replace("♀", " F"))).strip()

INDEX, LOCATIONS = load("index.json"), load("locations.json")["locations"]
SPECIES = {key(s[1]).replace(" ", ""): s[0] for s in INDEX["species"]}
# Formes régionales (« Persian d'Alola ») : (espèce, numéro de l'image).
FORMS = {key(f["name"]).replace(" ", ""): (int(p.stem), f["id"]) for p in (DATA / "pokemon").glob("*.json")
         for f in json.loads(p.read_text()).get("forms", []) if f["kind"] in ("alola", "galar", "hisui", "paldea")}
MOVES = {key(m[0]).replace(" ", ""): int(i) for i, m in load("moves.json").items()}
ABILITIES = {key(a[0]).replace(" ", ""): int(i) for i, a in load("abilities.json").items()}
ITEMS = {key(x[1]): x[0] for x in load("items/index.json")["items"]}
VERSIONS = INDEX["versions"]
errors = []


# ---------------------------------------------------------------- dresseurs
def wiki(title):
    f = CACHE / (urllib.parse.quote(title, safe="") + ".json")
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        query = dict(action="query", prop="revisions", rvprop="content", rvslots="main", redirects=1, titles=title, format="json", formatversion=2)
        req = urllib.request.Request("https://www.pokepedia.fr/api.php?" + urllib.parse.urlencode(query), headers={"User-Agent": "PkmnDEX-build/1.0"})
        f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    page = json.loads(f.read_text())["query"]["pages"][0]
    return page["revisions"][0]["slots"]["main"]["content"] if "revisions" in page else ""


def clean(s):
    s = re.sub(r"<!--.*?-->|<ref.*?</ref>|\[\[Fichier:[^]]*\]\]", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^]|]*\|)?([^]]*)\]\]", r"\1", s)
    s = re.sub(r"[^|=]*\{\{!\}\}", "", s)  # « Balance (capacité){{!}}Balance » : garder le nom affiché
    s = re.sub(r"\{\{[^{}|]*\|([^{}|]*)[^{}]*\}\}", r"\1", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def lookup(table, name, what, where):
    if not name or key(name) in ("", "aucun", "aucune"):
        return None
    # « Dracogriffe » est devenu « Draco-Griffe » : comparer sans espace ni tiret.
    # Le nom tel quel d'abord : « Intimidation » est aussi un talent.
    found = table.get(key(name).replace(" ", "")) or table.get(key(OLD_NAMES.get(name, name)).replace(" ", "")) \
        or table.get(key(name.replace("oe", "œ")).replace(" ", ""))  # « Noeud Herbe » pour « Nœud Herbe »
    if found is None:
        where.append(f"{what} inconnu : {name}")
    return found


warnings = set()
tables = {}


def trainer_tables(name):
    """[(jeux, titre de section, niveau maximum, équipe, objets)] d'un dresseur, sous-pages « Équipes » comprises."""
    if name in tables:
        return tables[name]
    title = PAGES.get(name, name)
    text = wiki(title)
    subs = sorted(set(re.findall(r"\[\[([^]|/]+/Équipes [^]|]*)", text)))
    rows = []
    for page in [text] + [wiki(s) for s in subs if "Stadium" not in s]:
        head = ""
        for m in re.finditer(r"^=+([^=\n].*?)=+\s*$|\{\{Tableau Dresseur(.*?)\n\}\}", page, re.S | re.M):
            if m[1]:
                head = m[1].strip()
                continue
            get = lambda k: clean((re.search(r"\|[ \t]*" + k + r"[ \t]*=[ \t]*(.*)", m[2]) or [0, ""])[1])
            codes = {plain(get("jeu")).split()[-1]} if get("jeu") else set()
            codes |= {plain(c) for c in re.findall(r"\{\{jeu\|([^}|]+)", head, re.I)}
            games = set().union(*(GAMES.get(c, set()) for c in codes)) if codes else set()
            party, unknown = [], []
            for i in range(1, 7):
                p = lambda k: get(f"p{i}-{k}")
                if not p("nom"):
                    continue
                mon, form = FORMS.get(key(p("nom")).replace(" ", "")) or (lookup(SPECIES, p("nom"), "Pokémon", unknown), 0)
                level = re.match(r"\d+", p("niveau"))
                if not mon or not level:
                    party = []
                    break
                moves = [lookup(MOVES, p(f"capacité{j}"), "attaque", unknown) for j in range(1, 5)]
                party.append([mon, form, int(level[0]), p("objet") if key(p("objet")) not in ("", "aucun") else None,
                              lookup(ABILITIES, p("talent"), "talent", unknown), None, [x for x in moves if x]])
            if party:
                n = get("d-objet-nombre")
                item = get("d-objet-nom")
                rows.append((games, head, max(p[2] for p in party), party, f"{item} ×{n}" if item and n not in ("", "0", "1") else item, unknown))
    tables[name] = rows
    return rows


def rom_trainer(name, level):
    out = []
    for t in load("stinj/trainers.json"):
        if t["name"] != ROM_NAMES.get(name, name):
            continue
        parties = list(t["starter"].values()) if "starter" in t else [t["party"]]
        if level in (None, max(p[2] for p in parties[0])):
            out.append((parties, ", ".join(t.get("items") or [])))
    return out


def boss(vg, text, where):
    m = re.match(r"(.+?)(?: ~(\d+)(?:\.(\d))?)?(?: =([a-z-]+))?(?: \| (.+))?$", text)
    name, level, note = m[1], m[2] and int(m[2]), m[5]
    if vg == ROM:
        found = rom_trainer(name, level)
        parties, items = found[0] if found else ([], "")
    else:
        known = [r for r in trainer_tables(name) if (m[4] or vg) in r[0]]
        first = next(islice((r for r in known if level in (None, r[2])), int(m[3] or 1) - 1, None), None)
        # Même combat selon le starter choisi : même section, même niveau (à deux près pour Silver).
        rows = [r for r in known if first and r[1] == first[1] and (r is first or not m[3]) and abs(r[2] - first[2]) <= (2 if name == "Silver" else 0) and len(r[3]) == len(first[3])]
        parties, items = [r[3] for r in rows], rows[0][4] if rows else ""
        warnings.update(f"{w} ({name}, {vg})" for r in rows for w in r[5]
                        if not re.search(r"Noire? *$", w))  # attaques obscures de Colosseum et XD, absentes du site
    if not parties:
        seen = sorted({r[2] for r in trainer_tables(name) if vg in r[0]}) if vg != ROM else [max(q[2] for q in p[0][0]) for p in rom_trainer(name, None)]
        errors.append(f"{where} : dresseur introuvable « {text} » (niveaux connus : {seen})")
        return None
    if vg == ROM and items:
        names = items.split(", ")
        items = ", ".join(f"{x} ×{names.count(x)}" if names.count(x) > 1 else x for x in dict.fromkeys(names))
    # Blue est le rival de Kanto, mais un Champion dans Or et Argent.
    label = name if name == "Blue" and "johto" in REGIONS.get(vg, []) else LABELS.get(name) or re.sub(r" \(.*", "", name)
    out = {"k": "!", "n": label, "p": parties}
    if name == "N" and len(parties) > 1:
        out["w"] = "selon la version"
    if note:
        out["v"] = note
    if items:
        out["i"] = items
    return out


# ---------------------------------------------------------------- textes
def places_of(vg):
    regions = next(v for v in VERSIONS if v["vg"] == vg)["regions"] if vg == ROM else REGIONS[vg] + (["sevii"] if vg == "firered-leafgreen" else [])
    files = [DATA / "places" / f"{v['key']}.json" for v in VERSIONS if v["vg"] == vg]
    used = {i for f in files if f.exists() for i in json.loads(f.read_text())}
    out = {}
    for r in reversed(regions):
        # Deux lieux du même nom : celui qui a des Pokémon sauvages dans ce jeu l'emporte.
        for i, v in sorted(LOCATIONS.items(), key=lambda kv: (kv[0] in used, -int(kv[0]))):
            if v[1] == r:
                out[key(v[0])] = int(i)
    return out


def link(places, name, text, where):
    k = key(name)
    if k in places:
        return f'<a href="#/lieu/{places[k]}">{html.escape(text, False)}</a>'
    for table, route in ((SPECIES, "pokemon"), (ITEMS, "objet"), (MOVES, "attaque")):
        found = table.get(k if table is ITEMS else k.replace(" ", ""))
        if found:
            return f'<a href="#/{route}/{found}">{html.escape(text, False)}</a>'
    errors.append(f"{where} : lien introuvable « {name} »")
    return html.escape(text, False)


def rich(places, text, where):
    parts = re.split(r"\[\[([^]|]+)(?:\|([^]]+))?\]\]", text)
    out = html.escape(parts[0], False)
    for name, shown, after in zip(parts[1::3], parts[2::3], parts[3::3]):
        out += link(places, name, shown or name, where) + html.escape(after, False)
    # Espaces insécables devant la ponctuation double et dans les nombres.
    return re.sub(r" ([:;!?»₽])", "\u00a0\\1", out).replace("« ", "«\u00a0")


def build(path):
    lines = path.read_text().splitlines()
    games = dict(p.split("=") for p in lines[0].lstrip("= ").split())
    for code, vg in games.items():
        places, chapters, ids = places_of(vg), [], set()
        for n, line in enumerate(lines[1:], 2):
            m = re.match(r"(?:\[([a-z0-9 ]+)\] )?([#@*!-]) (.+)$", line)
            if not m:
                if line.strip():
                    errors.append(f"{path.name}:{n} : ligne illisible")
                continue
            only, kind, text = m.groups()
            if only and set(only.split()) - set(games):
                errors.append(f"{path.name}:{n} : jeu inconnu [{only}]")
            if only and code not in only.split():
                continue
            where = f"{path.name}:{n} [{code}]"
            if kind == "#":
                chapters.append({"t": text, "at": [], "s": []})
            elif kind == "@":
                for name in text.split("; "):
                    if key(name) in places:
                        chapters[-1]["at"].append(places[key(name)])
                    else:
                        errors.append(f"{where} : lieu introuvable « {name} »")
            elif kind == "!":
                if b := boss(vg, text, where):
                    chapters[-1]["s"].append(b)
            else:
                step = {"k": kind, "h": rich(places, text, where)}
                if kind == "-":
                    # Numéro tiré du texte : ajouter une étape ne décoche pas les autres sur les appareils.
                    step["id"] = f"{zlib.crc32((chapters[-1]['t'] + text).encode()):08x}"
                    if step["id"] in ids:
                        errors.append(f"{where} : étape en double")
                    ids.add(step["id"])
                chapters[-1]["s"].append(step)
        yield vg, chapters


def main():
    guides = dict(g for f in sorted((ROOT / "soluces").glob("*.txt")) for g in build(f))
    for w in sorted(warnings):
        print("Attention :", w)
    if errors:
        sys.exit("\n".join(errors))
    OUT.mkdir(exist_ok=True)
    dump = lambda name, data: (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    places = {}
    for vg, chapters in guides.items():
        dump(f"{vg}.json", chapters)
        for i, c in enumerate(chapters):
            for p in c["at"]:
                places.setdefault(p, []).append([vg, i])
        steps = sum(s["k"] == "-" for c in chapters for s in c["s"])
        print(f"{vg} : {len(chapters)} chapitres, {steps} étapes, {sum(s['k'] == '!' for c in chapters for s in c['s'])} combats")
    dump("index.json", {"vgs": [v for v in dict.fromkeys(x["vg"] for x in VERSIONS) if v in guides], "places": places})


if __name__ == "__main__":
    main()
