#!/usr/bin/env python3
"""Ajoute au Pokédex le jeu « Émeraude Stinj », la ROM perso de Stinj
(dépôt privé stinj-NoD/PkmnEmeraude, basé sur pokeemerald-expansion).

Usage : python3 scripts/build_stinj.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer APRÈS build_data.py et build_maps.py : le script complète data/index.json,
data/locations.json et data/pokemon/*.json, et crée les cartes des îles d'après-Ligue
(Groix, Svalbard, Hawaï, île de Pâques), rendues à partir des vraies cartes du jeu. Il peut être
relancé : les anciennes données du jeu sont d'abord retirées.

Lieux d'apparition : scripts/stinj/apparitions.json et especes.json, générés dans le dépôt du
jeu par son script genere_donnees.py (rencontres, cadeaux, Œufs, échanges, Ultra-Brèche,
légendaires « après le 5e badge »…). Lu directement dans la ROM :
- attaques par niveau : src/data/pokemon/level_up_learnsets/gen_9.h ;
- évolutions : src/data/pokemon/species_info/gen_*_families.h.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROM = Path(sys.argv[1])
API = Path(sys.argv[2]) / "data" / "api" / "v2"
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
sys.path.insert(0, str(Path(__file__).parent))
import build_maps  # noqa: E402  (clés PokeAPI des lieux de Hoenn)

KEY = "emeraude-stinj"
NAME = "Émeraude Stinj (ROM perso)"


def rom_define(path, name):
    m = re.search(rf"#define\s+{name}\s+(\d+)", (ROM / path).read_text(encoding="utf-8"))
    return int(m.group(1))


# Chance de chromatique : SHINY_ODDS_JOUEUR / 65536, plus les tirages du Charme Chroma.
_odds = rom_define("include/constants/pokemon.h", "SHINY_ODDS_JOUEUR")
_charm = rom_define("include/config/item.h", "I_SHINY_CHARM_ADDITIONAL_ROLLS")
SHINY = [round(65536 / _odds), round(1 / (1 - (1 - _odds / 65536) ** (1 + _charm)))]
LOC_BASE = 900000  # identifiants des lieux et zones propres à la ROM
# Numéros déjà donnés ({"lieux": {clé: n}, "zones": {"clé/sous-zone": n}}) : ils ne changent jamais, sinon les
# fiches gardées hors ligne par les appareils pointeraient vers un autre lieu, ou vers aucun.
IDS_FILE = Path(__file__).resolve().parent / "stinj" / "numeros.json"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def api_names(kind):
    """identifiant PokeAPI en majuscules (BULBASAUR) -> (id, données)."""
    out = {}
    for p in (API / kind).iterdir():
        if p.name.isdigit():
            d = load(p / "index.json")
            out[d["name"].upper().replace("-", "_")] = (int(p.name), d)
    return out


def fr_name(d):
    by = {n["language"]["name"]: n["name"] for n in d.get("names", [])}
    return by.get("fr") or by.get("en") or d["name"]


# ---------------------------------------------------------------- constantes du jeu
SPECIES = {k: v[0] for k, v in api_names("pokemon-species").items()}
IDENT = {v: k for k, v in SPECIES.items()}
MOVES = {k: v[0] for k, v in api_names("move").items()}
ITEMS = {k: fr_name(v[1]) for k, v in api_names("item").items()}
MOVE_FIX = {"VISE_GRIP": "VICE_GRIP", "HI_JUMP_KICK": "HIGH_JUMP_KICK", "FAINT_ATTACK": "FEINT_ATTACK",
            "SMELLING_SALT": "SMELLING_SALTS", "SOLAR_BEAM": "SOLAR_BEAM", "DOUBLE_SLAP": "DOUBLE_SLAP"}
FORMS = {"ALOLA": "d'Alola", "GALAR": "de Galar", "HISUI": "de Hisui", "PALDEA": "de Paldea"}
BREEDS = {"COMBAT": "Race Combative", "BLAZE": "Race Flamboyante", "AQUA": "Race Aquatique"}  # Tauros de Paldea


def species_of(const):
    """SPECIES_RATTATA_ALOLA -> (19, "forme d'Alola") ; None si inconnu."""
    name = const.replace("SPECIES_", "")
    parts = name.split("_")
    for i in range(len(parts), 0, -1):
        base = "_".join(parts[:i])
        if base in SPECIES:
            rest = parts[i:]
            note = ""
            if rest and rest[0] in FORMS:
                note = f"forme {FORMS[rest[0]]}"
                if rest[-1] in BREEDS:
                    note += f", {BREEDS[rest[-1]]}"
            return SPECIES[base], note
    return None


def move_of(const):
    n = const.replace("MOVE_", "")
    n = MOVE_FIX.get(n, n)
    return MOVES.get(n) or MOVES.get(n.replace("_", ""))


# Objets que le jeu nomme autrement que PokeAPI (ou que PokeAPI ne traduit pas).
ROM_ITEMS = {"UPGRADE": "Améliorator", "AUSPICIOUS_ARMOR": "Armure Fortune", "MALICIOUS_ARMOR": "Armure Rancune",
             "LEADERS_CREST": "Emblème du Général"}


def item_of(const):
    n = const.replace("ITEM_", "")
    if n in ROM_ITEMS:
        return ROM_ITEMS[n]
    return ITEMS.get(n) or n.replace("_", " ").title()


# ---------------------------------------------------------------- noms des lieux
SECTIONS = {s["id"]: s for s in load(ROM / "src/data/region_map/region_map_sections.json")["map_sections"]}
SMALL = {"de", "du", "des", "la", "le", "les", "d", "l", "en", "sur"}


def nice(name):
    """« VALLÉE DE WAIPIO » -> « Vallée de Waipio »."""
    out = []
    for i, w in enumerate(re.split(r"(\s+|-|')", name.lower())):
        out.append(w if (i and w in SMALL) else w[:1].upper() + w[1:])
    return "".join(out)


GROUPS = load(ROM / "data/maps/map_groups.json")
ALL_MAPS = [m for g in GROUPS["group_order"] for m in GROUPS[g]]
MAPJ = {}
BYID = {}
for n in ALL_MAPS:
    p = ROM / "data/maps" / n / "map.json"
    if p.exists():
        MAPJ[n] = load(p)
        BYID[MAPJ[n]["id"]] = n

ISLANDS = {"Groix": "groix", "GrotteGroix": "groix", "Svalbard": "svalbard", "Hawaii": "hawaii", "Rapa": "rapanui"}
REGION_NAMES = {"groix": "Île de Groix", "svalbard": "Svalbard", "hawaii": "Hawaï", "rapanui": "Île de Pâques"}
SEEDS = {"groix": "GroixPortTudy", "svalbard": "SvalbardLongyearbyen", "hawaii": "HawaiiHilo", "rapanui": "RapaHangaRoa"}
GROIX_PARTS = {"PenMen": "Pen Men", "Kerlard": "Kerlard", "Kermarec": "Kermarec", "NordEst": "Nord-Est",
               "PointeNord": "Pointe Nord", "LandeOuest": "Lande Ouest", "Centre": "Centre",
               "Locqueltas": "Locqueltas", "LandeEst": "Lande Est", "SudOuest": "Sud-Ouest",
               "PortMelite": "Port Mélite", "Sud": "Sud"}


NEAR = {"HawaiiBreche": "HawaiiB3", "HawaiiMaunaKea": "HawaiiB3", "HawaiiKilaueaCratere": "HawaiiC4"}


def island_of(mapname):
    for pre, region in ISLANDS.items():
        if mapname.startswith(pre):
            return region
    return None


HOENN_OVER = {"safari-zone": "hoenn-safari-zone", "battle-frontier": "hoenn-battle-frontier",
              "aqua-hideout": "team-aqua-hideout", "magma-hideout": "magma-hideout",
              "victory-road": "hoenn-victory-road", "altering-cave": "hoenn-altering-cave",
              "underwater-124": "hoenn-route-124", "underwater-126": "hoenn-route-126",
              "underwater-128": "hoenn-route-128"}


def route_subtitles():
    """Deuxième ligne des panneaux des routes des îles (PANNEAUX de tools/ile/routes_iles.py,
    lu sans exécuter le script) : MAPSEC -> « Port-Tudy – Locmaria »."""
    import ast
    path = ROM / "tools/ile/routes_iles.py"
    if not path.exists():
        return {}
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PANNEAUX" for t in node.targets):
            raw = ast.literal_eval(node.value)
            out = {}
            for sec, text in raw.items():
                text = re.sub(r"\{UP_ARROW\}\s*(.*?)\s*\{DOWN_ARROW\}\s*(.*)", r"\1 – \2", text)
                out[sec] = nice(text)
            return out
    return {}


ROUTE_SUB = route_subtitles()


def place_of(mapname):
    """Carte du jeu -> (région, clé du lieu, nom français, sous-zone)."""
    j = MAPJ[mapname]
    sec = j["region_map_section"]
    region = island_of(mapname)
    if region == "groix" and sec == "MAPSEC_ILE_GROIX":
        part = GROIX_PARTS.get(mapname[len("Groix"):], mapname[len("Groix"):])
        return region, f"stinj-groix-{part.lower().replace(' ', '-').replace('é', 'e')}", f"Groix : {part}", ""
    if region:
        name = nice(SECTIONS.get(sec, {}).get("name", sec[7:]))
        if sec in ROUTE_SUB and ROUTE_SUB[sec].lower() != name.lower():
            name = f"{name} · {ROUTE_SUB[sec]}"
        return region, "stinj-" + sec[7:].lower().replace("_", "-"), name, ""
    key = build_maps.key_for(sec[7:], "hoenn", HOENN_OVER)
    sub = ""
    m = re.search(r"_(B?\d+F|Room\d+|[A-Z][a-z]+Room|Entrance|Summit|Exterior)$", mapname)
    if m:
        sub = m.group(1)
    if key:
        return "hoenn", key, None, sub
    return "hoenn", "stinj-" + sec[7:].lower().replace("_", "-"), nice(SECTIONS.get(sec, {}).get("name", sec[7:])), sub


# ---------------------------------------------------------------- cartes des îles
def island_maps():
    sys.path.insert(0, str(ROM / "tools/ile"))
    import gbamap
    from PIL import Image
    gbamap.ROOT = str(ROM)
    lay = gbamap.layouts()

    def size(n):
        lo = lay[MAPJ[n]["layout"]]
        return lo["width"], lo["height"]

    def component(seed, region):
        pos, todo = {seed: (0, 0)}, [seed]
        while todo:
            n = todo.pop()
            x, y = pos[n]
            w, h = size(n)
            for c in MAPJ[n].get("connections") or []:
                m = BYID.get(c["map"])
                if not m or island_of(m) != region or m in pos:
                    continue
                mw, mh = size(m)
                o, d = c["offset"], c["direction"]
                p = {"up": (x + o, y - mh), "down": (x + o, y + h), "left": (x - mw, y + o),
                     "right": (x + w, y + o)}.get(d)
                if p:
                    pos[m] = p
                    todo.append(m)
        return pos

    pairs, geo = {}, {}
    out_dir = ROOT / "assets" / "maps"
    out_dir.mkdir(parents=True, exist_ok=True)
    for region, seed in SEEDS.items():
        pos = component(seed, region)
        x0 = min(p[0] for p in pos.values())
        y0 = min(p[1] for p in pos.values())
        x1 = max(p[0] + size(n)[0] for n, p in pos.items())
        y1 = max(p[1] + size(n)[1] for n, p in pos.items())
        im = Image.new("RGB", ((x1 - x0) * 16, (y1 - y0) * 16), (82, 107, 214))
        for n, (x, y) in pos.items():
            lo = lay[MAPJ[n]["layout"]]
            k = (lo["primary_tileset"], lo["secondary_tileset"])
            if k not in pairs:
                pairs[k] = gbamap.Pair(*k)
            grid = gbamap.read_blocks(str(ROM / lo["blockdata_filepath"]), lo["width"], lo["height"])
            for yy, row in enumerate(grid):
                for xx, b in enumerate(row):
                    im.paste(pairs[k].render_meta(b & 0x3FF).convert("RGB"), ((x - x0 + xx) * 16, (y - y0 + yy) * 16))
        s = min(1, 1320 / max(im.size))
        im = im.resize((round(im.width * s), round(im.height * s)), Image.BOX)
        im = im.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
        im.save(out_dir / f"{region}.png", optimize=True)
        cell = 16 * s
        rects = {n: [(x - x0) * cell, (y - y0) * cell, (x - x0 + size(n)[0]) * cell, (y - y0 + size(n)[1]) * cell]
                 for n, (x, y) in pos.items()}
        # Cartes intérieures (grottes, repaires) : à l'endroit de la porte qui y mène.
        doors = {}
        for n, (x, y) in pos.items():
            for w in MAPJ[n].get("warp_events") or []:
                dest = BYID.get(w["dest_map"])
                if dest and dest not in pos:
                    doors.setdefault(dest, ((x - x0 + w["x"] + 0.5) * cell, (y - y0 + w["y"] + 0.5) * cell))
        for _ in range(3):  # portes en chaîne (grotte -> étage inférieur)
            for n in list(doors):
                for w in MAPJ[n].get("warp_events") or []:
                    dest = BYID.get(w["dest_map"])
                    if dest and dest not in pos and dest not in doors:
                        doors[dest] = doors[n]
        geo[region] = {"w": im.width, "h": im.height, "rects": rects, "doors": doors}
    return geo


# ---------------------------------------------------------------- évolutions et attaques
def preprocess(src):
    """Garde la première branche de chaque #if (la ROM est réglée sur GEN_LATEST,
    toutes les mises à jour actives) et remplace les macros #define du fichier."""
    out, stack, defines = [], [], {}
    lines = src.replace("\\\n", " ").split("\n")
    for line in lines:
        t = line.strip()
        if t.startswith(("#if", "#ifdef", "#ifndef")):
            stack.append(all(stack) if stack else True); continue
        if t.startswith("#elif") or t.startswith("#else"):
            if stack: stack[-1] = False
            continue
        if t.startswith("#endif"):
            if stack: stack.pop()
            continue
        if stack and not all(stack):
            continue
        m = re.match(r"#define\s+(\w+)\s+(.*)", t)
        if m:
            defines[m.group(1)] = m.group(2); continue
        out.append(line)
    text = "\n".join(out)
    for _ in range(3):
        text = re.sub(r"\b([A-Z][A-Z0-9_]*_(?:TYPES?\d?|ABILITIES))\b", lambda m: defines.get(m.group(1), m.group(1)), text)
    # Réglages « P_UPDATED_xxx >= GEN_n ? nouveau : ancien » : la ROM prend le nouveau.
    text = re.sub(r"\(\s*P_UPDATED_\w+\s*>=\s*GEN_\d+\s*\?\s*([^:()]+?)\s*:\s*[^()]+?\)", r"\1", text)
    return text


EGG = {"MONSTER": "monster", "WATER_1": "water1", "BUG": "bug", "FLYING": "flying", "FIELD": "ground",
       "FAIRY": "fairy", "GRASS": "plant", "HUMAN_LIKE": "humanshape", "WATER_3": "water3", "MINERAL": "mineral",
       "AMORPHOUS": "indeterminate", "WATER_2": "water2", "DITTO": "ditto", "DRAGON": "dragon",
       "NO_EGGS_DISCOVERED": "no-eggs"}
GROWTH = {"ERRATIC": "slow-then-very-fast", "FAST": "fast", "FLUCTUATING": "fast-then-very-slow", "MEDIUM_FAST": "medium",
          "MEDIUM_SLOW": "medium-slow", "SLOW": "slow"}
ABILITIES = {k: v[0] for k, v in api_names("ability").items()}
TYPE_FR = {k.lower(): fr_name(v[1]) for k, v in api_names("type").items()}


def ability_of(const):
    n = const.replace("ABILITY_", "")
    if n in ABILITIES:
        return ABILITIES[n]
    flat = {k.replace("_", ""): v for k, v in ABILITIES.items()}
    return flat.get(n.replace("_", ""))


def parse_info(body):
    """Types, talents et élevage d'une espèce de la ROM (mêmes formats que build_data.py)."""
    info = {}
    m = re.search(r"\.types\s*=\s*MON_TYPES\(([^)]*)\)", body)
    if m:
        tps = [t.strip().replace("TYPE_", "").lower() for t in m.group(1).split(",")]
        info["types"] = list(dict.fromkeys(tps))
    m = re.search(r"\.abilities\s*=\s*\{([^}]*)\}", body)
    if m:
        consts = [c.strip() for c in m.group(1).split(",") if c.strip()]
        info["abil"] = [[ability_of(c), 1 if i == 2 else 0] for i, c in enumerate(consts)
                        if c != "ABILITY_NONE" and ability_of(c)]
        # La ROM répète parfois le même talent : on garde la première occurrence.
        seen = set(); info["abil"] = [a for a in info["abil"] if not (a[0] in seen or seen.add(a[0]))]
    def num(field):
        m = re.search(rf"\.{field}\s*=\s*([^,\n]+)", body)
        return m.group(1).strip() if m else None
    cr, gr, ec, fr, gw = num("catchRate"), num("genderRatio"), num("eggCycles"), num("friendship"), num("growthRate")
    m = re.search(r"\.eggGroups\s*=\s*MON_EGG_GROUPS\(([^)]*)\)", body)
    eggs = list(dict.fromkeys(EGG.get(g.strip().replace("EGG_GROUP_", ""), g) for g in m.group(1).split(","))) if m else None
    gender = None
    if gr:
        if gr == "MON_GENDERLESS": gender = -1
        elif gr == "MON_MALE": gender = 0
        elif gr == "MON_FEMALE": gender = 8
        else:
            m = re.match(r"PERCENT_FEMALE\(([\d.]+)\)", gr)
            gender = round(float(m.group(1)) / 12.5) if m else None
    friend = 50 if fr and "STANDARD_FRIENDSHIP" in fr else (int(fr) if fr and fr.isdigit() else None)
    info["breed"] = [int(cr) if cr and cr.isdigit() else None, gender, int(ec) if ec and ec.isdigit() else None,
                     eggs, friend, GROWTH.get((gw or "").replace("GROWTH_", ""))]
    return info


def parse_families():
    learnset_of, evos, infos = {}, {}, {}
    form_evos = []  # évolutions propres à une forme régionale (M. Mime de Galar -> M. Glaquette)
    obtainable = rom_forms()
    for f in sorted((ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        src = preprocess(f.read_text(encoding="utf-8"))
        for m in re.finditer(r"\n    \[(SPECIES_\w+)\]\s*=\s*\{(.*?)\n    \},", src, re.S):
            const, body = m.groups()
            sp = species_of(const)
            if sp and sp[1] and const.replace("SPECIES_", "").lower().replace("_", "-") in obtainable:
                ev = re.search(r"\.evolutions\s*=\s*EVOLUTION\((.*?)\),\s*(?:\n|$)", body, re.S)
                form_evos += [(sp[0], sp[1], tgt, d) for tgt, d in (parse_evolution(ev.group(1)) if ev else [])]
            if not sp or sp[1]:
                continue  # formes : on garde la forme de base
            base = const.replace("SPECIES_", "")
            if not any(base == k for k in SPECIES):
                # SPECIES_DEOXYS_NORMAL etc. : forme par défaut acceptée si pas encore vue
                if sp[0] in learnset_of:
                    continue
            if sp[0] not in infos:
                infos[sp[0]] = parse_info(body)
                em = re.search(r"\.eggMoveLearnset\s*=\s*(\w+)", body)
                tt = re.search(r"\.teachingType\s*=\s*(\w+)", body)
                infos[sp[0]]["eggset"] = em.group(1) if em else None
                infos[sp[0]]["teaching"] = tt.group(1) if tt else "DEFAULT_LEARNING"
            ls = re.search(r"\.levelUpLearnset\s*=\s*(\w+)", body)
            if ls:
                learnset_of.setdefault(sp[0], ls.group(1))
            ev = re.search(r"\.evolutions\s*=\s*EVOLUTION\((.*?)\),\s*(?:\n|$)", body, re.S)
            if ev and sp[0] not in evos:
                evos[sp[0]] = parse_evolution(ev.group(1))
    direct = {(sid, tgt) for sid, lst in evos.items() for tgt, _ in lst}
    # Formes régionales qu'on attrape, ou qu'une autre espèce donne en évoluant. Les autres sortent d'un Œuf, et seulement
    # si le parent tient une Pierre Stase (DetermineEggSpeciesAndParentSlots) : sinon le bébé a la forme normale.
    caught = {species_of(a["espece_id"]) for a in load(Path(__file__).parent / "stinj" / "apparitions.json")}
    caught |= {(tgt, d["form_note"]) for lst in evos.values() for tgt, d in lst if "form_note" in d}
    for sid, form, tgt, d in form_evos:
        if (sid, tgt) not in direct and "form_note" not in d:
            why = f"seulement depuis la {form}"
            if (sid, form) not in caught:
                name = fr_name(load(API / "pokemon-species" / str(tgt) / "index.json"))
                why += f", qui vient d'un Œuf {'d’' if name[0] in 'AEIOUÉ' else 'de '}{name} tenant une Pierre Stase"
            d["note"] = ", ".join(filter(None, [d.get("note"), why]))
            evos.setdefault(sid, []).append((tgt, d))
        elif (sid, tgt) in direct and "form_note" in d and "no" not in d:
            # La forme régionale évolue autrement que la forme normale (Ramoloss de Galar : Bracelet Galanoa).
            def how(x):
                return {k: v for k, v in x.items() if k not in ("form_note", "note")}
            if all(how(x) != how(d) for t, x in evos[sid] if t == tgt):
                evos[sid].append((tgt, {**how(d), "note": ", ".join(filter(None, [d.get("note"), f"depuis la {form}"]))}))
    return learnset_of, evos, infos


def split_top(s):
    """Découpe « {..}, {..} » au premier niveau d'accolades."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "{":
            depth += 1
            if depth == 1:
                cur = ""
                continue
        if ch == "}":
            depth -= 1
            if depth == 0:
                out.append(cur)
                continue
        if depth >= 1:
            cur += ch
    return out


def item_sources():
    """Objets qu'on peut avoir dans la ROM : cités dans les scripts et les cartes de l'aventure, dans le code du jeu
    (Ramassage, dames de Nénucrique…) ou tenus par un Pokémon sauvage. Un objet cité nulle part est introuvable."""
    alias = dict(re.findall(r"^\s*(ITEM_\w+)\s*=\s*(ITEM_\w+),", (ROM / "include/constants/items.h").read_text(encoding="utf-8"), re.M))
    files = [*(ROM / "data").rglob("*.inc"), *(ROM / "data/maps").glob("*/map.json"), *(ROM / "src").glob("*.c"),
             *(ROM / "src/data").rglob("*.h")]
    skip = ("frlg", "debug", "graphics", "trainer_tower", "pokedex", "/data/items.h")
    out = set()
    for f in files:
        if any(x in f"/{f.relative_to(ROM)}".lower() for x in skip):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        if "species_info" in f.parts:
            text = "\n".join(re.findall(r"\.item(?:Common|Rare)\s*=.*", text))
        out.update(re.findall(r"\bITEM_\w+", text))
    return out | {alias.get(i, i) for i in out} | {a for a, i in alias.items() if i in out}


FOUND_ITEMS = item_sources()
TIME = {"TIME_DAY": "day", "TIME_NIGHT": "night", "TIME_EVENING": "dusk", "TIME_MORNING": "day"}


def evo_regions():
    """Régions que le jeu simule pour les évolutions (GetRegionEvolution, src/regions.c) :
    {REGION_GALAR: ("sur l'Île de Groix", "ailleurs que sur l'Île de Groix")}."""
    places = {"MAPSEC_ILE_GROIX": ("sur l'Île de Groix", "ailleurs que sur l'Île de Groix"),
              "MAPSEC_LONGYEARBYEN": ("au Svalbard", "ailleurs qu'au Svalbard")}
    src = (ROM / "src/regions.c").read_text(encoding="utf-8")
    body = re.search(r"GetRegionEvolution\(void\)\s*\{(.*?)\n\}", src, re.S)
    out = {}
    for cases, region in re.findall(r"((?:case MAPSEC_\w+:\s*)+)return (REGION_\w+);", body.group(1) if body else ""):
        known = [places[c] for c in re.findall(r"MAPSEC_\w+", cases) if c in places]
        if len(known) != 1:
            raise SystemExit(f"GetRegionEvolution : lieu à nommer pour {region}")
        out[region] = known[0]
    return out


EVO_REGIONS = evo_regions()


def parse_evolution(s):
    out = []
    for e in split_top(s):
        cond = ""
        cm = re.search(r"CONDITIONS\((.*)\)\s*$", e, re.S)
        if cm:
            cond = cm.group(1)
            e = e[:cm.start()]
        parts = [p.strip() for p in e.split(",") if p.strip()]
        if len(parts) < 3:
            continue
        method, param, target = parts[0], parts[1], parts[2]
        if method in ("EVO_NONE", "EVO_SCRIPT_TRIGGER"):
            continue  # lien d'affichage ou script d'une autre aventure : ne se produit pas dans la ROM
        tgt = species_of(target)
        if not tgt:
            continue
        d = {"vg": KEY}
        if tgt[1]:
            d["form_note"] = tgt[1]
        if method in ("EVO_LEVEL", "EVO_LEVEL_BATTLE_ONLY"):
            d["t"] = "level-up"
            if param.isdigit() and int(param):
                d["min_level"] = int(param)
        elif method == "EVO_ITEM":
            d["t"] = "use-item"
            d["item"] = item_of(param)
        elif method == "EVO_TRADE":
            d["t"] = "trade"
        elif method == "EVO_SPIN":
            d["t"] = "spin"
        elif method in ("EVO_BATTLE_END",):
            d["t"] = "other"
        elif method == "EVO_SPLIT_FROM_EVO":
            d["t"] = "shed"
        else:
            d["t"] = "other"
        notes = []
        for c in split_top(cond):
            c = [x.strip() for x in c.split(",")]
            k = c[0]
            v = c[1] if len(c) > 1 else ""
            if k == "IF_MIN_FRIENDSHIP":
                d["min_happiness"] = 160 if "THRESHOLD" in v else int(v) if v.isdigit() else 160
            elif k == "IF_TIME":
                d["time_of_day"] = TIME.get(v, v)
            elif k == "IF_NOT_TIME":
                d["time_of_day"] = "day" if v == "TIME_NIGHT" else "night"
            elif k == "IF_GENDER":
                d["gender"] = 1 if "FEMALE" in v else 2
            elif k == "IF_HOLD_ITEM":
                d["held_item"] = item_of(v)
            elif k == "IF_KNOWS_MOVE":
                mid = move_of(v)
                if mid:
                    d["known_move"] = mid
            elif k == "IF_USED_MOVE_X_TIMES":
                mid = move_of(v)
                if mid:
                    d["used_move"] = mid
                    if len(c) > 2 and c[2].isdigit():
                        d["min_move_count"] = int(c[2])
            elif k == "IF_MIN_OVERWORLD_STEPS":
                notes.append(f"après avoir marché {v} pas avec lui (en tête d'équipe)")
            elif k == "IF_BAG_ITEM_COUNT":
                n = c[2] if len(c) > 2 else "1"
                notes.append(f"avec {n} {item_of(v)} dans le Sac" if n != "1" else f"avec une {item_of(v)} dans le Sac")
            elif k == "IF_TRADE_PARTNER_SPECIES":
                ps = species_of(v)
                if ps:
                    d["trade_species"] = ps[0]
            elif k == "IF_AMPED_NATURE":
                notes.append("si sa nature donne la Forme Aigüe")
            elif k == "IF_LOW_KEY_NATURE":
                notes.append("si sa nature donne la Forme Grave")
            elif k == "IF_IN_MAP":
                mj = MAPJ.get(BYID.get(v, ""), {})
                sec = SECTIONS.get(mj.get("region_map_section", ""), {}).get("name")
                notes.append("à " + nice(sec) if sec else "dans un lieu précis")
            elif k == "IF_IN_MAPSEC":
                notes.append("à " + nice(SECTIONS.get(v, {}).get("name", v[7:])))
            elif k == "IF_NOT_REGION" or k == "IF_REGION":
                if v in EVO_REGIONS:
                    notes.append(EVO_REGIONS[v][k == "IF_NOT_REGION"])
                elif k == "IF_REGION" and "HOENN" not in v:
                    d = None
                    break
            elif k == "IF_ATK_GT_DEF":
                d["relative_physical_stats"] = 1
            elif k == "IF_ATK_LT_DEF":
                d["relative_physical_stats"] = -1
            elif k == "IF_ATK_EQ_DEF":
                d["relative_physical_stats"] = 0
            elif k == "IF_SPECIES_IN_PARTY":
                ps = species_of(v)
                if ps:
                    d["party_species"] = ps[0]
            elif k == "IF_TYPE_IN_PARTY":
                notes.append("avec un Pokémon de type " + TYPE_FR.get(v.replace("TYPE_", "").lower(), v) + " dans l'équipe")
            elif k == "IF_KNOWS_MOVE_TYPE":
                notes.append("en connaissant une attaque de type " + TYPE_FR.get(v.replace("TYPE_", "").lower(), v))
            elif k == "IF_WEATHER":
                notes.append("sous la pluie" if "RAIN" in v else "selon la météo")
            elif k == "IF_CRITICAL_HITS_GE":
                notes.append(f"{v} coups critiques en un combat")
            elif k == "IF_PID_UPPER_MODULO_10_GT" or k.startswith("IF_PID"):
                notes.append("selon la personnalité du Pokémon")
            elif k == "IF_MIN_BEAUTY":
                d["min_beauty"] = int(v) if v.isdigit() else 170
            elif k == "IF_MIN_AFFECTION" or k == "IF_MIN_OVERALL_FRIENDSHIP":
                d["min_affection"] = 2
            elif k == "IF_RECOIL_DAMAGE_GE":
                notes.append(f"après {v} PV de dégâts de recul")
            elif k == "IF_DEFEAT_X_WITH_ITEMS":
                foe = load(API / "pokemon-species" / str(species_of(v)[0]) / "index.json")
                notes.append(f"après avoir vaincu {c[3]} {fr_name(foe)} sauvages qui tiennent l'objet {item_of(c[2])}")
            else:
                notes.append(k.replace("IF_", "").replace("_", " ").lower())
        if d is None:
            continue
        # Objet que le jeu ne donne nulle part : cette évolution ne peut pas se faire (« no » : son nom).
        for const in re.findall(r"\bITEM_(?!COUNT\b)\w+", f"{param} {cond}"):
            if const not in FOUND_ITEMS:
                d["no"] = item_of(const)
        if notes:
            d["note"] = ", ".join(notes)
        out.append((tgt[0], d))
    return out


def parse_teachables():
    """CT/CS (ordre de FOREACH_TM / FOREACH_HM), tuteurs (scripts du jeu), attaques
    apprenables par espèce (all_learnables.json) et attaques Œuf (egg_moves.h)."""
    src = (ROM / "include/constants/tms_hms.h").read_text(encoding="utf-8")
    def block(name):
        m = re.search(rf"#define {name}\(F\)(.*?)(?:\n\s*\n|#define)", src, re.S)
        return re.findall(r"F\((\w+)\)", m.group(1)) if m else []
    machines = {}
    for prefix, consts in (("CT", block("FOREACH_TM")), ("CS", block("FOREACH_HM"))):
        for i, c in enumerate(consts, 1):
            mid = move_of("MOVE_" + c)
            if mid:
                machines[mid] = f"{prefix}{i:02d}"
    tutors = set()
    for f in list((ROM / "data/scripts").glob("*.inc")) + list((ROM / "data/maps").glob("*/scripts.inc")):
        text = f.read_text(encoding="utf-8", errors="replace")
        found = re.findall(r"move_tutor (MOVE_[A-Z_]*)", text)
        if re.search(r"special ChooseMonForMoveTutor|chooseboxmon SELECT_PC_MON_MOVE_TUTOR", text):
            found += re.findall(r"setvar VAR_0x8005, (MOVE_[A-Z_]*)", text)
        tutors.update(m for m in (move_of(c) for c in found) if m)
    learnables = load(ROM / "src/data/pokemon/all_learnables.json")
    egg_src = (ROM / "src/data/pokemon/egg_moves.h").read_text(encoding="utf-8")
    eggs = {name: [m for m in (move_of(c) for c in re.findall(r"MOVE_\w+", body)) if m]
            for name, body in re.findall(r"static const u16 (\w+)\[\] = \{(.*?)\};", egg_src, re.S)}
    return machines, tutors, learnables, eggs


def teachable(const, teaching, learnables, machines, tutors):
    """CT/CS et tuteurs d'une espèce, comme tools/learnset_helpers/make_teachables.py du jeu : (ct, tuteur)."""
    rules = load(ROM / "src/data/pokemon/special_movesets.json")
    ids = lambda consts: {m for m in (move_of(c) for c in consts) if m}
    if teaching == "ALL_TEACHABLES":
        can = (set(machines) | tutors) - ids(rules["signatureTeachables"])
    else:
        # Copie, Retour, Puissance Cachée… : tout le monde les apprend, sauf les espèces fermées aux CT (Métamorph).
        can = ids(learnables.get(const, [])) | (set() if teaching == "TM_ILLITERATE" else ids(rules["universalMoves"]))
    return sorted(can & set(machines), key=lambda m: machines[m]), sorted(can & tutors - set(machines))


def macro_teaching():
    """Règle CT des espèces écrites avec une macro (Zarbi, Lépidonille), que parse_families ne voit pas."""
    out = {}
    for f in (ROM / "src/data/pokemon/species_info").glob("gen_*_families.h"):
        for rule, name in re.findall(r"\.teachingType\s*=\s*(\w+),[ \t]*\\\n(?:[^\n]*\\\n){0,3}?\s*\.teachableLearnset\s*=\s*s(\w+)TeachableLearnset",
                                     f.read_text(encoding="utf-8")):
            out[name.upper()] = rule
    return out


def special_moves():
    """Attaques qu'aucune liste du jeu ne donne : {numéro: [[attaque, explication], ...]}."""
    out = defaultdict(list)
    code = (ROM / "src/script_pokemon_util.c").read_text(encoding="utf-8")
    egg = re.search(r"void DonneOeufStinj\(void\)\s*\{(.*?)\n\}", code, re.S).group(1)
    sid = species_of(re.search(r"CreateEgg\(&mon, (SPECIES_\w+)", egg).group(1))[0]
    for const in dict.fromkeys(re.findall(r"GiveMoveToMon\(&mon, (MOVE_\w+)\)", egg)):
        out[sid].append([move_of(const), "Œuf offert par Stinj (Route 117)"])
    care = (ROM / "src/daycare.c").read_text(encoding="utf-8")
    table = re.search(r"sBreedingSpecialMoveItemTable\[\] =\s*\{(.*?)\};", care, re.S).group(1)
    for const, item, move in re.findall(r"\{\s*(SPECIES_\w+),\s*(ITEM_\w+),\s*(MOVE_\w+)\s*\}", table):
        if item in FOUND_ITEMS:
            out[species_of(const)[0]].append([move_of(move), f"Œuf dont un parent tient l'objet {item_of(item)}"])
    return out


def form_moves(learnsets, machines, tutors, learnables, eggsets):
    """Attaques des formes régionales : {« vulpix-alola »: [ids]} (niveau, CT/CS, tuteur, reproduction)."""
    out = {}
    for f in sorted((ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        src = preprocess(f.read_text(encoding="utf-8"))
        for m in re.finditer(r"\n    \[SPECIES_(\w+_(?:ALOLA|GALAR|HISUI|PALDEA)\w*)\]\s*=\s*\{(.*?)\n    \},", src, re.S):
            const, body = m.groups()
            field = lambda name: (re.search(rf"\.{name}\s*=\s*(\w+)", body) or [None, ""])[1]
            tm, tut = teachable(re.sub(r"_(STANDARD|ZEN)$", "", const), field("teachingType"), learnables, machines, tutors)
            ids = {mid for _, mid in learnsets.get(field("levelUpLearnset"), [])} | set(tm) | set(tut)
            key = const.lower().replace("_", "-")
            out[key] = (ids, eggsets.get(field("eggMoveLearnset"), []))
    return out


def rom_forms():
    """Formes obtenables dans la ROM : Méga, Primo et formes régionales, celles des rencontres et des scripts, puis
    leurs évolutions (hors conditions « dans une autre région » et objets que rien ne donne) et les Œufs de tout
    ce qui s'obtient (Ixon pond un Zigzaton de Galar). Clés PokeAPI : « golem-alola »."""
    pat = re.compile(r"SPECIES_([A-Z0-9_]+?_(?:ALOLA|GALAR|HISUI|PALDEA)[A-Z_]*)")
    files = [ROM / "src/data/wild_encounters.json", ROM / "src/data/ou_trouver.h"]
    files += list((ROM / "data/scripts").glob("*.inc")) + list((ROM / "data/maps").glob("*/scripts.inc"))
    found = set()
    for f in files:
        found.update(pat.findall(f.read_text(encoding="utf-8", errors="replace")))
    # Évolutions : [SPECIES_X] = { ... .evolutions = EVOLUTION({EVO_.., .., SPECIES_Y, CONDITIONS(..)}, ...) }
    evo, parent = defaultdict(set), {}
    for f in sorted((ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        src = preprocess(f.read_text(encoding="utf-8"))
        for m in re.finditer(r"\n    \[SPECIES_(\w+)\]\s*=\s*\{(.*?)\n    \},", src, re.S):
            ev = re.search(r"\.evolutions\s*=\s*EVOLUTION\((.*?)\),\s*(?:\n|$)", m.group(2), re.S)
            if not ev:
                continue
            for e in split_top(ev.group(1)):
                tgt = re.search(r"SPECIES_(\w+)", e)
                region = re.search(r"IF_REGION,\s*(REGION_\w+)", e)
                if tgt and tgt.group(1) not in parent:  # comme GetEggSpecies : la première espèce trouvée
                    parent[tgt.group(1)] = m.group(1)
                items = set(re.findall(r"\bITEM_(?!COUNT\b)\w+", e))
                if tgt and not (region and "HOENN" not in region.group(1) and region.group(1) not in EVO_REGIONS) and items <= FOUND_ITEMS:
                    evo[m.group(1)].add(tgt.group(1))
                    if pat.fullmatch("SPECIES_" + tgt.group(1)) and not pat.fullmatch("SPECIES_" + m.group(1)):
                        found.add(tgt.group(1))  # évolution d'une forme de base (Mime Jr. -> M. Mime de Galar)
    # Œufs : ancêtre régional d'une forme obtenable, ou d'une espèce sans forme (toutes sont obtenables).
    for t in [*found, *(t for t in parent if not pat.fullmatch("SPECIES_" + t) and "GMAX" not in t)]:
        while t in parent:
            t = parent[t]
        if pat.fullmatch("SPECIES_" + t):
            found.add(t)
    todo = list(found)
    while todo:
        for t in evo.get(todo.pop(), ()):
            if pat.fullmatch("SPECIES_" + t) and t not in found:
                found.add(t); todo.append(t)
    # Méga-Évolutions et Primo-Résurgences dont le jeu donne la gemme ou l'orbe.
    table = (ROM / "src/data/pokemon/form_change_tables.h").read_text(encoding="utf-8")
    for form, item in re.findall(r"\{FORM_CHANGE_(?:BATTLE_MEGA_EVOLUTION_ITEM|BATTLE_PRIMAL_REVERSION)\s*,\s*SPECIES_(\w+)\s*,\s*(ITEM_\w+)", table):
        if item in FOUND_ITEMS:
            found.add(re.sub(r"^MEOWSTIC_([MF])_", lambda m: f"MEOWSTIC_{'MALE' if m[1] == 'M' else 'FEMALE'}_", form))
    # PokeAPI : « tauros-paldea-combat-breed ».
    return {re.sub(r"^(tauros-paldea-\w+)$", r"\1-breed", c.lower().replace("_", "-")) for c in found}


def parse_learnsets():
    src = (ROM / "src/data/pokemon/level_up_learnsets/gen_9.h").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r"(\w+LevelUpLearnset)\[\]\s*=\s*\{(.*?)\};", src, re.S):
        moves = []
        for lv, mv in re.findall(r"LEVEL_UP_MOVE\(\s*(\d+)\s*,\s*(MOVE_\w+)\)", m.group(2)):
            mid = move_of(mv)
            if mid:
                moves.append([int(lv), mid])
        out[m.group(1)] = moves
    return out


# ---------------------------------------------------------------- lieux d'apparition
METHODS = {"Herbes": "walk", "Grotte": "walk", "Bâtiment": "walk", "Surf": "surf",
           "Plongée (algues)": "stinj-dive", "Éclate-Roc": "rock-smash", "Canne": "old-rod",
           "Super Canne": "good-rod", "Méga Canne": "super-rod", "Canne (toutes)": "stinj-all-rods",
           "Œuf (cadeau)": "stinj-egg", "Cadeau": "stinj-gift", "Rencontre unique": "stinj-static",
           "Échange": "stinj-trade", "Apparition massive (télé)": "stinj-outbreak",
           "Pokémon errant": "stinj-roaming", "Ultra-Brèche (1 Pokémon par visite)": "stinj-breche"}
METHOD_NAMES = {"stinj-dive": "En plongée, dans les algues", "stinj-all-rods": "En pêchant (toutes les cannes)",
                "stinj-egg": "Œuf offert", "stinj-gift": "Cadeau", "stinj-static": "Rencontre unique",
                "stinj-trade": "Échange", "stinj-outbreak": "Apparition massive (annoncée à la télé)",
                "stinj-roaming": "Pokémon errant", "stinj-breche": "Ultra-Brèche (1 Pokémon par visite)"}


def apparition_rows(area_id):
    """Lit les données d'apparition fournies avec la ROM (scripts/stinj/apparitions.json,
    générées par genere_donnees.py dans le dépôt du jeu)."""
    rows = defaultdict(list)
    for a in load(Path(__file__).parent / "stinj" / "apparitions.json"):
        sp = species_of(a["espece_id"])
        sid = a["num"]
        method = METHODS.get(a["methode"], "stinj-static")
        groix_zone = a["region"] == "Groix" and all(
            z.strip().replace("Melite", "Mélite") in GROIX_PARTS.values() for z in a["zone"].split(",") if z.strip())
        base = [c for c in (sp[1] if sp else "", "" if groix_zone else a["zone"], a["condition"], a["remarque"]) if c]
        by_loc = {}
        for m in a["cartes"].split("|"):
            name = BYID.get(m)
            if not name:
                continue
            area = area_id(name)
            if area is None:
                continue
            loc = (area_id.locs["areas"][str(area)][0])
            # Groix : les routes regroupent plusieurs secteurs ; on garde le nom du secteur de chaque carte.
            part = GROIX_PARTS.get(name[len("Groix"):]) if groix_zone and name.startswith("Groix") else None
            entry = by_loc.setdefault(loc, [area, []])
            if part and part not in entry[1]:
                entry[1].append(part)
        t = a["taux"]
        chance = 100 if t is None else (round(t) if t >= 10 or t == int(t) else round(t, 1))
        for area, parts in by_loc.values():
            conds = ([", ".join(parts)] if parts else []) + base
            rows[sid].append([area, method, a["niveau_min"] or 0, a["niveau_max"] or 0, chance, conds])
    return rows


# ---------------------------------------------------------------- sans lieu : évolution ou Œuf
# Évolutions écrites avec des macros, que parse_evolution ne lit pas : présentes dans la ROM.
MACRO_EVOS = {(670, 671)}  # Florges
if any(f"ITEM_{x}_SWEET" in FOUND_ITEMS for x in ("STRAWBERRY", "BERRY", "LOVE", "STAR", "CLOVER", "FLOWER", "RIBBON")):
    MACRO_EVOS.add((868, 869))  # Charmilly : Crèmy doit tenir une sucrerie


def family_links(tree):
    """{évolution: (parent, possible dans la ROM, objet introuvable)} pour un arbre d'évolution déjà complété par add_evos."""
    out = {}
    for c in tree["to"]:
        rom = [d for d in c["d"] if d.get("vg") == KEY]
        possible = (tree["s"], c["s"]) in MACRO_EVOS or any(d["t"] != "none" and "no" not in d for d in rom)
        out[c["s"]] = (tree["s"], possible, next((d["no"] for d in rom if "no" in d), ""))
        out.update(family_links(c))
    return out


def how_to_get(sid, tree, wild, breed):
    """Espèce sans lieu -> {"path": [départ, ..., espèce], "from": espèce à capturer, "egg": 1 si le départ
    sort d'un Œuf, "rows": lieux de « from »}, ou {"none": [parent, évolution, objet introuvable]} si une étape est impossible."""
    links = family_links(tree)
    path = [sid]
    while path[0] not in wild and path[0] in links:
        parent, possible, item = links[path[0]]
        if not possible:
            return {"none": [parent, path[0], item]}
        path.insert(0, parent)
    if path[0] in wild:
        return {"path": path, "from": path[0], "rows": wild[path[0]]}
    # Aucun ancêtre dans la nature : l'Œuf d'une évolution qu'on peut capturer (et qui peut pondre).
    after = [s for s in links if s in wild and "no-eggs" not in breed(s)]
    near = [s for s in after if s in (c for c, (p, *_) in links.items() if p == sid)]
    if not after:
        raise SystemExit(f"aucun moyen d'obtenir l'espèce n° {sid}")
    return {"path": path, "egg": 1, "from": (near or after)[0], "rows": wild[(near or after)[0]]}


# ---------------------------------------------------------------- assemblage
def main():
    index = load(DATA / "index.json")
    locs = load(DATA / "locations.json")
    key_to_loc = {v[2]: int(k) for k, v in locs["locations"].items() if int(k) < LOC_BASE}

    # Nettoyage d'un passage précédent.
    index["versions"] = [v for v in index["versions"] if v["key"] != KEY]
    index["versionGroups"].pop(KEY, None)
    locs["locations"] = {k: v for k, v in locs["locations"].items() if int(k) < LOC_BASE}
    locs["areas"] = {k: v for k, v in locs["areas"].items() if int(k) < LOC_BASE}
    locs["byVersion"].pop(KEY, None)

    vg_id = max(index["versionGroups"].values()) + 1000
    index["versionGroups"][KEY] = vg_id
    index["versions"].insert(0, {"id": 9000, "key": KEY, "name": NAME, "vg": KEY, "gen": 9, "order": 9999,
                                 "regions": ["hoenn", "groix", "svalbard", "hawaii", "rapanui"], "custom": True,
                                 "shiny": SHINY})
    index["regions"].update(REGION_NAMES)
    index["methods"].update(METHOD_NAMES)
    for s in index["species"]:
        if vg_id not in s[5]:
            s[5].append(vg_id)  # les 1 025 Pokémon sont obtenables dans la ROM

    # Lieux et zones.
    new_loc = {}
    areas = {}
    ids = load(IDS_FILE)
    next_id = [max([LOC_BASE, *ids["lieux"].values(), *ids["zones"].values()])]

    def number(kind, key):
        if key not in ids[kind]:
            next_id[0] += 1
            ids[kind][key] = next_id[0]
        return ids[kind][key]

    def loc_id(region, key, name):
        if key in key_to_loc and name is None:
            return key_to_loc[key]
        if key not in new_loc:
            new_loc[key] = number("lieux", key)
            locs["locations"][str(new_loc[key])] = [name or key, region, key]
        return new_loc[key]

    def area_id(mapname):
        region, key, name, sub = place_of(mapname)
        lid = loc_id(region, key, name)
        k = (lid, sub)
        if k not in areas:
            areas[k] = number("zones", f"{key}/{sub}")
            locs["areas"][str(areas[k])] = [lid, sub]
        return areas[k]

    area_id.locs = locs
    wild = apparition_rows(area_id)
    with open(IDS_FILE, "w", encoding="utf-8") as f:
        json.dump(ids, f, ensure_ascii=False, indent=1)
    howto = {e["num"]: e["obtention_sans_apparition"] for e in load(Path(__file__).parent / "stinj" / "especes.json")
             if e["obtention_sans_apparition"]}
    learnset_of, evos, infos = parse_families()
    learnsets = parse_learnsets()
    machines, tutors, learnables, eggsets = parse_teachables()
    forms_in_rom = rom_forms()
    special = special_moves()
    macro_rule = macro_teaching()
    forms_mv = form_moves(learnsets, machines, tutors, learnables, eggsets)

    # Fiches.
    used = set()
    nowhere = []
    used_moves = set()
    for s in index["species"]:
        sid = s[0]
        path = DATA / "pokemon" / f"{sid}.json"
        p = load(path)
        rows = wild.get(sid, [])
        if rows:
            p["enc"][KEY] = rows
            used.update(locs["areas"][str(r[0])][0] for r in rows)
        else:
            p["enc"].pop(KEY, None)
        ls = learnsets.get(learnset_of.get(sid, "")) or learnsets.get(
            "s" + "".join(w.capitalize() for w in IDENT[sid].split("_")) + "LevelUpLearnset")
        if ls:
            p["moves"][KEY] = ls
        else:
            p["moves"].pop(KEY, None)
        if p.get("evo"):
            add_evos(p["evo"], evos)
        p.pop("howto", None)
        p.pop("get", None)
        if not rows:
            get = how_to_get(sid, p["evo"], wild, lambda s: infos[s]["breed"][3] or [])
            p["get"] = {KEY: get}
            p["howto"] = {KEY: "non trouvé" if "none" in get else howto[sid]}
            if "none" in get:
                nowhere.append(f"{s[1]} ({get['none'][2] or 'évolution impossible'})")
        for f in p.get("forms", []):
            f["vgs"] = [v for v in f["vgs"] if v != KEY] + ([KEY] if f["k"] in forms_in_rom else [])
            f.get("mv", {}).pop(KEY, None)
            if f["k"] in forms_in_rom and f["kind"] in ("alola", "galar", "hisui", "paldea"):
                ids, egg = forms_mv[re.sub(r"-breed$", "", f["k"])]
                f.setdefault("mv", {})[KEY] = sorted(ids | set(egg))
                used_moves.update(f["mv"][KEY])
        # CT/CS, tuteurs, attaques Œuf de la ROM.
        info = infos.get(sid, {})
        rule = macro_rule.get(IDENT[sid]) or info.get("teaching", "DEFAULT_LEARNING")
        tm, tut = teachable(IDENT[sid], rule, learnables, machines, tutors)
        if special.get(sid):
            p.setdefault("special", {})[KEY] = special[sid]
        else:
            p.get("special", {}).pop(KEY, None)
        eggset = info.get("eggset")
        if not eggset and p.get("evo"):
            eggset = infos.get(p["evo"]["s"], {}).get("eggset")  # attaques Œuf de la base de la famille
        egg = eggsets.get(eggset or "", [])
        for field, val in (("tm", tm), ("tutor", tut), ("egg", egg)):
            if val:
                p[field][KEY] = val
            else:
                p[field].pop(KEY, None)
        used_moves.update(tm + tut + egg + [mid for _, mid in ls or []] + [mid for mid, _ in special.get(sid, [])])
        # Ce qui diffère de PokeAPI dans la ROM (types, talents, élevage).
        rom = {}
        info = infos.get(sid, {})
        if info.get("types") and info["types"] != p["types"]:
            rom["types"] = info["types"]
        if info.get("abil") and info["abil"] != p["abil"]:
            rom["abil"] = info["abil"]
        if info.get("breed"):
            b = [new if new is not None else old for new, old in zip(info["breed"], p["breed"])]
            if b[3] and set(b[3]) == set(p["breed"][3]):
                b[3] = p["breed"][3]  # même groupes d'Œufs, ordre de PokeAPI
            if b != p["breed"]:
                rom["breed"] = b
        if rom:
            p.setdefault("custom", {})[KEY] = rom
        else:
            p.pop("custom", None)
        dump(path, p)
    locs["byVersion"][KEY] = sorted(used)
    # Noms affichés par le jeu, quand ils diffèrent du nom officiel : « Site Météore » s'y appelle « Chutes Météore ».
    alias = defaultdict(list)
    for mapname in MAPJ:
        region, key, name, _ = place_of(mapname)
        sec = SECTIONS.get(MAPJ[mapname]["region_map_section"], {}).get("name")
        if region != "hoenn" or name is not None or not sec or key not in key_to_loc or key_to_loc[key] not in used:
            continue
        said = nice(sec)
        if said.lower() != locs["locations"][str(key_to_loc[key])][0].lower() and said not in alias[key_to_loc[key]]:
            alias[key_to_loc[key]].append(said)
    locs["romNames"] = {str(k): " / ".join(v) for k, v in sorted(alias.items()) if v}
    dump(DATA / "index.json", index)
    dump(DATA / "locations.json", locs)
    mach = load(DATA / "machines.json")
    mach[KEY] = {str(k): v for k, v in machines.items()}
    dump(DATA / "machines.json", mach)
    # Attaques de la ROM absentes de moves.json (rangées sous d'autres jeux dans PokeAPI).
    moves_json = load(DATA / "moves.json")
    move_desc = load(DATA / "move_desc.json")
    for mid in used_moves:
        if str(mid) not in moves_json:
            m = load(API / "move" / str(mid) / "index.json")
            moves_json[str(mid)] = [fr_name(m), m["type"]["name"], m["power"], m["accuracy"], m["pp"],
                                    m["damage_class"]["name"] if m["damage_class"] else None]
        if str(mid) not in move_desc:
            m = load(API / "move" / str(mid) / "index.json")
            flavor = [f for f in m["flavor_text_entries"] if f["language"]["name"] == "fr"]
            gen = "i ii iii iv v vi vii viii ix".split().index(m["generation"]["name"].split("-")[1]) + 1
            move_desc[str(mid)] = [" ".join(flavor[-1]["flavor_text"].split()) if flavor else "", gen]
    dump(DATA / "moves.json", moves_json)
    dump(DATA / "move_desc.json", move_desc)

    # Cartes des îles.
    geo = island_maps()
    by_region = defaultdict(list)
    cells = defaultdict(list)  # carte du jeu de chaque case (voir build_rom_map.py)
    for n, j in MAPJ.items():
        region = island_of(n)
        if not region:
            continue
        _, key, name, _ = place_of(n)
        if key not in new_loc:
            continue
        g = geo[region]
        if n in g["rects"]:
            by_region[(region, key)].append(("r", g["rects"][n]))
            cells[key].append(n)
        elif n in g["doors"]:
            by_region[(region, key)].append(("p", g["doors"][n]))
        elif n in NEAR:  # accès par un script (téléphérique, Brèche) : à côté de la carte voisine
            m = NEAR[n]
            pt = g["doors"].get(m)
            if not pt and m in g["rects"]:
                r = g["rects"][m]
                pt = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
            if pt:
                by_region[(region, key)].append(("p", pt))
    maps = {r: [] for r in SEEDS}
    for (region, key), shapes in by_region.items():
        boxes = [[round(v, 1) for v in s] for t, s in shapes if t == "r"]
        pts = [s for t, s in shapes if t == "p"]
        node = {"k": key, "t": "city" if key.endswith(("tudy", "locmaria", "longyearbyen", "hilo", "hanga-roa"))
                else "route"}
        if boxes:
            node["c"] = boxes
            node["m"] = cells[key]
            cx = sum((b[0] + b[2]) / 2 for b in boxes) / len(boxes)
            cy = sum((b[1] + b[3]) / 2 for b in boxes) / len(boxes)
            node["p"] = [round(cx, 1), round(cy, 1)]
        else:
            node["p"] = [round(pts[0][0], 1), round(pts[0][1], 1)]
            node["t"] = "place"
        maps[region].append(node)
    for region, nodes in maps.items():
        g = geo[region]
        dump(DATA / "maps" / f"{region}.json", {
            "img": {"src": f"assets/maps/{region}.png", "w": g["w"], "h": g["h"], "local": True,
                    "credit": f"{REGION_NAMES[region]} (Émeraude Stinj), rendu depuis la ROM"},
            "nodes": nodes})
    regions = sorted(p.stem for p in (DATA / "maps").glob("*.json") if p.stem != "index")
    dump(DATA / "maps" / "index.json", regions)
    print(f"{len(wild)} espèces avec un lieu, {len(howto)} par évolution ou Œuf, "
          f"{sum(1 for s in index['species'] if KEY in load(DATA / 'pokemon' / f'{s[0]}.json')['moves'])} listes d'attaques, "
          f"{len(evos)} évolutions, {len(new_loc)} lieux propres à la ROM")
    print("Introuvables dans la ROM :", ", ".join(nowhere) or "aucun")


# Si aucune condition n'est lue dans la ROM pour ces espèces, leur évolution ne peut pas s'y faire : une région que le jeu n'a pas
# (IF_REGION Galar pour M. Glaquette, Hisui pour Ursaking), ou une sucrerie que rien ne donne (Charmilly).
IMPOSSIBLE_EVOS = {866: {}, 901: {}, 869: {"no": "Fraise en Sucre ou autre sucrerie"}}


# Évolutions que parse_evolution ne lit pas : écrites dans une macro, ou réservées à une forme non régionale.
FIXED_EVOS = {
    670: {"t": "level-up", "min_level": 19},
    671: {"t": "use-item", "item": "Pierre Éclat"},
    902: {"t": "other", "note": "Bargantua Motif Blanc seulement (Œuf de Paragruel), après 294 PV de dégâts de recul"},
}


def add_evos(node, evos):
    """Ajoute à l'arbre PokeAPI les conditions d'évolution de la ROM."""
    rom = dict()
    for tgt, d in evos.get(node["s"], []):
        rom.setdefault(tgt, []).append(d)
    for child in node["to"]:
        # Aucune condition possible (ex. réservée à la région de Hisui) et pas une forme régionale : on le dit.
        found = rom.get(child["s"], [])
        if not found and child["s"] in IMPOSSIBLE_EVOS and (node["s"], child["s"]) not in MACRO_EVOS:
            found = [{"vg": KEY, "t": "none", **IMPOSSIBLE_EVOS[child["s"]]}]
        if not found and child["s"] == 869:  # 63 conditions (sucrerie, heure, sens) dans une macro : résumées
            found = [{"vg": KEY, "t": "spin", "note": "en tenant une sucrerie (Fraise en Sucre, Baie en Sucre…)"}]
        if not found and child["s"] in FIXED_EVOS:
            found = [{"vg": KEY, **FIXED_EVOS[child["s"]]}]
        child["d"] = [d for d in child["d"] if d.get("vg") != KEY] + found
        add_evos(child, evos)


if __name__ == "__main__":
    main()
