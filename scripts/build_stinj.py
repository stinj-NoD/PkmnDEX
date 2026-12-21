#!/usr/bin/env python3
"""Ajoute au Pokédex le jeu « Émeraude Stinj », la ROM perso de Stinj
(dépôt privé stinj-NoD/PkmnEmeraude, basé sur pokeemerald-expansion).

Usage : python3 scripts/build_stinj.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer APRÈS build_data.py et build_maps.py : le script complète data/index.json,
data/locations.json et data/pokemon/*.json, et crée les cartes des îles d'après-Ligue
(Groix, Svalbard, Hawaï), rendues à partir des vraies cartes du jeu. Il peut être
relancé : les anciennes données du jeu sont d'abord retirées.

Lu dans la ROM :
- rencontres sauvages : src/data/wild_encounters.json (cartes de Kanto ignorées) ;
- cadeaux, Œufs et rencontres uniques : src/data/ou_trouver.h ;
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
LOC_BASE = 900000  # identifiants des lieux et zones propres à la ROM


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
            return SPECIES[base], note
    return None


def move_of(const):
    n = const.replace("MOVE_", "")
    n = MOVE_FIX.get(n, n)
    return MOVES.get(n) or MOVES.get(n.replace("_", ""))


def item_of(const):
    n = const.replace("ITEM_", "")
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

ISLANDS = {"Groix": "groix", "GrotteGroix": "groix", "Svalbard": "svalbard", "Hawaii": "hawaii"}
REGION_NAMES = {"groix": "Île de Groix", "svalbard": "Svalbard", "hawaii": "Hawaï"}
SEEDS = {"groix": "GroixPortTudy", "svalbard": "SvalbardLongyearbyen", "hawaii": "HawaiiHilo"}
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
def parse_families():
    learnset_of, evos = {}, {}
    for f in sorted((ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        src = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\n    \[(SPECIES_\w+)\]\s*=\s*\{(.*?)\n    \},", src, re.S):
            const, body = m.groups()
            sp = species_of(const)
            if not sp or sp[1]:
                continue  # formes : on garde la forme de base
            base = const.replace("SPECIES_", "")
            if not any(base == k for k in SPECIES):
                # SPECIES_DEOXYS_NORMAL etc. : forme par défaut acceptée si pas encore vue
                if sp[0] in learnset_of:
                    continue
            ls = re.search(r"\.levelUpLearnset\s*=\s*(\w+)", body)
            if ls:
                learnset_of.setdefault(sp[0], ls.group(1))
            ev = re.search(r"\.evolutions\s*=\s*EVOLUTION\((.*?)\),\s*(?:\n|$)", body, re.S)
            if ev and sp[0] not in evos:
                evos[sp[0]] = parse_evolution(ev.group(1))
    return learnset_of, evos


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


TIME = {"TIME_DAY": "day", "TIME_NIGHT": "night", "TIME_EVENING": "dusk", "TIME_MORNING": "day"}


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
            elif k == "IF_IN_MAPSEC":
                notes.append("à " + nice(SECTIONS.get(v, {}).get("name", v[7:])))
            elif k == "IF_NOT_REGION" or k == "IF_REGION":
                return_none = k == "IF_REGION" and "HOENN" not in v
                if return_none:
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
                notes.append("avec un Pokémon de type " + v.replace("TYPE_", "").lower() + " dans l'équipe")
            elif k == "IF_KNOWS_MOVE_TYPE":
                notes.append("en connaissant une attaque de type " + v.replace("TYPE_", "").lower())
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
                notes.append("après avoir vaincu 3 Scalpereur tenant un Cœur de Roi")
            else:
                notes.append(k.replace("IF_", "").replace("_", " ").lower())
        if d is None:
            continue
        if notes:
            d["note"] = ", ".join(notes)
        out.append((tgt[0], d))
    return out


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


# ---------------------------------------------------------------- rencontres
SLOT_RATES = {"land_mons": [20, 20, 10, 10, 10, 10, 5, 5, 4, 4, 1, 1], "water_mons": [60, 30, 5, 4, 1],
              "rock_smash_mons": [60, 30, 5, 4, 1], "fishing_mons": [70, 30, 60, 20, 20, 40, 40, 15, 4, 1]}
FISH = [("old-rod", 0, 2), ("good-rod", 2, 5), ("super-rod", 5, 10)]
LAND_METHOD = {True: "walk"}


def wild_rows(place_ids):
    """-> {espèce: [[zone, méthode, min, max, %, conditions]]}"""
    groups = load(ROM / "src/data/wild_encounters.json")["wild_encounter_groups"]
    head = next(g for g in groups if g["label"] == "gWildMonHeaders")
    for f in head["fields"]:
        SLOT_RATES[f["type"]] = f["encounter_rates"]
    rows = defaultdict(list)
    for e in head["encounters"]:
        name = BYID.get(e["map"])
        if not name or MAPJ[name].get("region") != "REGION_HOENN":
            continue  # cartes de Kanto présentes dans les tables mais inaccessibles
        area = place_ids(name)
        if area is None:
            continue
        for field, data in e.items():
            if not field.endswith("_mons"):
                continue
            mons = data["mons"]
            rates = SLOT_RATES[field]
            if field == "fishing_mons":
                slices = [(m, a, b) for m, a, b in FISH]
            else:
                method = {"land_mons": "walk", "water_mons": "surf", "rock_smash_mons": "rock-smash"}[field]
                slices = [(method, 0, len(mons))]
            for method, a, b in slices:
                acc = {}
                total = sum(rates[a:b])
                for i in range(a, min(b, len(mons))):
                    mon = mons[i]
                    sp = species_of(mon["species"])
                    if not sp:
                        continue
                    k = (sp[0], sp[1])
                    lo, hi, ch = acc.get(k, (99, 0, 0))
                    acc[k] = (min(lo, mon["min_level"]), max(hi, mon["max_level"]), ch + rates[i] * 100 / total)
                for (sid, note), (lo, hi, ch) in acc.items():
                    rows[sid].append([area, method, lo, hi, round(ch), [note] if note else []])
    return rows


def special_rows(find_area):
    """Cadeaux, Œufs et rencontres uniques (src/data/ou_trouver.h)."""
    src = (ROM / "src/data/ou_trouver.h").read_text(encoding="utf-8")
    rows = defaultdict(list)
    for const, text in re.findall(r"\{(SPECIES_\w+),\s*COMPOUND_STRING\(\"(.*?)\"\)\}", src):
        sp = species_of(const)
        if not sp:
            continue
        text = text.replace("\\n", " ")
        method = "stinj-egg" if "Œuf" in text else "stinj-gift" if "Cadeau" in text else "stinj-static"
        area = None
        for cand in re.findall(r"[A-ZÀ-Ý][A-ZÀ-Ý0-9'. -]{2,}", text):
            area = find_area(cand.strip(" .-"))
            if area is not None:
                break
        if area is None and "Seko" in text:
            area = find_area("BOURG-EN-VOL")  # le laboratoire du Prof. Seko
        plain = re.fullmatch(r"Rencontre unique : [^()]*", text)
        note = "" if plain and area is not None else text
        if area is None:
            area = find_area(None)
        rows[sp[0]].append([area, method, 0, 0, 100, [note.strip()] if note else []])
    return rows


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
                                 "regions": ["hoenn", "groix", "svalbard", "hawaii"], "custom": True})
    index["regions"].update(REGION_NAMES)
    index["methods"].update({"stinj-gift": "Cadeau", "stinj-egg": "Œuf offert", "stinj-static": "Rencontre unique"})
    for s in index["species"]:
        if vg_id not in s[5]:
            s[5].append(vg_id)  # les 1 025 Pokémon sont obtenables dans la ROM

    # Lieux et zones.
    new_loc = {}
    areas = {}
    next_id = [LOC_BASE]

    def loc_id(region, key, name):
        if key in key_to_loc and name is None:
            return key_to_loc[key]
        if key not in new_loc:
            next_id[0] += 1
            new_loc[key] = next_id[0]
            locs["locations"][str(next_id[0])] = [name or key, region, key]
        return new_loc[key]

    def area_id(mapname):
        region, key, name, sub = place_of(mapname)
        lid = loc_id(region, key, name)
        k = (lid, sub)
        if k not in areas:
            next_id[0] += 1
            areas[k] = next_id[0]
            locs["areas"][str(next_id[0])] = [lid, sub]
        return areas[k]

    sec_by_name = {}
    for n, j in MAPJ.items():
        if j.get("region") == "REGION_HOENN":
            nm = SECTIONS.get(j["region_map_section"], {}).get("name")
            if nm:
                sec_by_name.setdefault(nm.upper(), n)
    other = [None]

    def find_area(where):
        if where is None:
            if other[0] is None:
                other[0] = loc_id("hoenn", "stinj-autre", "Autre (voir la note)")
                next_id[0] += 1
                locs["areas"][str(next_id[0])] = [other[0], ""]
                other[0] = next_id[0]
            return other[0]
        w = where.split("(")[0].strip().upper()
        for nm, n in sec_by_name.items():
            if nm and (w == nm or w.startswith(nm) or nm in w):
                return area_id(n)
        return None

    wild = wild_rows(area_id)
    special = special_rows(find_area)
    learnset_of, evos = parse_families()
    learnsets = parse_learnsets()

    # Fiches.
    used = set()
    for s in index["species"]:
        sid = s[0]
        path = DATA / "pokemon" / f"{sid}.json"
        p = load(path)
        rows = wild.get(sid, []) + special.get(sid, [])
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
        dump(path, p)
    locs["byVersion"][KEY] = sorted(used)
    dump(DATA / "index.json", index)
    dump(DATA / "locations.json", locs)

    # Cartes des îles.
    geo = island_maps()
    by_region = defaultdict(list)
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
        node = {"k": key, "t": "city" if len(boxes) == 1 and key.endswith(("tudy", "locmaria", "longyearbyen", "hilo"))
                else "route"}
        if boxes:
            node["c"] = boxes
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
    print(f"{len(wild)} espèces sauvages, {len(special)} avec cadeau/rencontre unique, "
          f"{sum(1 for s in index['species'] if KEY in load(DATA / 'pokemon' / f'{s[0]}.json')['moves'])} listes d'attaques, "
          f"{len(evos)} évolutions, {len(new_loc)} lieux propres à la ROM")


def add_evos(node, evos):
    """Ajoute à l'arbre PokeAPI les conditions d'évolution de la ROM."""
    rom = dict()
    for tgt, d in evos.get(node["s"], []):
        rom.setdefault(tgt, []).append(d)
    for child in node["to"]:
        child["d"] = [d for d in child["d"] if d.get("vg") != KEY] + rom.get(child["s"], [])
        add_evos(child, evos)


if __name__ == "__main__":
    main()
