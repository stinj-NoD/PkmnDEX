#!/usr/bin/env python3
"""Génère les cartes de région (data/maps/<région>.json).

Les positions viennent des données de carte des jeux, publiées par les projets
de rétro-ingénierie pret (pokefirered, pokeemerald, pokecrystal, pokeplatinum).
On n'utilise que des coordonnées : le dessin est fait par le site lui-même.
Les régions sans telles données sont décrites à la main dans scripts/maps/*.json.

Usage : python3 scripts/build_maps.py   (télécharge les sources depuis GitHub)

Format de sortie : {"panels": [{"name": str, "nodes": [noeud, ...]}]}
noeud = {"k": clé de lieu PokeAPI, "t": "city"|"route"|"water"|"place",
         puis une forme : "r": [x, y, l, h] | "c": [[x, y], ...] | "l": [[x, y], ...] | "p": [x, y]}
"""
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "maps"
PRET = "https://raw.githubusercontent.com/pret"
LOCS = json.load(open(ROOT / "data" / "locations.json", encoding="utf-8"))["locations"]
KEYS = {v[2] for v in LOCS.values()}


def fetch(url):
    with urllib.request.urlopen(url) as r:
        return r.read().decode("utf-8")


def key_for(name, region, overrides):
    """Trouve la clé PokeAPI d'un lieu à partir de son nom dans les données du jeu."""
    n = name.lower().replace("_", "-")
    if n in overrides:
        return overrides[n]
    for cand in (n, f"{region}-{n}", n.replace("route-", f"{region}-route-"),
                 n.replace("route-", f"{region}-sea-route-")):
        if cand in KEYS:
            return cand
    return None


CITY_EXTRA = {"postwick", "wedgehurst", "motostoke", "turffield", "hulbury", "hammerlocke", "stow-on-side", "ballonlea",
              "circhester", "spikemuth", "wyndon", "freezington", "seafolk-village", "tapu-village", "black-city"}
WATER_EXTRA = {"unova-route-17", "unova-route-21"}
ISLAND_TOWNS = {"cinnabar-island", "one-island", "two-island", "three-island", "four-island", "five-island",
                "six-island", "seven-island"}


def kind_for(key, w=1, h=1, water=()):
    if "sea-route" in key or key in water or key in WATER_EXTRA:
        return "water"
    if "route" in key:
        return "route"
    if key.endswith(("-city", "-town")) or key in ISLAND_TOWNS or key in CITY_EXTRA:
        return "city"
    return "place"


def rect_node(key, x, y, w, h, water=()):
    t = kind_for(key, w, h, water)
    if t == "place":
        return {"k": key, "t": t, "p": [x + w / 2 - 0.5, y + h / 2 - 0.5]}
    if t in ("route", "water") and min(w, h) == 1 and max(w, h) > 1:
        return {"k": key, "t": t, "l": [[x, y], [x + w - 1, y + h - 1]]}
    return {"k": key, "t": t, "r": [x, y, w, h]}


def dump(region, panels):
    OUT.mkdir(parents=True, exist_ok=True)
    for p in panels:
        missing = [n["k"] for n in p["nodes"] if n["k"] not in KEYS]
        assert not missing, (region, missing)
    with open(OUT / f"{region}.json", "w", encoding="utf-8") as f:
        json.dump({"panels": panels}, f, ensure_ascii=False, separators=(",", ":"))
    print(region, sum(len(p["nodes"]) for p in panels), "lieux")


# ---------------------------------------------------------------- Kanto (Rouge Feu / Vert Feuille)
def kanto():
    sections = json.loads(fetch(f"{PRET}/pokefirered/master/src/data/region_map/region_map_sections.json"))["map_sections"]
    over = {"kanto-victory-road": "kanto-victory-road-2", "power-plant": "kanto-power-plant",
            "underground-path": "kanto-underground-path", "s-s-anne": "ss-anne", "altering-cave": "kanto-altering-cave",
            "viapois-chamber": "viapos-chamber"}
    # Lieux sans position dans les données (donjons), placés à la main sur la grille.
    manual = {
        "viridian-forest": (4, 6), "mt-moon": (10, 3), "digletts-cave": (15, 10), "rock-tunnel": (18, 4),
        "kanto-power-plant": (19, 4), "pokemon-tower": (19, 6), "ss-anne": (14, 10), "kanto-underground-path": (13, 7),
        "kanto-safari-zone": (12, 11), "seafoam-islands": (8, 14), "pokemon-mansion": (3, 14),
        "kanto-victory-road-2": (2, 5), "kanto-victory-road-1": (2, 5), "cerulean-cave": (13, 2),
    }
    sevii = {  # îles Sevii : un panneau par carte du jeu
        "Îles 1-2-3": ["one-island", "two-island", "three-island", "kindle-road", "treasure-beach", "cape-brink",
                       "bond-bridge", "three-isle-port", "navel-rock", "birth-island"],
        "Îles 4-5": ["four-island", "five-island", "resort-gorgeous", "water-labyrinth", "five-isle-meadow",
                     "memorial-pillar"],
        "Îles 6-7": ["six-island", "seven-island", "outcast-island", "green-path", "water-path", "ruin-valley",
                     "trainer-tower", "canyon-entrance", "sevault-canyon", "tanoby-ruins"],
    }
    sevii_manual = {
        "Îles 1-2-3": {"mt-ember": (2, 2), "berry-forest": (19, 14)},
        "Îles 4-5": {"icefall-cave": (2, 4), "lost-cave": (17, 9)},
        "Îles 6-7": {"kanto-altering-cave": (17, 4), "pattern-bush": (16, 4), "monean-chamber": (3, 13),
                     "liptoo-chamber": (4, 13), "weepth-chamber": (5, 13), "dilford-chamber": (6, 13),
                     "scufib-chamber": (7, 13), "rixy-chamber": (8, 13), "viapos-chamber": (9, 13)},
    }
    water = {"kanto-route-12", "seafoam-islands"} - {"seafoam-islands"}
    main, panels = [], {name: [] for name in sevii}
    for s in sections:
        if "x" not in s or s["width"] == 0:
            continue
        key = key_for(s["id"][7:], "kanto", over)
        if not key or (s["x"], s["y"]) == (0, 0):
            continue
        node = rect_node(key, s["x"], s["y"], s["width"], s["height"], water)
        target = next((n for n, ks in sevii.items() if key in ks), None)
        (panels[target] if target else main).append(node)
    for key, (x, y) in manual.items():
        main.append({"k": key, "t": "place", "p": [x, y]})
    # Routes 26 à 28 (entre Johto et Kanto) : rattachées à Kanto dans PokeAPI, dessinées sur Johto.
    for name, extra in sevii_manual.items():
        for key, (x, y) in extra.items():
            panels[name].append({"k": key, "t": "place", "p": [x, y]})
    dump("kanto", [{"name": "Kanto", "nodes": main}] + [{"name": n, "nodes": v} for n, v in panels.items()])


# ---------------------------------------------------------------- Hoenn (Émeraude)
def hoenn():
    sections = json.loads(fetch(f"{PRET}/pokeemerald/master/src/data/region_map/region_map_sections.json"))["map_sections"]
    over = {"safari-zone": "hoenn-safari-zone", "battle-frontier": "hoenn-battle-frontier",
            "aqua-hideout": "team-aqua-hideout", "magma-hideout": "magma-hideout", "victory-road": "hoenn-victory-road",
            "altering-cave": "hoenn-altering-cave", "meteor-falls2": None, "fiery-path2": None,
            "jagged-pass2": None, "aqua-hideout-old": None}
    water = {f"hoenn-route-{n}" for n in (105, 106, 107, 108, 109, 122, 124, 125, 126, 127, 128, 129, 130, 131,
                                          132, 133, 134)}
    nodes, seen = [], set()
    for s in sections:
        if "x" not in s or s["id"].startswith("MAPSEC_UNDERWATER"):
            continue
        key = key_for(s["id"][7:], "hoenn", over)
        if not key or key in seen:
            continue
        seen.add(key)
        nodes.append(rect_node(key, s["x"], s["y"], s["width"], s["height"], water))
    # Lieux ajoutés par Rubis Oméga / Saphir Alpha, placés à la main.
    nodes.append({"k": "mossdeep-space-center", "t": "place", "p": [25, 5.5]})
    nodes.append({"k": "sea-mauville", "t": "place", "p": [7, 13.5]})
    # Repaire Magma : même emplacement pour les deux noms de PokeAPI.
    if "team-magma-hideout" not in seen:
        nodes.append({"k": "team-magma-hideout", "t": "place", "p": [6, 3]})
    dump("hoenn", [{"name": "Hoenn", "nodes": nodes}])


# ---------------------------------------------------------------- Johto (Cristal)
def johto():
    src = fetch(f"{PRET}/pokecrystal/master/data/maps/landmarks.asm")
    pts = {}
    for line in src.splitlines():
        parts = line.split()
        if len(parts) == 4 and parts[0] == "landmark":
            x, y, name = int(parts[1].rstrip(",")), int(parts[2].rstrip(",")), parts[3]
            pts.setdefault(name[:-4], (x / 4, y / 4))  # les premières entrées sont Johto
    camel = {
        "NewBarkTown": "new-bark-town", "Route29": "johto-route-29", "CherrygroveCity": "cherrygrove-city",
        "Route30": "johto-route-30", "Route31": "johto-route-31", "VioletCity": "violet-city",
        "SproutTower": "sprout-tower", "Route32": "johto-route-32", "RuinsOfAlph": "ruins-of-alph",
        "UnionCave": "union-cave", "Route33": "johto-route-33", "AzaleaTown": "azalea-town",
        "SlowpokeWell": "slowpoke-well", "IlexForest": "ilex-forest", "Route34": "johto-route-34",
        "GoldenrodCity": "goldenrod-city", "Route35": "johto-route-35", "NationalPark": "national-park",
        "Route36": "johto-route-36", "Route37": "johto-route-37", "EcruteakCity": "ecruteak-city",
        "TinTower": "bell-tower", "BurnedTower": "burned-tower", "Route38": "johto-route-38",
        "Route39": "johto-route-39", "OlivineCity": "olivine-city", "Route40": "johto-sea-route-40",
        "WhirlIslands": "whirl-islands", "Route41": "johto-sea-route-41", "CianwoodCity": "cianwood-city",
        "Route42": "johto-route-42", "MtMortar": "mt-mortar", "MahoganyTown": "mahogany-town",
        "Route43": "johto-route-43", "LakeOfRage": "lake-of-rage", "Route44": "johto-route-44",
        "IcePath": "ice-path", "BlackthornCity": "blackthorn-city", "DragonsDen": "dragons-den",
        "Route45": "johto-route-45", "DarkCave": "dark-cave", "Route46": "johto-route-46",
        "SilverCave": "mt-silver",
    }
    P = {camel[k]: v for k, v in pts.items() if k in camel}
    # Ajouts Or HeartGold / Argent SoulSilver et liaisons vers Kanto (positions approximatives).
    P.update({"johto-route-47": (3.5, 25), "johto-route-48": (2, 22.5), "johto-safari-zone": (2, 20),
              "embedded-tower": (3.5, 26.5), "team-rocket-hq": (27, 12), "tohjo-falls": (40, 25),
              "kanto-route-27": (38, 25), "kanto-route-26": (42, 19), "kanto-route-28": (40, 17)})
    links = {  # route -> extrémités, pour dessiner le tracé
        "johto-route-29": ["new-bark-town", "cherrygrove-city"], "johto-route-30": ["cherrygrove-city", "johto-route-31"],
        "johto-route-31": ["johto-route-30", "violet-city"], "johto-route-32": ["violet-city", "union-cave"],
        "johto-route-33": ["union-cave", "azalea-town"], "johto-route-34": ["ilex-forest", "goldenrod-city"],
        "johto-route-35": ["goldenrod-city", "national-park"], "johto-route-36": ["national-park", "violet-city"],
        "johto-route-37": ["johto-route-36", "ecruteak-city"], "johto-route-38": ["ecruteak-city", "johto-route-39"],
        "johto-route-39": ["johto-route-38", "olivine-city"], "johto-sea-route-40": ["olivine-city", "whirl-islands"],
        "johto-sea-route-41": ["whirl-islands", "cianwood-city"], "johto-route-42": ["ecruteak-city", "mahogany-town"],
        "johto-route-43": ["mahogany-town", "lake-of-rage"], "johto-route-44": ["mahogany-town", "ice-path"],
        "johto-route-45": ["blackthorn-city", "johto-route-46"], "johto-route-46": ["johto-route-45", "johto-route-29"],
        "johto-route-47": ["cianwood-city", "johto-route-48"], "johto-route-48": ["johto-route-47", "johto-safari-zone"],
        "kanto-route-27": ["new-bark-town", "tohjo-falls"], "kanto-route-26": ["tohjo-falls", "kanto-route-28"],
        "kanto-route-28": ["mt-silver", "kanto-route-26"],
    }
    nodes = []
    for key, (x, y) in P.items():
        t = kind_for(key)
        if key in links:
            a, b = (P[k] for k in links[key])
            nodes.append({"k": key, "t": t, "l": [list(a), [x, y], list(b)]})
        elif t == "city":
            nodes.append({"k": key, "t": t, "r": [x - 0.5, y - 0.5, 1.4, 1.4]})
        else:
            nodes.append({"k": key, "t": t, "p": [x, y]})
    # Les liaisons d'abord, pour que villes et lieux soient dessinés par-dessus.
    nodes.sort(key=lambda n: 0 if "l" in n else 1)
    dump("johto", [{"name": "Johto", "nodes": nodes}])


# ---------------------------------------------------------------- Sinnoh (Platine)
def sinnoh():
    data = json.loads(fetch(f"{PRET}/pokeplatinum/main/res/town_map/town_map_data.json"))
    area_over = {"eternia-city": "eterna-city", "mount-coronet": "mt-coronet", "pokemon-league": "sinnoh-pokemon-league",
                 "victory-road": "sinnoh-victory-road", "spring-path": "sendoff-spring",
                 "route-205-north": "sinnoh-route-205", "route-205-south": "sinnoh-route-205",
                 "route-210-north": "sinnoh-route-210", "route-210-south": "sinnoh-route-210",
                 "route-212-north": "sinnoh-route-212", "route-212-south": "sinnoh-route-212",
                 "fight-area": "resort-area" if False else None}
    landmark_over = {"pokemon-mansion": "trophy-garden", "verity-cavern": "lake-verity", "valor-cavern": "lake-valor",
                     "acuity-cavern": "lake-acuity", "snowpoint-temple-and-gym": "snowpoint-temple",
                     "victory-road": None, "pokemon-league": None, "valley-windworks": None, "fuego-ironworks": None,
                     "stark-mountain": None, "iron-island": None}
    cells, marks = {}, {}
    for b in data["blocks"]:
        key = key_for(b["area"], "sinnoh", area_over)
        if key:
            cells.setdefault(key, []).append([b["x"], b["z"]])
        if b["landmark"]:
            lk = key_for(b["landmark"], "sinnoh", landmark_over)
            if lk and lk not in cells:
                marks.setdefault(lk, [b["x"], b["z"]])
    for key in ("sinnoh-route-220", "sinnoh-route-223", "sinnoh-route-226", "sinnoh-route-230"):
        assert key not in cells
    marks.setdefault("maniac-tunnel", marks.get("ruin-maniac-cave"))
    marks.setdefault("spear-pillar", [cells["mt-coronet"][0][0], cells["mt-coronet"][0][1]])
    nodes = []
    for key, cs in cells.items():
        t = kind_for(key)
        if key in ("mt-coronet", "eterna-forest", "great-marsh", "flower-paradise", "iron-island", "stark-mountain",
                   "fuego-ironworks", "valley-windworks", "sendoff-spring", "newmoon-island", "fullmoon-island",
                   "sinnoh-victory-road", "sinnoh-pokemon-league", "resort-area"):
            t = "zone"
        if t not in ("route", "water", "city"):
            t = "zone"
        xs, ys = [c[0] for c in cs], [c[1] for c in cs]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if t in ("city", "zone") and w * h == len(cs):  # bloc rectangulaire : un seul rectangle
            nodes.append({"k": key, "t": t, "r": [min(xs), min(ys), w, h]})
        else:
            nodes.append({"k": key, "t": t, "c": cs})
    nodes.sort(key=lambda n: {"water": 0, "route": 1, "zone": 2, "city": 3}.get(n["t"], 4))
    for key, p in marks.items():
        if p:
            nodes.append({"k": key, "t": "place", "p": [p[0] + 0.25, p[1] + 0.25]})
    dump("sinnoh", [{"name": "Sinnoh", "nodes": nodes}])


# ---------------------------------------------------------------- régions placées à la main
def manual():
    from maps_manual import REGIONS
    for region, panels in REGIONS.items():
        out = []
        for name, places, routes in panels:
            pos = lambda p: list(places[p]) if isinstance(p, str) else list(p)
            nodes = [{"k": k, "t": kind_for(k), "l": [pos(p) for p in pts]} for k, pts in routes.items()]
            for k, (x, y) in places.items():
                t = kind_for(k)
                nodes.append({"k": k, "t": t, "r": [x - 0.4, y - 0.4, 1.3, 1.3]} if t == "city" else {"k": k, "t": t, "p": [x, y]})
            # Sous-lieux de PokeAPI (ex. « hauoli-city--marina ») : même position que leur lieu.
            for k in sorted(KEYS):
                if "--" in k and k.split("--")[0] in places and k not in places:
                    x, y = places[k.split("--")[0]]
                    nodes.append({"k": k, "t": "place", "p": [x + 0.3, y + 0.3]})
                elif "--" in k and k.split("--")[0] in routes:
                    x, y = pos(routes[k.split("--")[0]][0])
                    nodes.append({"k": k, "t": "place", "p": [x + 0.5, y]})
            out.append({"name": name, "approx": True, "nodes": nodes})
        dump(region, out)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    kanto(); hoenn(); johto(); sinnoh(); manual()
    regions = sorted(p.stem for p in OUT.glob("*.json") if p.stem != "index")
    with open(OUT / "index.json", "w", encoding="utf-8") as f:
        json.dump(regions, f)
