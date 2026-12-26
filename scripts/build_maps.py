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


GRID = {}  # région -> panneaux, en coordonnées de grille


def dump(region, panels):
    for p in panels:
        missing = [n["k"] for n in p["nodes"] if n["k"] not in KEYS]
        assert not missing, (region, missing)
    GRID[region] = panels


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


# ---------------------------------------------------------------- Galar (grille placée à la main)
def galar():
    from maps_manual import GALAR
    name, places, routes = GALAR[0]
    pos = lambda p: list(places[p]) if isinstance(p, str) else list(p)
    nodes = [{"k": k, "t": kind_for(k), "l": [pos(p) for p in pts]} for k, pts in routes.items()]
    for k, (x, y) in places.items():
        nodes.append({"k": k, "t": kind_for(k), "p": [x, y]})
    dump("galar", [{"name": name, "nodes": nodes}])


# ---------------------------------------------------------------- report sur les vraies cartes
# Cartes : Poképédia (https://www.pokepedia.fr). Les images restent hébergées là-bas.
PP = "https://www.pokepedia.fr/images/"
IMAGES = {
    "kanto": {"src": PP + "0/04/Kanto_RFVF.png", "w": 1000, "h": 668, "credit": "Kanto (Rouge Feu / Vert Feuille)"},
    "johto": {"src": PP + "f/f2/Johto_HGSS.jpg", "w": 1941, "h": 1313, "credit": "Johto (Or HeartGold / Argent SoulSilver)"},
    "hoenn": {"src": PP + "1/1c/Carte_Hoenn_E.png", "w": 257, "h": 159, "pixel": True, "credit": "Hoenn (Émeraude)"},
    "sinnoh": {"src": PP + "7/7d/Carte_Sinnoh_Jeux.png", "w": 256, "h": 168, "ih": 192, "vb": [20, 0, 216, 168], "pixel": True, "credit": "Sinnoh (Diamant / Perle)"},
    "unova": {"src": PP + "8/8f/Carte_Unys_N2B2.png", "w": 256, "h": 168, "pixel": True, "credit": "Unys (Noir 2 / Blanc 2)"},
    "kalos": {"src": PP + "2/2d/Carte_Kalos_XY.png", "w": 320, "h": 210, "pixel": True, "credit": "Kalos (X / Y)"},
    "alola": {"src": PP + "9/92/Carte_Alola_SL.png", "w": 400, "h": 240, "pixel": True, "credit": "Alola (Soleil / Lune)"},
    "hisui": {"src": PP + "4/47/Localisation_Rusti-Cit%C3%A9_LPA.png", "w": 1280, "h": 720, "credit": "Hisui (Légendes Pokémon : Arceus)"},
    "paldea": {"src": PP + "thumb/8/88/Paldea_-_EV.png/1200px-Paldea_-_EV.png", "w": 1200, "h": 848, "credit": "Paldea (Écarlate / Violet)"},
    "kitakami": {"src": PP + "thumb/a/a4/Carte_Septentria_EV.png/1200px-Carte_Septentria_EV.png", "w": 1200, "h": 1200,
                 "credit": "Septentria (Écarlate / Violet)", "title": "Septentria"},
    "orre": {"src": PP + "3/38/Rhode.png", "w": 352, "h": 200, "vb": [11, 12, 330, 177], "credit": "Rhode (Colosseum / XD)", "title": "Rhode"},
    "galar": {"src": PP + "b/bc/Galar_-_EB.png", "w": 1061, "h": 1500, "credit": "Galar (Épée / Bouclier)"},
    "sevii": {"src": PP + "b/bc/Iles_sevii.png", "w": 192, "h": 432, "pixel": True,
              "credit": "Îles Sevii (Rouge Feu / Vert Feuille)", "title": "Îles Sevii"},
    "isle-of-armor": {"src": PP + "7/7f/Carte_Isolarmure_EB.png", "w": 300, "h": 300,
                      "credit": "Isolarmure (Épée / Bouclier)", "title": "Isolarmure"},
    "crown-tundra": {"src": PP + "d/d9/Carte_Couronneige_EB.png", "w": 300, "h": 322,
                     "credit": "Couronneige (Épée / Bouclier)", "title": "Couronneige"},
}

# Points de calage (coordonnée de grille -> pixel de l'illustration), relevés à la main.
CONTROL = {
    "kanto": [((2.5, 4.5), (78, 140)), ((2.5, 7.5), (85, 300)), ((4.5, 11.5), (240, 455)), ((4.5, 8.5), (235, 340)), ((4.5, 4.5), (225, 150)), ((14.5, 3.5), (665, 125)),
              ((18.5, 6.5), (835, 265)), ((14.5, 9.5), (650, 385)), ((11.5, 6.5), (490, 240)), ((12.5, 12.5), (560, 540)),
              ((4.5, 14.5), (220, 620)), ((2.5, 3.5), (75, 60)), ((14.5, 6.5), (680, 250)), ((7.5, 9), (365, 400)),
              ((18.5, 9), (850, 380)), ((8.5, 14.5), (400, 630)), ((14.5, 1.5), (670, 70))],
    "johto": [((35, 25), (1420, 875)), ((25, 25), (1170, 880)), ((21, 15), (975, 600)), ((13, 23), (735, 830)),
              ((17, 11), (800, 455)), ((9, 15), (530, 610)), ((5, 25), (170, 700)), ((27, 11), (1100, 440)),
              ((33, 11), (1375, 425)), ((27, 7), (1068, 226)), ((17, 31), (840, 1050)), ((13, 15), (730, 570)),
              ((7, 23), (480, 810)), ((37, 17), (1800, 380)), ((17.5, 10.5), (800, 330)), ((33, 16), (1370, 650)),
              ((31, 22), (1340, 800))],
    "galar": [((10, 1.5), (530, 227)), ((10, 10.5), (495, 495)), ((10, 18.5), (455, 790)), ((10, 27.5), (500, 1240)),
              ((10, 31), (530, 1350)), ((3.5, 17), (380, 710)), ((15, 19), (727, 651)), ((6.5, 17.5), (311, 727)),
              ((14, 17), (667, 682)), ((4, 10), (333, 500)), ((3, 5.5), (364, 409)), ((3.5, 7.5), (326, 455)),
              ((14, 5.5), (743, 470)), ((18, 7.5), (925, 447)), ((10, 21.8), (455, 970)), ((8.5, 25), (424, 1060)),
              ((12.5, 11.5), (606, 591)), ((7.5, 31), (394, 1318))],
}


def linear(fx, fy):
    return lambda x, y: (fx(x), fy(y))


def warp(points):
    """Transformation affine ajustée sur les points de calage, corrigée localement
    (pondération inverse de la distance) pour passer exactement par chacun d'eux."""
    import numpy as np
    src = np.array([p[0] for p in points], float); dst = np.array([p[1] for p in points], float)
    A = np.hstack([src, np.ones((len(src), 1))])
    coef, *_ = np.linalg.lstsq(A, dst, rcond=None)
    resid = dst - A @ coef

    def f(x, y):
        base = np.array([x, y, 1.0]) @ coef
        d2 = ((src - [x, y]) ** 2).sum(axis=1)
        if d2.min() < 1e-9:
            return tuple(base + resid[d2.argmin()])
        w = 1 / d2 ** 1.5
        return tuple(base + (w[:, None] * resid).sum(axis=0) / w.sum())
    return f


TRANSFORMS = {
    # Émeraude : cases de 8 px, décalées d'une case à gauche et de deux en haut.
    "hoenn": lambda x, y: ((x + 1) * 8, (y + 2) * 8),
    # Platine/DP : un bloc de carte = 7 px.
    "sinnoh": lambda x, y: (7 * x + 21, 7 * y - 39),
}


def to_image(region, panel, T):
    """Convertit les formes d'un panneau (grille) en pixels de l'image."""
    nodes = []
    # Johto et Galar sont décrits par des points (pas des cases) : pas de demi-case à ajouter.
    h = 0 if region in ("johto", "galar") else 0.5
    r2 = lambda v: round(v, 1)
    for n in panel["nodes"]:
        o = {"k": n["k"], "t": n["t"]}
        if "p" in n:
            x, y = T(n["p"][0] + h, n["p"][1] + h); o["p"] = [r2(x), r2(y)]
        elif "r" in n:
            x, y, w, hh = n["r"]
            pts = [T(x, y), T(x + w, y), T(x, y + hh), T(x + w, y + hh)]
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            o["b"] = [r2(min(xs)), r2(min(ys)), r2(max(xs)), r2(max(ys))]
            c = T(x + w / 2, y + hh / 2); o["p"] = [r2(c[0]), r2(c[1])]
        elif "l" in n:
            pts = [T(x + h, y + h) for x, y in n["l"]]
            o["l"] = [[r2(a), r2(b)] for a, b in pts]
            mid = pts[len(pts) // 2] if len(pts) % 2 else ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2) if len(pts) == 2 else pts[len(pts) // 2]
            o["p"] = [r2(mid[0]), r2(mid[1])]
        elif "c" in n:
            boxes = []
            for x, y in n["c"]:
                a, b = T(x, y), T(x + 1, y + 1); boxes.append([r2(a[0]), r2(a[1]), r2(b[0]), r2(b[1])])
            o["c"] = boxes
            cx = sum((b[0] + b[2]) / 2 for b in boxes) / len(boxes); cy = sum((b[1] + b[3]) / 2 for b in boxes) / len(boxes)
            o["p"] = [r2(cx), r2(cy)]
        nodes.append(o)
    return nodes


def write(region, nodes):
    OUT.mkdir(parents=True, exist_ok=True)
    img = IMAGES[region]
    with open(OUT / f"{region}.json", "w", encoding="utf-8") as f:
        json.dump({"img": img, "nodes": nodes}, f, ensure_ascii=False, separators=(",", ":"))
    print(region, len(nodes), "lieux")


# Lieux absents des données de grille ou des images de localisation, placés à la main
# (coordonnées en pixels de l'image de la carte).
EXTRA = {
    "johto": {
        "kanto-route-27": {"l": [[1460, 880], [1600, 880], [1800, 875]]},
        "kanto-route-26": {"l": [[1800, 870], [1800, 750], [1800, 640]]},
        "kanto-route-28": {"l": [[1840, 625], [1935, 625]]},
    },
    "unova": {"floccesy-ranch": {"p": [32, 117]}},
}


def add_extra(region, nodes):
    extra = EXTRA.get(region, {})
    nodes = [n for n in nodes if n["k"] not in extra]  # la position manuelle remplace celle de la grille
    for k, v in extra.items():
        o = {"k": k, "t": kind_for(k), **v}
        if "l" in v and "p" not in v:
            o["p"] = v["l"][len(v["l"]) // 2]
        nodes.append(o)
    return nodes


def build_all():
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    kanto(); hoenn(); johto(); sinnoh(); galar()
    for region, panels in GRID.items():
        T = TRANSFORMS.get(region) or warp(CONTROL[region])
        write(region, add_extra(region, to_image(region, panels[0], T)))  # panneaux annexes (îles Sevii, DLC) : hors carte
    # Îles Sevii : les trois panneaux de la carte de Rouge Feu / Vert Feuille, empilés
    # (144 px chacun) dans l'image de Poképédia.
    sevii = []
    for i, panel in enumerate(GRID["kanto"][1:4]):
        sevii += to_image("sevii", panel, lambda x, y, i=i: ((x + 1) * 8, (y + 2) * 8 + 144 * i))
    write("sevii", sevii)
    # Régions repérées sur les images de localisation de Poképédia (voir map_positions/).
    for region in ("unova", "kalos", "alola", "isle-of-armor", "crown-tundra", "hisui", "paldea", "kitakami", "orre"):
        pos = json.load(open(Path(__file__).parent / "map_positions" / f"{region}.json", encoding="utf-8"))
        nodes = []
        for k, v in pos.items():
            if k not in KEYS:
                continue
            o = {"k": k, "t": kind_for(k), "p": v["p"]}
            for form in ("b", "c"):
                if form in v:
                    o[form] = v[form]
            nodes.append(o)
        write(region, add_extra(region, nodes))
    regions = sorted(p.stem for p in OUT.glob("*.json") if p.stem != "index")
    with open(OUT / "index.json", "w", encoding="utf-8") as f:
        json.dump(regions, f)


if __name__ == "__main__":
    build_all()
