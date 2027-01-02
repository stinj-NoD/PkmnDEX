#!/usr/bin/env python3
"""Plans d'étages des grottes, tours et bâtiments : data/plans/ et assets/plans/.

    python3 scripts/build_plans.py /chemin/vers/PkmnEmeraude [dossier de cache]

À lancer après build_index.py (lit data/locations.json, data/places/ et data/stinj/carte.json).

Deux sources :
- jeux GBA (Émeraude Stinj, Émeraude, Rubis/Saphir, Rouge Feu/Vert Feuille) : le plan est rendu à partir des cartes
  du jeu, présentes dans le dépôt de la ROM. Les passages (escaliers, échelles, portes) sont lus dans les mêmes
  fichiers : un même numéro marque les deux bouts d'un passage ;
- autres jeux : plans publiés sur Poképédia (galeries « Vue d'ensemble »), affichés depuis leur site, sans passages.

Sortie : data/plans/<groupe>.json  {lieu: [étage, ...]}, du plus haut au plus bas ; data/plans/index.json : {groupe: [lieux]}.
Étage : {n: nom, src, w, h, m: [cartes du jeu], z: [zones de rencontre], e: 1 si on y entre de l'extérieur,
         x: [[numéro, x, y, étage d'arrivée, x, y, sorte, repère à l'arrivée, 1 si sans retour] | ["", x, y, "sortie vers"]],
            (sorte : t téléporteur, h trou, g jet de vapeur, l point de chute, rien pour un escalier ou une porte)
         o: [[x, y, objet, 1 si caché]], v: [jeux, si le plan ne vaut que pour eux], c: remarque,
         b: 1 pour un bâtiment dans une ville ou sur une route (les Pokémon sauvages sont dehors)}
Les positions sont en pixels de l'image.
"""
import hashlib
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from zones_fr import floor_name, floor_number, zone_fr  # noqa: E402

ROM = Path(sys.argv[1])
CACHE = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/pokepedia_plans")
ROOT = Path(__file__).resolve().parent.parent
DATA, IMG = ROOT / "data", ROOT / "assets" / "plans"
sys.path.insert(0, str(ROM / "tools" / "ile"))
import gbamap  # noqa: E402

gbamap.ROOT = str(ROM)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


LOCATIONS, AREAS = (load(DATA / "locations.json")[k] for k in ("locations", "areas"))
BY_KEY = {v[2]: k for k, v in LOCATIONS.items()}
LAYOUTS = gbamap.layouts()
MAPS = {p.parent.name: load(p) for p in sorted((ROM / "data/maps").glob("*/map.json"))}
BY_ID = {m["id"]: n for n, m in MAPS.items()}

# ---------------------------------------------------------------- jeux GBA : cartes de chaque lieu
# (clé du lieu, motif des noms de cartes, nom du bâtiment s'il est dans une ville ou sur une route)
HOENN = [
    ("granite-cave", r"GraniteCave_", ""), ("meteor-falls", r"MeteorFalls_", ""), ("mt-pyre", r"MtPyre_", ""),
    ("hoenn-victory-road", r"VictoryRoad_B?\dF", ""), ("shoal-cave", r"ShoalCave_", ""), ("new-mauville", r"NewMauville_", ""),
    ("abandoned-ship", r"AbandonedShip_", ""), ("seafloor-cavern", r"(Underwater_)?SeafloorCavern", ""),
    ("sealed-chamber", r"(Underwater_)?SealedChamber", ""), ("scorched-slab", r"ScorchedSlab", ""), ("fiery-path", r"FieryPath", ""),
    ("rusturf-tunnel", r"RusturfTunnel", ""), ("petalburg-woods", r"PetalburgWoods", ""), ("hoenn-safari-zone", r"SafariZone_(?!Rest)", ""),
    ("cave-of-origin", r"CaveOfOrigin_(1F|B1F|Entrance)", ""), ("sky-pillar", r"SkyPillar_", ""), ("mirage-tower", r"MirageTower_", ""),
    ("artisan-cave", r"ArtisanCave_", ""), ("magma-hideout", r"MagmaHideout_", ""), ("team-aqua-hideout", r"AquaHideout_B?\d", ""),
    ("desert-underpass", r"DesertUnderpass", ""), ("marine-cave", r"(Underwater_)?MarineCave", ""), ("terra-cave", r"TerraCave_", ""),
    ("desert-ruins", r"DesertRuins", ""), ("island-cave", r"IslandCave", ""), ("ancient-tomb", r"AncientTomb", ""), ("navel-rock", r"NavelRock_(?!Harbor)", ""),
    ("hoenn-route-119", r"Route119_WeatherInstitute", "Centre Météo"), ("rustboro-city", r"RustboroCity_DevonCorp", "Devon SARL"),
    ("slateport-city", r"SlateportCity_OceanicMuseum", "Musée Océanographique"), ("slateport-city", r"SlateportCity_SternsShipyard", "Chantier Naval"),
    ("mossdeep-city", r"MossdeepCity_SpaceCenter", "Centre Spatial"), ("lilycove-city", r"LilycoveCity_DepartmentStore(_|R)", "Centre commercial"),
    ("lilycove-city", r"LilycoveCity_LilycoveMuseum", "Musée"), ("lavaridge-town", r"LavaridgeTown_Gym", "Arène"),
    ("sootopolis-city", r"SootopolisCity_Gym", "Arène"), ("mossdeep-city", r"MossdeepCity_Gym$", "Arène"),
]
ROM_ONLY = [
    ("stinj-grotte-groix", r"GrotteGroix_", ""), ("hoenn-route-110", r"Route110_TrickHousePuzzle\d", "Maison des Pièges"),
]
KANTO = [
    ("mt-moon", r"MtMoon_", ""), ("cerulean-cave", r"CeruleanCave_", ""), ("digletts-cave", r"DiglettsCave_", ""), ("rock-tunnel", r"RockTunnel_", ""),
    ("pokemon-tower", r"PokemonTower_", ""), ("pokemon-mansion", r"PokemonMansion_", ""), ("seafoam-islands", r"SeafoamIslands_", ""),
    ("kanto-victory-road-2", r"VictoryRoad_\dF", ""), ("kanto-power-plant", r"PowerPlant", ""), ("viridian-forest", r"ViridianForest", ""),
    ("kanto-safari-zone", r"SafariZone_(Center|East|North|West)_Frlg", ""), ("ss-anne", r"SSAnne_(?!Exterior)", ""),
    ("celadon-city", r"RocketHideout_B", "Repaire Rocket"), ("celadon-city", r"CeladonCity_DepartmentStore_(\d|Roof)", "Centre commercial"),
    ("saffron-city", r"SilphCo_\d", "Sylphe SARL"), ("pewter-city", r"PewterCity_Museum", "Musée"),
    ("cinnabar-island", r"CinnabarIsland_PokemonLab", "Laboratoire"), ("saffron-city", r"SaffronCity_Gym", "Arène"),
    ("mt-ember", r"MtEmber_", ""), ("icefall-cave", r"FourIsland_IcefallCave", ""), ("lost-cave", r"FiveIsland_LostCave", ""),
    ("berry-forest", r"ThreeIsland_BerryForest", ""), ("pattern-bush", r"SixIsland_PatternBush", ""),
    ("navel-rock", r"NavelRock_(?!Harbor)", ""),
    ("trainer-tower", r"TrainerTower_(\d|Lobby|Roof)", ""),
]
# Rubis/Saphir : lieux dont le plan est le même que dans Émeraude. Pour les autres, voir Poképédia.
SAME_IN_RS = {"granite-cave", "meteor-falls", "mt-pyre", "hoenn-victory-road", "shoal-cave", "new-mauville", "abandoned-ship",
              "seafloor-cavern", "sealed-chamber", "fiery-path", "rusturf-tunnel", "petalburg-woods", "hoenn-route-119", "rustboro-city"}
NOT_IN_RS = re.compile(r"MeteorFalls_StevensCave|SealedChamber_X")

# Noms des cartes sans numéro d'étage : (nom, rang de l'étage pour le tri).
LABELS = {
    "GraniteCave_StevensRoom": ("RDC · salle de Pierre", 0), "MeteorFalls_StevensCave": ("RDC · grotte de Pierre", 0),
    "MtPyre_Exterior": ("Extérieur", 6.1), "MtPyre_Summit": ("Sommet", 7),
    "ShoalCave_LowTideEntranceRoom": ("Entrée · marée basse", 0), "ShoalCave_LowTideInnerRoom": ("Salle intérieure · marée basse", -.1),
    "ShoalCave_LowTideStairsRoom": ("Salle de l'escalier", -1), "ShoalCave_LowTideLowerRoom": ("Salle du bas", -2), "ShoalCave_LowTideIceRoom": ("Salle de glace", -3),
    "ShoalCave_HighTideEntranceRoom": ("Entrée · marée haute", -4), "ShoalCave_HighTideInnerRoom": ("Salle intérieure · marée haute", -4.1),
    "NewMauville_Entrance": ("Entrée", 0), "NewMauville_Inside": ("Intérieur", -1),
    "AbandonedShip_Deck": ("Pont", 1), "AbandonedShip_CaptainsOffice": ("Bureau du capitaine", .9), "AbandonedShip_Corridors_1F": ("RDC · couloirs", 0),
    "AbandonedShip_Rooms_1F": ("RDC · cabines 1", -.1), "AbandonedShip_Rooms2_1F": ("RDC · cabines 2", -.2),
    "AbandonedShip_Corridors_B1F": ("1er sous-sol · couloirs", -1), "AbandonedShip_Rooms_B1F": ("1er sous-sol · cabines 1", -1.1),
    "AbandonedShip_Rooms2_B1F": ("1er sous-sol · cabines 2", -1.2), "AbandonedShip_Room_B1F": ("1er sous-sol · réserve", -1.3),
    "AbandonedShip_Underwater1": ("Sous l'eau · passage 1", -2), "AbandonedShip_Underwater2": ("Sous l'eau · passage 2", -2.1),
    "AbandonedShip_HiddenFloorCorridors": ("Étage caché · couloirs", -3), "AbandonedShip_HiddenFloorRooms": ("Étage caché · cabines", -3.1),
    "Underwater_SeafloorCavern": ("Accès sous l'eau", 1), "SeafloorCavern_Entrance": ("Entrée", 0),
    "Underwater_SealedChamber": ("Accès sous l'eau", -1), "SealedChamber_OuterRoom": ("Première salle", 0), "SealedChamber_InnerRoom": ("Salle du fond", .5),
    "Underwater_MarineCave": ("Accès sous l'eau", 1), "MarineCave_Entrance": ("Entrée", 0), "MarineCave_End": ("Salle de Kyogre", -1),
    "TerraCave_Entrance": ("Entrée", 0), "TerraCave_End": ("Salle de Groudon", -1),
    "CaveOfOrigin_Entrance": ("Entrée", 1), "SkyPillar_Outside": ("Extérieur", -2), "SkyPillar_Entrance": ("Entrée", -1), "SkyPillar_Top": ("Sommet", 9),
    "SafariZone_Northwest": ("Nord-ouest", 6), "SafariZone_North": ("Nord", 5), "SafariZone_Northeast": ("Nord-est", 4),
    "SafariZone_Southwest": ("Sud-ouest", 3), "SafariZone_South": ("Sud (entrée)", 2), "SafariZone_Southeast": ("Sud-est", 1),
    "LilycoveCity_DepartmentStoreRooftop": ("Toit", 6), "MossdeepCity_Gym": ("", 0),
    "GrotteGroix_Sanctuaire": ("Sanctuaire", -2),
    "NavelRock_Exterior": ("Extérieur", 1), "NavelRock_Entrance": ("Entrée", 0), "NavelRock_B1F": ("1er sous-sol", -1), "NavelRock_Fork": ("Embranchement", -2),
    "NavelRock_Top": ("Sommet · Ho-Oh", 9), "NavelRock_Bottom": ("Fond · Lugia", -20),
    **{f"NavelRock_Up{i}": (f"Montée {i}", 2 + i) for i in range(1, 5)}, **{f"NavelRock_Down{i:02d}": (f"Descente {i}", -2 - i) for i in range(1, 12)},
    # Rouge Feu et Vert Feuille
    "NavelRock_1F_Frlg": ("Entrée", 0), "NavelRock_Fork_Frlg": ("Embranchement", -2), "NavelRock_Summit_Frlg": ("Sommet · Ho-Oh", 9), "NavelRock_Base_Frlg": ("Fond · Lugia", -20),
    "NavelRock_Exterior_Frlg": ("Extérieur", 1),
    **{f"NavelRock_SummitPath_{i}F_Frlg": (f"Montée {i - 1}", 1 + i) for i in range(2, 6)}, **{f"NavelRock_BasePath_B{i}F_Frlg": (f"Descente {i}", -2 - i) for i in range(1, 12)},
    "DiglettsCave_NorthEntrance_Frlg": ("Entrée nord", 0), "DiglettsCave_SouthEntrance_Frlg": ("Entrée sud", -.1),
    "SafariZone_Center_Frlg": ("Centre (entrée)", 0), "SafariZone_East_Frlg": ("Zone 1 (est)", 1), "SafariZone_North_Frlg": ("Zone 2 (nord)", 2), "SafariZone_West_Frlg": ("Zone 3 (ouest)", 3),
    "SSAnne_Deck_Frlg": ("Pont", 2.5), "SSAnne_CaptainsOffice_Frlg": ("1er étage · cabine du capitaine", .8), "SSAnne_Kitchen_Frlg": ("RDC · cuisine", -.9),
    "CeladonCity_DepartmentStore_Roof_Frlg": ("Toit", 5), "TrainerTower_Lobby_Frlg": ("Accueil", -1), "TrainerTower_Roof_Frlg": ("Toit", 9),
    "CinnabarIsland_PokemonLab_Entrance_Frlg": ("Entrée", 0), "CinnabarIsland_PokemonLab_Lounge_Frlg": ("Salon", -.1),
    "CinnabarIsland_PokemonLab_ResearchRoom_Frlg": ("Salle de recherche", -.2), "CinnabarIsland_PokemonLab_ExperimentRoom_Frlg": ("Salle d'expériences", -.3),
    "SaffronCity_Gym_Frlg": ("", 0),
    "MtEmber_Exterior_Frlg": ("Extérieur", 2), "MtEmber_Summit_Frlg": ("Sommet", 9),
    **{f"MtEmber_SummitPath_{i}F_Frlg": (f"Chemin du sommet · {i}", 2 + i) for i in range(1, 4)},
    "MtEmber_RubyPath_B1F_Stairs_Frlg": ("Chemin du Rubis · 1er sous-sol (escalier)", -1.1), "MtEmber_RubyPath_B2F_Stairs_Frlg": ("Chemin du Rubis · 2e sous-sol (escalier)", -2.1),
    "FourIsland_IcefallCave_Entrance_Frlg": ("Entrée", .5), "FourIsland_IcefallCave_Back_Frlg": ("Cascade", -.5),
    "FiveIsland_LostCave_Entrance_Frlg": ("Entrée", 0), "SixIsland_DottedHole_SapphireRoom_Frlg": ("Salle du Saphir", -5),
}


def label(name):
    """Nom et rang d'une carte du jeu."""
    if name in LABELS:
        return LABELS[name]
    base = name.replace("_Frlg", "")
    m = re.search(r"_(B?)(\d+)F(?:_(.+))?$", base)
    if m:
        n = -int(m[2]) if m[1] else int(m[2]) - 1
        rest = m[3] or ""
        r = re.fullmatch(r"(\d)R|Room(\d)", rest)
        text = floor_name(n) + (f" · salle {r[1] or r[2]}" if r else " · couloir" if rest == "Corridor" else "")
        if "RubyPath" in base:
            text = f"Chemin du Rubis · {text}"
        return text, n - (int(r[1] or r[2]) / 10 if r else 0)
    m = re.search(r"(?:Room|Puzzle)(\d+)$", base)
    if m:
        return f"{'Énigme' if 'Puzzle' in base else 'Salle'} {m[1]}", -int(m[1])
    return "", 0


# ---------------------------------------------------------------- noms des lieux d'arrivée et des objets
SECTIONS = {s["id"]: s.get("name", "") for s in load(ROM / "src/data/region_map/region_map_sections.json")["map_sections"]}
SMALL = {"de", "du", "des", "la", "le", "les", "d", "l", "en", "sur"}


def nice(name):
    words = re.split(r"(\s+|-|')", name.lower())
    return "".join(w if (i and w in SMALL) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def place_name(mapname):
    """Nom français du lieu d'une carte, celui du site s'il est connu."""
    m = re.match(r"(?:Underwater_)?Route(\d+)", mapname)
    if m:
        for key in (f"kanto-route-{m[1]}", f"kanto-sea-route-{m[1]}", f"hoenn-route-{m[1]}"):
            if key in BY_KEY and (key.startswith("kanto") == mapname.endswith("_Frlg")):
                return LOCATIONS[BY_KEY[key]][0]
    for table in (KANTO,) if mapname.endswith("_Frlg") else (HOENN, ROM_ONLY):
        for key, pattern, building in table:
            if not building and key in BY_KEY and re.match(pattern, mapname):
                return LOCATIONS[BY_KEY[key]][0]
    head = mapname.split("_")[0]
    key = re.sub(r"(?<!^)(?=[A-Z])", "-", head).lower()
    if key in BY_KEY:
        return LOCATIONS[BY_KEY[key]][0]
    return nice(SECTIONS.get(MAPS[mapname]["region_map_section"], "")) or "l'extérieur"


norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
# Sans la région entre parenthèses ; les Balls de Hisui portent le même nom anglais que les autres.
ITEMS = {norm(i[2]): re.sub(r" \(.+\)$", "", i[1]) for i in load(DATA / "items/index.json")["items"] if i[2] and "(Hisui)" not in i[1]}
MOVES = load(DATA / "moves.json")
ITEM_ALIAS = {"ITEM_CARD_KEY": "Carte Magnétique", "ITEM_POKE_BALL": "Poké Ball", "ITEM_RED_SHARD": "Tesson Rouge", "ITEM_BLUE_SHARD": "Tesson Bleu", "ITEM_YELLOW_SHARD": "Tesson Jaune",
              "ITEM_GREEN_SHARD": "Tesson Vert", "ITEM_X_SPECIAL": "Spécial +", "ITEM_HARBOR_MAIL": "Lettre Port", "ITEM_MECH_MAIL": "Lettre Méca",
              "ITEM_WAVE_MAIL": "Lettre Vague", "ITEM_TROPIC_MAIL": "Lettre Tropic", "ITEM_BEAD_MAIL": "Lettre Perle", "ITEM_GLITTER_MAIL": "Lettre Brille",
              "ITEM_WOOD_MAIL": "Lettre Bois", "ITEM_SHADOW_MAIL": "Lettre Ombre", "ITEM_ORANGE_MAIL": "Lettre Orange"}
TMS = re.findall(r"F\((\w+)\)", (ROM / "include/constants/tms_hms.h").read_text().split("FOREACH_HM")[0])
MACHINES = load(DATA / "machines.json")
TM_MOVE = {v: int(k) for k, v in MACHINES["emeraude-stinj"].items()}
BALLS = dict(re.findall(r"^(\w+)::?\s*\n\s*finditem (ITEM_\w+)", (ROM / "data/scripts/item_ball_scripts_frlg.inc").read_text(), re.M))


def item_name(const):
    m = re.fullmatch(r"ITEM_TM_(\w+)", const)
    if m and m[1] in TMS:
        code = f"CT{TMS.index(m[1]) + 1:02d}"
        move = MOVES.get(str(TM_MOVE.get(code)))
        return f"{code} {move[0]}" if move else code
    m = re.fullmatch(r"ITEM_TM(\d\d)", const)  # Rouge Feu et Vert Feuille : par numéro
    if m:
        move = next((MOVES[k] for k, v in MACHINES["firered-leafgreen"].items() if v == f"CT{m[1]}" and k in MOVES), None)
        return f"CT{m[1]}" + (f" {move[0]}" if move else "")
    if const.startswith("ITEM_HM_"):
        return "CS"
    found = ITEM_ALIAS.get(const) or ITEMS.get(norm(const[5:]))
    if not found:
        print("objet sans nom français :", const)
    return found


# ---------------------------------------------------------------- jeux GBA : rendu et passages
PAIRS, RENDERED = {}, {}


def layout(name):
    return LAYOUTS[MAPS[name]["layout"]]


# Obstacles du décor et capacité à utiliser : image du jeu -> sorte (voir OBSTACLES dans js/plans.js).
OBSTACLES = {"PUSHABLE_BOULDER": "f", "BREAKABLE_ROCK": "r", "CUTTABLE_TREE": "c"}
# Rochers absents au départ : ils n'apparaissent qu'une fois tombés de l'étage au-dessus.
FALLEN = set(re.findall(r"setflag (FLAG_HIDE_\w+_BOULDER\w*)", "".join((ROM / f"data/maps/{m}_Frlg/scripts.inc").read_text() for m in ("Route20", "Route23"))))


def obstacles(name):
    """Rochers et arbres d'une carte : [(x, y, sorte, fichier de l'image)], en cases."""
    out = []
    for o in MAPS[name].get("object_events") or []:
        m = o.get("type") != "clone" and re.fullmatch(r"OBJ_EVENT_GFX_(PUSHABLE_BOULDER|BREAKABLE_ROCK|CUTTABLE_TREE)(_FRLG)?", o.get("graphics_id", ""))
        if m and o.get("flag") not in FALLEN:
            out.append((o["x"], o["y"], OBSTACLES[m[1]], (m[1] + (m[2] or "")).lower()))
    return out


def sprite(file):
    """Première image de l'objet, fond transparent."""
    from PIL import Image
    im = Image.open(ROM / f"graphics/object_events/pics/misc/{file}.png").crop((0, 0, 16, 16))
    out = im.convert("RGBA")
    out.putalpha(im.point(lambda i: 255 if i else 0, "L"))
    return out


def waterfalls(name):
    """Cascades d'une carte : [(x, y, largeur, hauteur)], en cases."""
    if name.startswith("SeafoamIslands"):
        return []  # décor : aucune n'est à remonter
    lo = layout(name)
    grid = gbamap.read_blocks(ROM / lo["blockdata_filepath"], lo["width"], lo["height"])
    kind, cells = {}, set()
    for y, row in enumerate(grid):
        for x, b in enumerate(row):
            if b & 0x3FF not in kind:
                kind[b & 0x3FF] = behavior(name, x, y) == BEHAVIORS["MB_WATERFALL"]
            if kind[b & 0x3FF]:
                cells.add((x, y))
    out = []
    while cells:
        todo = [cells.pop()]
        for x, y in todo:
            for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if c in cells:
                    cells.remove(c)
                    todo.append(c)
        xs, ys = [c[0] for c in todo], [c[1] for c in todo]
        out.append((min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1))
    return sorted(out, key=lambda c: (c[1], c[0]))


def render(name):
    """Image d'une carte du jeu, sans son bord vide : (src, largeur, hauteur, décalage x, y)."""
    if name in RENDERED:
        return RENDERED[name]
    lo = layout(name)
    pair = (lo["primary_tileset"], lo["secondary_tileset"], lo.get("layout_version"))
    if pair not in PAIRS:
        PAIRS[pair] = make_pair(*pair)
    grid = gbamap.read_blocks(ROM / lo["blockdata_filepath"], lo["width"], lo["height"])
    IMG.mkdir(parents=True, exist_ok=True)
    path = IMG / f"{re.sub(r'(?<!^)(?=[A-Z][a-z])', '-', name).replace('_', '-').replace('--', '-').lower()}.png"
    gbamap.render(PAIRS[pair], grid, path)
    from PIL import Image
    im = Image.open(path).convert("RGB")
    for x, y, _, file in obstacles(name):
        im.paste(sprite(file), (x * 16, y * 16), sprite(file))
    x0, y0, x1, y1 = crop(grid, name)
    im = im.crop((x0 * 16, y0 * 16, x1 * 16, y1 * 16)).quantize(128, dither=Image.Dither.NONE)
    im.save(path, optimize=True)
    tag = hashlib.md5(path.read_bytes()).hexdigest()[:6]
    RENDERED[name] = (f"assets/plans/{path.name}?{tag}", im.width, im.height, x0, y0)
    return RENDERED[name]


METATILES = dict(re.findall(r'gMetatiles_(\w+)\[\] = INCBIN_U16\("(data/tilesets/[^"]+)/metatiles\.bin"\)', (ROM / "src/data/tilesets/metatiles.h").read_text()))
TILESETS = dict(re.findall(r"struct Tileset (gTileset_\w+) =\s*\{[^}]*?\.metatiles = gMetatiles_(\w+)", (ROM / "src/data/tilesets/headers.h").read_text()))
TILES = dict(re.findall(r'gTilesetTiles_(\w+)\[\] = \w+\("(data/tilesets/[^"]+)/tiles\.png"', (ROM / "src/data/tilesets/graphics.h").read_text()))
TILES_OF = dict(re.findall(r"struct Tileset (gTileset_\w+) =\s*\{[^}]*?\.tiles = gTilesetTiles_(\w+)", (ROM / "src/data/tilesets/headers.h").read_text()))


def tileset_dir(sym):
    """Dossier d'un jeu de tuiles ; certains empruntent leur image et leurs couleurs à un autre (Sylphe SARL)."""
    meta = ROM / METATILES[TILESETS[sym]]
    if (meta / "tiles.png").exists():
        return str(meta)
    import tempfile
    tiles, mixed = ROM / TILES[TILES_OF[sym]], Path(tempfile.mkdtemp())
    for f in ("tiles.png", "palettes"):
        (mixed / f).symlink_to(tiles / f)
    for f in ("metatiles.bin", "metatile_attributes.bin"):
        (mixed / f).symlink_to(meta / f)
    return str(mixed)


gbamap._tsdir = tileset_dir


class FrlgPair(gbamap.Pair):
    """Rouge Feu et Vert Feuille : 640 cases et 7 palettes dans le jeu de tuiles principal, au lieu de 512 et 6."""
    def meta(self, mid):
        return self.p.metatiles[mid] if mid < 640 else self.s.metatiles[mid - 640]

    def pal(self, i):
        return (self.p.pals if i < 7 else self.s.pals)[i]

    def tilepix(self, t):
        ts, i = (self.p, t) if t < 640 else (self.s, t - 640)
        if i >= ts.ntiles:
            return None
        x0, y0 = (i % 16) * 8, (i // 16) * 8
        return [[ts.tpix[x0 + x, y0 + y] for x in range(8)] for y in range(8)]


def make_pair(primary, secondary, version):
    return (FrlgPair if version == "frlg" else gbamap.Pair)(primary, secondary)


# Les cartes du jeu gardent souvent, hors de portée, des restes ou des copies d'autres salles
# (Planque Magma) : cases visibles autour de la partie où l'on peut marcher.
AROUND = 4


def reached(grid, name):
    """Rectangle où l'on peut marcher depuis les passages, les personnages et les objets, ou None."""
    if MAPS[name].get("connections"):
        return None
    w, h = len(grid[0]), len(grid)
    free = lambda x, y: 0 <= x < w and 0 <= y < h and not (grid[y][x] >> 10) & 3
    todo = [(e["x"], e["y"]) for k in ("warp_events", "object_events", "coord_events", "bg_events") for e in MAPS[name].get(k) or [] if "x" in e]
    seen = set(todo)
    while todo:
        x, y = todo.pop()
        for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if c not in seen and free(*c):
                seen.add(c)
                todo.append(c)
    if not seen:
        return None
    xs, ys = [c[0] for c in seen], [c[1] for c in seen]
    return max(0, min(xs) - AROUND), max(0, min(ys) - AROUND), min(w, max(xs) + 1 + AROUND), min(h, max(ys) + 1 + AROUND)


def crop(grid, name):
    """Partie utile de la carte : sans les restes hors de portée ni le bord vide."""
    x0, y0, x1, y1 = plain_crop(grid, name)
    a0, b0, a1, b1 = reached(grid, name) or (x0, y0, x1, y1)
    return max(x0, a0), max(y0, b0), min(x1, a1), min(y1, b1)


def plain_crop(grid, name):
    """Retire les rangées et colonnes du bord faites d'un seul et même bloc."""
    x0, y0, x1, y1 = 0, 0, len(grid[0]), len(grid)
    fill = grid[0][0] & 0x3FF
    keep = [(w["x"], w["y"]) for w in MAPS[name]["warp_events"]] + [(o["x"], o["y"]) for o in MAPS[name].get("object_events") or [] if "x" in o]
    row = lambda y: all((grid[y][x] & 0x3FF) == fill for x in range(x0, x1)) and not any(k[1] == y for k in keep)
    col = lambda x: all((grid[y][x] & 0x3FF) == fill for y in range(y0, y1)) and not any(k[0] == x for k in keep)
    while y1 - y0 > 6 and row(y0):
        y0 += 1
    while y1 - y0 > 6 and row(y1 - 1):
        y1 -= 1
    while x1 - x0 > 6 and col(x0):
        x0 += 1
    while x1 - x0 > 6 and col(x1 - 1):
        x1 -= 1
    return max(0, x0 - 1), max(0, y0 - 1), min(len(grid[0]), x1 + 1), min(len(grid), y1 + 1)


# Grotte Tréfonds : à marée haute, le jeu garde les passages de la marée basse et ne change que le décor.
HIGH = {n: n.replace("High", "Low") for n in MAPS if n.startswith("ShoalCave_HighTide")}
for high, low in HIGH.items():
    to_high = {MAPS[lo]["id"]: MAPS[hi]["id"] for hi, lo in HIGH.items()}
    MAPS[high]["warp_events"] = [{**w, "dest_map": to_high.get(w["dest_map"], w["dest_map"])} for w in MAPS[low]["warp_events"]]


def warp_groups(name):
    """Passages d'une carte : les cases voisines qui mènent au même endroit n'en font qu'un."""
    groups = []
    for i, w in enumerate(MAPS[name]["warp_events"]):
        near = next((g for g in groups if g["dest"] == w["dest_map"] and any(abs(x - w["x"]) + abs(y - w["y"]) == 1 for x, y in g["at"])), None)
        if near:
            near["ids"].append(i); near["at"].append((w["x"], w["y"]))
        else:
            groups.append({"dest": w["dest_map"], "to": w["dest_warp_id"], "ids": [i], "at": [(w["x"], w["y"])]})
    return groups


# Sorte de passage, d'après le comportement de la case dans le code du jeu.
BEHAVIORS = {n: i for i, n in enumerate(re.findall(r"^\s*(MB_\w+),", (ROM / "include/constants/metatile_behaviors.h").read_text(), re.M))}
KINDS = {BEHAVIORS[k]: v for k, v in {"MB_AQUA_HIDEOUT_WARP": "t", "MB_MOSSDEEP_GYM_WARP": "t", "MB_MT_PYRE_HOLE": "h",
                                      "MB_CRACKED_FLOOR_HOLE": "h", "MB_LAVARIDGE_GYM_1F_WARP": "h", "MB_LAVARIDGE_GYM_B1F_WARP": "g"}.items()}
PLAIN = {BEHAVIORS[k] for k in ("MB_NORMAL", "MB_CAVE", "MB_INDOOR_ENCOUNTER", "MB_OCEAN_WATER", "MB_EASTWARD_CURRENT", "MB_WESTWARD_CURRENT", "MB_NORTHWARD_CURRENT", "MB_SOUTHWARD_CURRENT")}  # y marcher ne mène nulle part


def behavior(name, x, y):
    lo = layout(name)
    grid = gbamap.read_blocks(ROM / lo["blockdata_filepath"], lo["width"], lo["height"])
    frlg = lo.get("layout_version") == "frlg"
    first, mid = 640 if frlg else 512, grid[y][x] & 0x3FF
    sym, i = (lo["primary_tileset"], mid) if mid < first else (lo["secondary_tileset"], mid - first)
    size = 4 if frlg else 2
    data = (Path(tileset_dir(sym)) / "metatile_attributes.bin").read_bytes()
    return int.from_bytes(data[i * size:(i + 1) * size], "little") & (0x1FF if frlg else 0xFF)


def found_items(n, x0, y0):
    """Objets posés et cachés d'une carte : [[x, y, nom, 0 visible / 1 caché / 2 piège]]."""
    objs = []
    for o in MAPS[n].get("object_events") or []:
        const = BALLS.get(o.get("script")) if o.get("script") in BALLS else o.get("trainer_sight_or_berry_tree_id") if str(o.get("script")).endswith("FindItem") else None
        if re.search(r"Voltorb|Electrode", str(o.get("script"))) and "ITEM_BALL" in o["graphics_id"]:
            objs.append([(o["x"] - x0) * 16 + 8, (o["y"] - y0) * 16 + 8, ("Voltorbe déguisé en objet" if "Voltorb" in o["script"] else "Électrode déguisée en objet"), 2])
        elif const and item_name(const):
            objs.append([(o["x"] - x0) * 16 + 8, (o["y"] - y0) * 16 + 8, item_name(const), 0])
    for b in MAPS[n].get("bg_events") or []:
        if b["type"] == "hidden_item" and b["item"] != "ITEM_NONE" and item_name(b["item"]):
            objs.append([(b["x"] - x0) * 16 + 8, (b["y"] - y0) * 16 + 8, item_name(b["item"]), 1])
    return objs


# ---------------------------------------------------------------- routes et autres lieux en extérieur
# Portes des bâtiments : (motif de la carte d'arrivée, nom affiché). Noms des panneaux du jeu quand il y en a.
DOORS = [
    (r"PokemonCenter", "Centre Pokémon"), (r"DayCare", "Pension Pokémon"), (r"_Mart", "Boutique Pokémon"), (r"_Gym", "Arène"), (r"Harbor", "Port"),
    (r"MrBrineysHouse", "Maison de M. Marco"), (r"PrettyPetalFlowerShop", "Fleuriste"), (r"SeashoreHouse", "Maison du Bord de Mer"),
    (r"CyclingRoadNorth", "Piste Cyclable (nord)"), (r"CyclingRoadSouth", "Piste Cyclable (sud)"), (r"TrickHouse", "Maison des Pièges"),
    (r"OldLadysRestStop", "Gîte de la Vieille Dame"), (r"WinstrateFamily", "Maison de la famille Stratège"), (r"TrainerHill", "Mont Dresseurs"),
    (r"CableCar|HalePohaku|MaunaKea_Station", "Téléphérique"), (r"GlassWorkshop", "Atelier du Verre"), (r"FossilManiacs", "Maison du Maniaque des Fossiles"),
    (r"LanettesHouse", "Maison d'Annette"), (r"TunnelersRestHouse", "Maison de repos"), (r"WeatherInstitute", "Centre Météo"), (r"SafariZoneEntrance|SafariZone_Entrance", "Parc Safari"),
    (r"BerryMasters", "Maison du Maître des Baies"), (r"DivingTreasureHunters", "Maison du Chasseur de Trésors"), (r"Observatoire", "Observatoire"), (r"RapaVilla", "Villa Toutàmoi"),
    (r"ReserveGraines", "Réserve de graines"), (r"GrotteKyurem", "Grotte de Kyurem"), (r"SvalbardRepaire", "Repaire"), (r"Musee|Museum", "Musée"), (r"Imiloa", "Musée Imiloa"), (r"KilaueaCratere", "Cratère"), (r"HawaiiC4", "Volcan Kilauea"),
    (r"UndergroundPath", "Souterrain"), (r"Route2_ViridianForest", "Forêt de Jade"), (r"Route22_NorthEntrance", "Poste de la Ligue"), (r"Route\d+_\w*(Entrance|EastBuilding)", "Poste de garde"),
    (r"SeaCottage", "Maison de Léo"), (r"FishingHouse", "Maison du Pêcheur"), (r"EmberSpa", "Station thermale"), (r"RocketWarehouse", "Entrepôt Rocket"), (r"ResortGorgeous_House", "Maison"),
    (r"DottedHole", "Trou Points"), (r"DunsparceTunnel", "Tunnel"), (r"TanobyKey", "Clé Tanoby"), (r"AlteringCave", "Grotte Métamo"), (r"TerraCave", "Grotte Terra (par moments)"), (r"MarineCave", "Grotte Marine (par moments)"), (r"SafariZone_Office", "Bureau du Parc Safari"), (r"TrainerTower_", "Tour Dresseurs"),
    (r"DepartmentStore", "Centre commercial"), (r"GameCorner", "Casino"), (r"Condominiums", "Résidence"), (r"Hotel", "Hôtel"), (r"Restaurant", "Restaurant"), (r"BikeShop", "Boutique de vélos"),
    (r"FanClub", "Fan Club Pokémon"), (r"WardensHouse", "Maison du Gardien"), (r"PokemonAcademy|School", "École"), (r"House|Hale$|Maison|Move", "Maison"),
]
# Carte -> nom du plan, quand un lieu en a plusieurs.
GROUND = {"HawaiiKilaueaCratere": "Cratère", "HawaiiMaunaKea": "Sommet"}
SEVII = {"OneIsland_KindleRoad": "kindle-road", "OneIsland_TreasureBeach": "treasure-beach", "TwoIsland_CapeBrink": "cape-brink", "ThreeIsland_BondBridge": "bond-bridge",
         "ThreeIsland_Port": "three-isle-port", "FiveIsland_ResortGorgeous": "resort-gorgeous", "FiveIsland_WaterLabyrinth": "water-labyrinth", "FiveIsland_Meadow": "five-isle-meadow",
         "FiveIsland_MemorialPillar": "memorial-pillar", "SixIsland_OutcastIsland": "outcast-island", "SixIsland_GreenPath": "green-path", "SixIsland_WaterPath": "water-path",
         "SixIsland_RuinValley": "ruin-valley", "SevenIsland_TrainerTower": "trainer-tower", "SevenIsland_SevaultCanyon_Entrance": "canyon-entrance",
         "SevenIsland_SevaultCanyon": "sevault-canyon", "SevenIsland_TanobyRuins": "tanoby-ruins",
         # Villes où un obstacle demande une capacité.
         "ViridianCity": "viridian-city", "PewterCity": "pewter-city", "CeruleanCity": "cerulean-city", "VermilionCity": "vermilion-city", "CeladonCity": "celadon-city",
         "FuchsiaCity": "fuchsia-city", "FourIsland": "four-island", "FiveIsland": "five-island", "TwoIsland": "two-island", "ThreeIsland": "three-island"}


def outdoor_maps(kanto, custom):
    """{lieu: [cartes en extérieur]}"""
    out = defaultdict(list)
    if kanto:
        for n in MAPS:
            m = re.fullmatch(r"Route(\d+)(?:_North|_South)?_Frlg", n)
            key = next((k for k in (f"kanto-route-{m[1]}", f"kanto-sea-route-{m[1]}") if k in BY_KEY), None) if m else SEVII.get(n.replace("_Frlg", ""))
            if key:
                out[BY_KEY[key]].append(n)
        return out
    for n in MAPS:
        m = re.fullmatch(r"(?:Underwater_)?Route(\d+)", n)
        if m and n != "Underwater_Route134":  # petit passage vers le Sanctuaire
            out[BY_KEY[f"hoenn-route-{m[1]}"]].append(n)
    out[BY_KEY["jagged-pass"]].append("JaggedPass")
    out[BY_KEY["mt-chimney"]].append("MtChimney")
    if custom:  # îles d'après-Ligue : le lieu de chaque section de la carte de région
        place_of = {}
        for loc, p in load(DATA / "stinj" / "carte.json").items():
            if int(loc) >= 900000:
                for n in (n for z in p["z"] for n in z["m"] if MAPS[n]["map_type"] in ("MAP_TYPE_ROUTE", "MAP_TYPE_OCEAN_ROUTE", "MAP_TYPE_TOWN")):
                    place_of[MAPS[n]["region_map_section"]] = loc
        for n, m in MAPS.items():
            if m["region_map_section"] in place_of and m["map_type"] in ("MAP_TYPE_ROUTE", "MAP_TYPE_OCEAN_ROUTE", "MAP_TYPE_TOWN"):
                out[place_of[m["region_map_section"]]].append(n)
    return out


def beside(n, x, y):
    """Cartes voisines et leur coin : [(carte, x, y)]."""
    for c in MAPS[n].get("connections") or []:
        d = BY_ID.get(c["map"])
        if d:
            a, b, o = layout(n), layout(d), int(c["offset"])
            spot = {"up": (x + o, y - b["height"]), "down": (x + o, y + a["height"]), "left": (x - b["width"], y + o), "right": (x + a["width"], y + o)}.get(c["direction"])
            if spot:
                yield d, *spot


def joined(names):
    """Assemble les cartes voisines : [{carte: (x, y)}], en cases, un dictionnaire par morceau."""
    left, out = list(names), []
    while left:
        at, todo = {left[0]: (0, 0)}, [left[0]]
        for n in todo:
            for d, x, y in beside(n, *at[n]):
                if d in names and d not in at:
                    at[d] = (x, y)
                    todo.append(d)
        x0, y0 = min(x for x, _ in at.values()), min(y for _, y in at.values())
        out.append({n: (x - x0, y - y0) for n, (x, y) in at.items()})
        left = [n for n in left if n not in at]
    return out


def render_ground(at, slug):
    """Image d'un morceau d'extérieur : (src, largeur, hauteur)."""
    from PIL import Image
    if slug in RENDERED:
        return RENDERED[slug]
    w, h = (max(at[n][i] + layout(n)[k] for n in at) * 16 for i, k in ((0, "width"), (1, "height")))
    im = Image.new("RGB", (w, h), (16, 24, 15))
    path = IMG / f"exterieur-{slug}.png"
    # Autour d'un lieu en plusieurs morceaux, les cartes voisines bouchent les trous, assombries.
    near, todo = {}, [(n, *p) for n, p in at.items()] if len(at) > 1 else []
    for n, x, y in todo:
        for d, a, b in beside(n, x, y):
            if d not in at and d not in near and a * 16 < w and b * 16 < h and a + layout(d)["width"] > 0 and b + layout(d)["height"] > 0:
                near[d] = (a, b)
                todo.append((d, a, b))
    for n, (x, y) in [*near.items(), *at.items()]:
        lo = layout(n)
        pair = (lo["primary_tileset"], lo["secondary_tileset"], lo.get("layout_version"))
        if pair not in PAIRS:
            PAIRS[pair] = make_pair(*pair)
        IMG.mkdir(parents=True, exist_ok=True)
        gbamap.render(PAIRS[pair], gbamap.read_blocks(ROM / lo["blockdata_filepath"], lo["width"], lo["height"]), path)
        part = Image.open(path).convert("RGB")
        for a, b, _, file in obstacles(n):
            part.paste(sprite(file), (a * 16, b * 16), sprite(file))
        if n in near:
            part = Image.blend(part, Image.new("RGB", part.size, (16, 24, 15)), .6)
        im.paste(part, (x * 16, y * 16))
    im.quantize(128, dither=Image.Dither.NONE).save(path, optimize=True)
    RENDERED[slug] = (f"assets/plans/{path.name}?{hashlib.md5(path.read_bytes()).hexdigest()[:6]}", w, h)
    return RENDERED[slug]


WET = {v for k, v in BEHAVIORS.items() if re.search(r"WATER|CURRENT|SEAWEED", k) and "SHALLOW" not in k and "PUDDLE" not in k}


def wet(name, x, y):
    return behavior(name, x, y) in WET


def open_area(grid, least):
    """Cases libres qui tiennent à une étendue d'au moins « least » cases."""
    left = {(x, y) for y, r in enumerate(grid) for x, b in enumerate(r) if not (b >> 10) & 3}
    out = set()
    while left:
        todo = [left.pop()]
        for x, y in todo:
            for c in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if c in left:
                    left.remove(c)
                    todo.append(c)
        if len(todo) >= least:
            out.update(todo)
    return out


def edges(at, names, custom):
    """Sorties à pied ou à la nage : [côté, x, y, lieu, numéro du lieu], au milieu du passage le plus large."""
    out = []
    for n, (x, y) in at.items():
        lo = layout(n)
        w, h = lo["width"], lo["height"]
        grid = gbamap.read_blocks(ROM / lo["blockdata_filepath"], w, h)
        wide = open_area(grid, 4 if n.endswith("_Frlg") else 60)  # à Kanto, des bouts de route derrière les postes de garde
        for c in MAPS[n].get("connections") or []:
            d = BY_ID.get(c["map"])
            side = c["direction"]
            if not d or d in names or side not in ("up", "down", "left", "right") or not custom and FOREIGN.match(d):
                continue
            flat, size, o = side in ("up", "down"), layout(d), int(c["offset"])
            span = range(max(0, o), min(w if flat else h, o + size["width" if flat else "height"]))
            # Seules comptent les cases d'où l'on peut aller loin ; à pied plutôt qu'à la nage.
            spot = lambda i: (i, 0 if side == "up" else h - 1) if flat else (0 if side == "left" else w - 1, i)
            span = [i for i in span if (*spot(i),) in wide]
            dry = [i for i in span if not wet(n, *spot(i))]
            span = dry if len(dry) > 1 else span
            runs = [[]]
            for i in span:
                if runs[-1] and runs[-1][-1] != i - 1:
                    runs.append([])
                runs[-1].append(i)
            best = max(runs, key=len)
            if not best or n.endswith("_Frlg") and len(best) < 2:
                continue  # voisine visible, mais aucun passage
            mid = (best[0] + best[-1] + 1) * 8
            px, py = {"up": (mid, 0), "down": (mid, h * 16), "left": (0, mid), "right": (w * 16, mid)}[side]
            out.append([side[0], x * 16 + px, y * 16 + py, known(d), loc_of(d)])
    return out


FOREIGN = re.compile(r"Groix|Hawaii|Svalbard|Rapa|Grotte")
# Carte d'arrivée -> lieu, quand son nom ne suffit pas.
GOES = [(re.compile(p), k) for p, k in {"SaffronCity_Connection": "saffron-city", "IndigoPlateau_Exterior": "indigo-plateau", "Underwater_Sootopolis": "sootopolis-city", "AlteringCave$": "hoenn-altering-cave",
        "SixIsland_AlteringCave": "kanto-altering-cave", "TanobyRuins_Monean": "monean-chamber", "TanobyRuins_Liptoo": "liptoo-chamber", "TanobyRuins_Weepth": "weepth-chamber", "TanobyRuins_Dilford": "dilford-chamber",
        "TanobyRuins_Scufib": "scufib-chamber", "TanobyRuins_Rixy": "rixy-chamber", "TanobyRuins_Viapois": "viapos-chamber", "SSAnne_Exterior": "ss-anne"}.items()]
GROUND_LOC = {}  # carte -> lieu du site


def loc_of(mapname):
    """Numéro du lieu d'une carte, ou 0."""
    if mapname in GROUND_LOC:
        return int(GROUND_LOC[mapname])
    for pattern, key in GOES:
        if pattern.match(mapname) or pattern.pattern.startswith("TanobyRuins") and pattern.pattern in mapname:
            return int(BY_KEY[key])
    for table in (KANTO,) if mapname.endswith("_Frlg") else (HOENN, ROM_ONLY):
        for key, pattern, building in table:
            if not building and key in BY_KEY and re.match(pattern, mapname):
                return int(BY_KEY[key])
    key = re.sub(r"(?<!^)(?=[A-Z])", "-", mapname.split("_")[0]).lower()
    return int(BY_KEY.get(key, 0)) if re.fullmatch(r"[A-Za-z]+(_Frlg)?", mapname) else 0


def known(mapname):
    """Nom du lieu d'une carte : celui du site, sans les lieux-dits d'après « · »."""
    loc = loc_of(mapname)
    return LOCATIONS[str(loc)][0].split(" · ")[0] if loc else place_name(mapname)


def ground_floors(kanto, items, custom):
    """{lieu: plans en extérieur}"""
    out = {}
    places = outdoor_maps(kanto, custom)
    for loc, names in places.items():
        GROUND_LOC.update({n: loc for n in names})
    for loc, names in places.items():
        floors, parts = [], joined(names)
        zones = {n: z["n"] for z in load(DATA / "stinj" / "carte.json").get(loc, {}).get("z", []) for n in z["m"]} if custom else {}
        for at in parts:
            first = next(iter(at))
            src, w, h = render_ground(at, re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "-", first).replace("_", "-").lower())
            under = first.startswith("Underwater")
            name = GROUND.get(first) or ("Sous l'eau" if under else "En mer" if any(n.startswith("Underwater") for n in names) else LOCATIONS[loc][0])
            if len(parts) > 1 and int(loc) >= 900000 and len({zones.get(n) for n in at}) == 1 and zones.get(first) and not any(n in GROUND for p in parts for n in p):
                name = zones[first]  # deux morceaux séparés : « En mer », « À terre… »
            f = {"n": name, "src": src, "w": w, "h": h, "m": list(at), "t": 1}
            doors, blocks, objs = [], [], []
            for n, (x, y) in at.items():
                for g in warp_groups(n):
                    dest = BY_ID.get(g["dest"])
                    if not dest or dest in at or not custom and FOREIGN.match(dest):
                        continue
                    label_ = next((t for p, t in DOORS if re.search(p, dest)), None)
                    if not label_:
                        label_ = known(dest)
                        if label_ == LOCATIONS[loc][0]:
                            print("porte sans nom :", n, dest)
                    doors.append([*[round((sum(p[k] for p in g["at"]) / len(g["at"]) + o + .5) * 16) for k, o in ((0, x), (1, y))], label_, loc_of(dest)])
                blocks += [[(a + x) * 16, (b + y) * 16, 16, 16, k] for a, b, k, _ in obstacles(n)]
                blocks += [[(a + x) * 16, (b + y) * 16, c * 16, d * 16, "w"] for a, b, c, d in waterfalls(n)]
                if items:
                    objs += found_items(n, -x, -y)
            # Les portes voisines du même bâtiment ne comptent qu'une fois.
            kept = []
            for d in sorted(doors, key=lambda d: (d[1], d[0])):
                if not any(k[2:] == d[2:] and abs(k[0] - d[0]) + abs(k[1] - d[1]) <= 32 for k in kept):
                    kept.append(d)
            if kept:
                f["d"] = [[letter(i), *d] for i, d in enumerate(kept)]
            go = edges(at, set(names), custom)
            if go:
                f["g"] = go
            blocks = [b for b in blocks if 0 <= b[0] < w and 0 <= b[1] < h]
            if blocks:
                f["k"] = sorted(blocks, key=lambda b: ("frcw".index(b[4]), b[1], b[0]))
            objs = [o for o in objs if 0 <= o[0] < w and 0 <= o[1] < h]
            if objs:
                f["o"] = sorted(objs, key=lambda o: (o[3], o[1], o[0]))
            floors.append(f)
        out[loc] = sorted(floors, key=lambda f: f["n"] == "Sous l'eau")
    return out


def letter(i):
    """0 -> A, 25 -> Z, 26 -> AA."""
    return (letter(i // 26 - 1) if i >= 26 else "") + chr(65 + i % 26)


def gba_floors(names, building, items, custom):
    """Étages d'un lieu, du plus haut au plus bas."""
    names = sorted(names, key=lambda n: -label(n)[1])
    index = {n: i for i, n in enumerate(names)}
    groups = {n: warp_groups(n) for n in names}
    def center(n, g):
        _, _, _, x0, y0 = render(n)
        return [round((sum(p[k] for p in g["at"]) / len(g["at"]) - o + .5) * 16) for k, o in ((0, x0), (1, y0))]
    def arrival(g):
        dest = BY_ID.get(g["dest"])
        if dest in index and str(g["to"]).isdigit():
            return dest, next((h for h in groups[dest] if int(g["to"]) in h["ids"]), None)
        return dest, None
    out = []
    # Chaque passage : sa sorte, son arrivée, et s'il ramène au point de départ.
    ways = {}
    for n in names:
        for g in groups[n]:
            dest, h = arrival(g)
            if h:
                seen = [behavior(n, *p) for p in g["at"]]
                ways[n, g["ids"][0]] = {"n": n, "g": g, "to": (dest, h["ids"][0]), "at": center(n, g), "land": center(dest, h),
                                        "kind": next((KINDS[v] for v in seen if v in KINDS), ""), "plain": all(v in PLAIN for v in seen)}
    fallen = {w["to"] for w in ways.values() if w["kind"] in ("h", "g")}
    for k, w in ways.items():
        if w["plain"] and k in fallen:
            w["kind"] = "l"  # point de chute : on y arrive, on n'en repart pas
    order = sorted(ways, key=lambda k: (abs(label(k[0])[1]), names.index(k[0]), *((ways[k]["at"][1], ways[k]["at"][0]) if ways[k]["kind"] == "t" else (k[1], 0))))
    name_of, numbers, letters = {}, 0, 0
    for k in order:
        w = ways[k]
        if k in name_of or w["kind"] == "l":
            continue
        if w["kind"] == "t":
            letters += 1
            name_of[k] = f"T{letters}"
        else:
            # Deux portes voisines vers le même endroit portent le même numéro.
            twin = next((o for o in name_of if o[0] == k[0] and ways[o]["to"] == w["to"] and not ways[o]["kind"] and not w["kind"]
                         and max(abs(ways[o]["at"][i] - w["at"][i]) for i in (0, 1)) <= 64), None)
            if twin:
                name_of[k] = name_of[twin]
                continue
            numbers += 1
            name_of[k] = numbers
        back = ways.get(w["to"])
        if back and back["to"] == k and back["kind"] != "l":
            if w["kind"] == "t":  # chaque téléporteur a son repère à lui : T1 et T2 se répondent
                letters += 1
                name_of[w["to"]] = f"T{letters}"
            else:
                name_of[w["to"]] = name_of[k]
    for n in names:
        src, w, h, x0, y0 = render(n)
        text = label(n)[0]
        f = {"n": " · ".join(filter(None, [building, text])) or "Plan", "src": src, "w": w, "h": h, "m": [n]}
        if building:
            f["b"] = 1
        rows = []
        for g in groups[n]:
            dest, a = arrival(g)
            at = center(n, g)
            if a:
                k = (n, g["ids"][0])
                w = ways[k]
                if w["kind"] == "l":
                    # Repère du point de chute : les numéros des trous qui y mènent.
                    for o, from_ in ways.items():
                        if from_["to"] == k and from_["kind"] in ("h", "g"):
                            rows.append([name_of[o], *at, index[o[0]], *from_["at"], "l"])
                    continue
                there = name_of.get(w["to"]) if ways[w["to"]]["kind"] != "l" else None
                one_way = there != name_of[k] and not (w["kind"] == "t" and ways[w["to"]]["to"] == k)
                rows.append([name_of[k], *at, index[dest], *center(dest, a), *([w["kind"]] if w["kind"] or one_way else []), *([there or "", 1] if one_way else [there] if w["kind"] == "t" else [])])
            elif dest and "Elevator" in dest:
                rows.append(["", *at, "l'ascenseur"])
            elif dest and dest not in index and (custom or not re.match(r"Groix|Hawaii|Svalbard|Rapa|Grotte", dest)):
                rows.append(["", *at, place_name(dest)])
                f["e"] = 1
        if rows:
            f["x"] = sorted(rows, key=lambda r: (r[0] == "", isinstance(r[0], str), int(r[0][1:] or 0) if isinstance(r[0], str) else r[0]))
        # Obstacles : [x, y, largeur, hauteur, sorte], en pixels du plan.
        blocks = [[(x - x0) * 16, (y - y0) * 16, 16, 16, k] for x, y, k, _ in obstacles(n)]
        blocks += [[(x - x0) * 16, (y - y0) * 16, a * 16, b * 16, "w"] for x, y, a, b in waterfalls(n)]
        blocks = [b for b in blocks if 0 <= b[0] < f["w"] and 0 <= b[1] < f["h"]]
        if blocks:
            f["k"] = sorted(blocks, key=lambda b: ("frcw".index(b[4]), b[1], b[0]))
        if items:
            objs = found_items(n, x0, y0)
            if objs:
                f["o"] = sorted(objs, key=lambda o: (o[3], o[1], o[0]))
        out.append(f)
    return out


# Salle à part sur la même carte du jeu, montrée en grand sur son propre plan :
# carte -> (fin de la partie gauche, début de la salle, en pixels, nom de la salle).
SPLIT = {"AquaHideout_B1F": (544, 640, "salle des téléporteurs")}


def split_rooms(floors):
    from PIL import Image
    for i, f in enumerate(floors):
        if f["m"][0] not in SPLIT:
            continue
        end, start, name = SPLIT[f["m"][0]]
        path = IMG.parent.parent / f["src"].split("?")[0]
        im = Image.open(path)
        parts = []
        for suffix, box in (("-a", (0, 0, end, f["h"])), ("-b", (start, 0, f["w"], f["h"]))):
            part = path.with_name(path.stem + suffix + ".png")
            im.crop(box).save(part, optimize=True)
            parts.append((f"assets/plans/{part.name}?{hashlib.md5(part.read_bytes()).hexdigest()[:6]}", box[2] - box[0]))
        old = [{**g, "x": [list(x) for x in g.get("x", [])]} for g in floors]
        for g in old:
            for x in g["x"]:
                if len(x) > 4:
                    room = x[3] == i and x[4] >= start
                    x[3] += x[3] > i or room
                    x[4] -= start if room else 0
        side = lambda rows, room, k: [[*r[:k], r[k] - (start if room else 0), *r[k + 1:]] for r in rows if (r[k] >= start) == room]
        f = old[i]
        two = [{**f, "n": f["n"] + (f" · {name}" if room else ""), "src": parts[room][0], "w": parts[room][1], "x": side(f["x"], room, 1),
                **({"o": side(f["o"], room, 0)} if "o" in f else {})} for room in (False, True)]
        two[0]["s"], two[1]["s"] = i + 1, i  # chaque partie renvoie à l'autre
        return split_rooms_done(old[:i] + two + old[i + 1:])
    return floors


# Chemins à suivre, calculés sur les cartes du jeu : lieu -> [(titre, carte, x, y)].
ROUTES = {"team-aqua-hideout": [("Aller jusqu'à Matthieu", "AquaHideout_B2F", 23, 19), ("Aller jusqu'aux objets du bureau (Master Ball)", "AquaHideout_B1F", 15, 9)]}


def route(floors, title, name, x, y):
    """Le plus court chemin, en passages, de l'entrée du lieu à une case : {t, s: [[étage, passage]]}."""
    grids = {f["m"][0]: gbamap.read_blocks(ROM / layout(f["m"][0])["blockdata_filepath"], layout(f["m"][0])["width"], layout(f["m"][0])["height"]) for f in floors}
    warps = {(n, w["x"], w["y"]): w for n in grids for w in MAPS[n]["warp_events"]}

    def walk(n, x, y):
        seen, todo = {(x, y)}, [(x, y)]
        for a, b in todo:
            for c in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if c not in seen and 0 <= c[0] < len(grids[n][0]) and 0 <= c[1] < len(grids[n]) and (not (grids[n][c[1]][c[0]] >> 10) & 3 or (n, *c) in warps):
                    seen.add(c)
                    if (n, *c) not in warps:  # on ne traverse pas un passage sans le prendre
                        todo.append(c)
        return seen

    def row(n, x, y):
        """Le passage [étage, rang] dessiné à cette case."""
        _, _, _, x0, y0 = render(n)
        for i, f in enumerate(floors):
            left = SPLIT[n][1] if n in SPLIT and i and floors[i - 1]["m"] == f["m"] else 0
            for j, r in enumerate(f.get("x", [])):
                if f["m"][0] == n and len(r) > 4 and (r[1] + left, r[2]) == ((x - x0) * 16 + 8, (y - y0) * 16 + 8):
                    return [i, j]

    first = next((k, w) for k, w in warps.items() if BY_ID.get(w["dest_map"]) not in grids)[0]
    todo, done = [(first, [])], {first}
    for (n, a, b), steps in todo:
        area = walk(n, a, b)
        if n == name and (x, y) in area:
            return {"t": title, "s": steps}
        for c in sorted(area):
            w = warps.get((n, *c))
            if w and BY_ID.get(w["dest_map"]) in grids:
                to = MAPS[BY_ID[w["dest_map"]]]["warp_events"][int(w["dest_warp_id"])]
                k = (BY_ID[w["dest_map"]], to["x"], to["y"])
                if k not in done:
                    done.add(k)
                    todo.append((k, [*steps, row(n, *c)]))
    raise SystemExit(f"pas de chemin : {title}")


def split_rooms_done(floors):
    for f in floors:
        for k in ("x", "o"):
            if k in f and not f[k]:
                del f[k]
    return floors


def join_same(floors):
    """Réunit les salles identiques : cabines de L'Océane, paliers de Roc Nombri."""
    base = lambda f: f["m"][0].replace("_Frlg", "")
    def kind(f):
        m = re.match(r"(SSAnne_\w+_Room)\d|(NavelRock_(?:Up|Down|SummitPath_|BasePath_))", base(f))
        return m and (m[1] or m[2])
    groups = defaultdict(list)
    for i, f in enumerate(floors):
        if kind(f):
            groups[kind(f) + (f["src"].split("?")[1] if "SSAnne" in kind(f) else "")].append(i)
    into = {}
    for k, ids in groups.items():
        if len(ids) < 2:
            continue
        ids.sort(key=lambda i: abs(label(floors[i]["m"][0])[1]))
        f = floors[ids[0]]
        into.update({i: ids[0] for i in ids})
        if "SSAnne" in k:
            nums = [int(re.search(r"Room(\d)", base(floors[i]))[1]) for i in ids]
            f["n"] = f["n"].split(" · ")[0] + f" · cabines {min(nums)} à {max(nums)}"
            f["c"] = f"{len(ids)} cabines construites de la même façon."
            rows = sorted((x for i in ids for x in floors[i].get("x", [])), key=lambda x: x[0])
            f["x"] = [[[x[0] for x in rows], *rows[0][1:]]]
            objs = [[o[0], o[1], f"{o[2]} (cabine {n})", o[3]] for i, n in zip(ids, nums) for o in floors[i].get("o", [])]
            if objs:
                f["o"] = objs
        else:
            last = floors[ids[-1]]
            out = next(x for x in last["x"] if x[3] not in ids)
            f["n"] = f"{f['n'].split()[0]} ({len(ids)} paliers)"
            f["c"] = f"{len(ids)} paliers presque identiques à la suite, sans rien d'autre à y trouver."
            way = next(x for x in f["x"] if x[3] in ids)
            f["x"] = [x for x in f["x"] if x is not way] + [[out[0], way[1], way[2], *out[3:]]]
            for x in floors[out[3]]["x"]:
                if x[3] == ids[-1]:
                    x[4:] = way[1:3]
    kept = [i for i in range(len(floors)) if into.get(i, i) == i]
    rank = {i: kept.index(into.get(i, i)) for i in range(len(floors))}
    for i in kept:
        for x in floors[i].get("x", []):
            if len(x) > 4:
                x[3] = rank[x[3]]
                if len(x) > 7 and isinstance(x[7], int):
                    x[7] = (x[7],)
    # Les numéros se suivent sans trou.
    # (les cabines réunies gardent ceux de leurs portes, présents dans le couloir)
    used = {n: j + 1 for j, n in enumerate(sorted({x[0] for i in kept for x in floors[i].get("x", []) if isinstance(x[0], int)}))}
    for i in kept:
        for x in floors[i].get("x", []):
            if len(x) > 7 and isinstance(x[7], tuple):
                x[7] = used.get(x[7][0], "")
            if isinstance(x[0], int):
                x[0] = used[x[0]]
            elif isinstance(x[0], list):  # « 11-15, 17 »
                runs = []
                for n in sorted(used[n] for n in x[0]):
                    if runs and n == runs[-1][1] + 1:
                        runs[-1][1] = n
                    else:
                        runs.append([n, n])
                x[0] = ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in runs)
    return [floors[i] for i in kept]


def gba_game(tables, items, custom=False, only=None, skip=None, note=""):
    """{lieu: étages} d'un jeu GBA."""
    out = defaultdict(list, ground_floors(tables is KANTO, items, custom) if not only else {})
    for key, pattern, building in tables:
        loc = BY_KEY.get(key)
        names = [n for n in MAPS if re.match(pattern, n) and n.endswith("_Frlg") == (tables is KANTO) and not re.search(r"Unused|Elevator", n) and not (skip and skip.match(n))]
        if not loc or not names:
            print("lieu ou cartes introuvables :", key, pattern)
            continue
        if only and key not in only:
            continue
        floors = join_same(split_rooms(gba_floors(names, building, items, custom)))
        if key in ROUTES:
            floors[0]["r"] = [route(floors, *r) for r in ROUTES[key]]
        shift = len(out[loc])
        for f in floors:
            for r in f.get("x", []):
                if len(r) > 4:
                    r[3] += shift
            if f["m"][0] in ("DesertRuins", "IslandCave", "AncientTomb"):
                f["c"] = "Deux salles semblables : la seconde, en haut, s'ouvre une fois l'énigme résolue."
            if "LostCave_Room" in f["m"][0]:
                f["c"] = "Labyrinthe : une mauvaise sortie ramène à la salle 1."
            if note:
                f["c"] = note
        out[loc] += floors
    return out


# ---------------------------------------------------------------- Poképédia
# Titres des pages qui ne portent pas le nom du lieu donné par PokeAPI.
PAGES = {"Tour CHETIFLOR": "Tour Chétiflor", "Puits RAMOLOSS": "Puits Ramoloss", "Tourb'Iles": "Tourb'Îles", "Iles Ecume": "Îles Écume", "Ile de Fer": "Île de Fer",
         "Grotte Revèche": "Grotte des Égarés", "Cave TAUPIQUEUR": "Grotte Taupiqueur", "Ile Nouvellelune": "Île Nouvellelune"}
# Bâtiments d'une ville : (page, lieu, nom affiché)
BUILDINGS = [("Repaire Rocket", "celadon-city", "Repaire Rocket"), ("Centre commercial de Céladopole", "celadon-city", "Centre commercial"), ("Sylphe SARL", "saffron-city", "Sylphe SARL"),
             ("Grotte Argentée", "mt-silver", "")]
SKIP = {"Plateau Indigo", "Centre Spatial d'Algatia", "Lac Colère", "Pyrite", "Phénacit", "Suerebe", "Station Service", "Salle Originelle", "Music-Hall", "Tour Combat", "Chemin Île 3",
        "Baie Vaguelone", "Trouée Cachée", "Clairière Réflexion", "Aquatube", "Pokéwalker", "Forêt Blanche", "Caverne des Esprits", "Phare Panorama", "Mont Bataille",
        "Colonnes Lances", "Temple de Sinnoh", "Centre Spatial"}
SKIP_PLACES = {"Espace Guide", "C. Com. Voilaroc", "Sentier Carillon", "Clairière Réflexion", "Grotte Argentée"}  # renvoient à la page d'un lieu voisin, qui a déjà ses plans
# Légendes de photos ou de combats, qui ne sont pas des plans.
NOT_PLANS = re.compile(r"[Vv]ue extérieure|[Cc]ombat |Rencontre|Cabinet|Bureau|Artwork|Utiliser|Poste de pilotage|Terrasse|au printemps…|Concept art|Boss |Souvenir de|Badge|Chenal 127|Kalem|Et son intérieur")
# Images vérifiées une à une : façades et captures d'écran à écarter (nom du fichier)…
NOT_PLAN_FILES = {"Tour Titanite", "démo SL", "Grotte Origine 1 ROSA", "Grotte Origine 5 SaA", "Grotte Origine 6 SaA", "Ruines Désert.png"}
# … et noms que la légende donne mal.
FILE_NAMES = {
    "Frégate Plasma Extérieur": "Pont", "Frégate Plasma Avant": "RDC · avant", "Frégate Plasma Coque": "RDC · coque", "Frégate Plasma Arrière": "RDC · arrière",
    "Frégate Plasma Bâbord": "1er sous-sol · bâbord", "Frégate Plasma Couloir": "1er sous-sol · couloir", "Frégate Plasma Tribord": "1er sous-sol · tribord",
    "Frégate Plasma Salle de Ghetis": "2e sous-sol · salle de Ghetis", "Frégate Plasma Salle de Kyurem": "2e sous-sol · salle de Kyurem",
    "Aquaria rdc cabine": "RDC · cabines", "Aquaria cabines": "RDC · cabines", "Palais de N 2 est": "2e étage · partie est",
    "Mont Argenté HGSS": "Extérieur", "Grotte Argentée extérieur OAC": "Extérieur", "Grotte Argentée OAC": "Intérieur (tous les étages)",
    "Tour Carillon HGSS": "Abords", "Tour Ferraille OAC": "Abords", "Forêt Vestigion Extérieur": "Extérieur", "Forêt Vestigion": "Forêt",
    "Manoir Pokémon (Sinnoh) extérieur": "Manoir · extérieur", "Manoir Pokémon (Sinnoh) intérieur": "Manoir · intérieur",
    "Château Rocket - RDC USUL": "RDC", "Château Rocket - RDC Ouest": "RDC · ouest", "Château Rocket - RDC Est": "RDC · est",
    "Château Rocket - Étage Ouest": "1er étage · ouest", "Château Rocket - Étage Est": "1er étage · est",
}
NO_PLANS = {"scarlet-violet", "sword-shield", "legends-arceus", "brilliant-diamond-shining-pearl"}  # captures d'écran seulement
# Suffixes des images et modèles de version -> groupes de versions du site.
CODES = {"RBJ": ["red-blue", "yellow"], "RB": ["red-blue"], "RV": [], "J": ["yellow"], "OAC": ["gold-silver", "crystal"], "OA": ["gold-silver"], "C": ["crystal"],
         "RFVF": [], "RSE": ["ruby-sapphire"], "RS": ["ruby-sapphire"], "RU": ["ruby-sapphire"], "SA": ["ruby-sapphire"], "E": [],
         "DP": ["diamond-pearl"], "DPP": ["diamond-pearl", "platinum"], "PT": ["platinum"], "HGSS": ["heartgold-soulsilver"],
         "NB": ["black-white"], "N2B2": ["black-2-white-2"], "NB2": ["black-2-white-2"], "NO2": ["black-2-white-2"], "BL2": ["black-2-white-2"],
         "XY": ["x-y"], "ROSA": ["omega-ruby-alpha-sapphire"], "RUO": ["omega-ruby-alpha-sapphire"], "SAA": ["omega-ruby-alpha-sapphire"],
         "SL": ["sun-moon"], "USUL": ["ultra-sun-ultra-moon"], "LGPE": ["lets-go-pikachu-lets-go-eevee"], "EB": ["sword-shield"],
         "DEPS": ["brilliant-diamond-shining-pearl"], "LPA": ["legends-arceus"], "EV": ["scarlet-violet"], "LPZA": ["legends-za"], "COLO": ["colosseum"], "XD": ["xd"]}
ONE_GAME = {"NO2": "black-2", "BL2": "white-2", "RU": "ruby", "SA": "sapphire", "RUO": "omega-ruby", "SAA": "alpha-sapphire"}
# Génération en toutes lettres : le groupe dépend de la région.
BY_REGION = {"kanto": {"Première": "RBJ", "Deuxième": "OAC", "Troisième": "RFVF", "Quatrième": "HGSS"}, "johto": {"Deuxième": "OAC", "Quatrième": "HGSS"},
             "hoenn": {"Troisième": "RSE", "Sixième": "ROSA"}, "sinnoh": {"Quatrième": "DPP"}}
DEFAULT = {"sinnoh": ["diamond-pearl", "platinum"], "unova": ["black-white", "black-2-white-2"], "kalos": ["x-y"], "orre": ["colosseum"]}
# Plans sans version dans leur nom : un jeu prend le plan de l'autre quand il n'a rien.
SIBLING = {"platinum": ("diamond-pearl", "Plan de Diamant et Perle."), "black-2-white-2": ("black-white", "Plan de Noir et Blanc."),
           "black-white": ("black-2-white-2", "Plan de Noir 2 et Blanc 2."), "yellow": ("red-blue", "Plan de Rouge et Bleu."),
           "lets-go-pikachu-lets-go-eevee": ("firered-leafgreen", "")}
SCREENS = {(160, 144), (240, 160), (256, 192), (256, 384), (400, 240), (320, 240), (320, 288), (240, 112), (256, 160), (250, 188), (251, 190), (251, 192), (251, 190)}


def api(**params):
    """Requête à l'API de Poképédia, gardée dans le dossier de cache."""
    body = urllib.parse.urlencode(dict(action="query", format="json", formatversion=2, **params)).encode()
    path = CACHE / f"{hashlib.md5(body).hexdigest()}.json"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request("https://www.pokepedia.fr/api.php", body, {"User-Agent": "Mozilla/5.0 (PkmnDEX)"})
        path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        time.sleep(.3)
    return load(path)["query"]


def chunks(items, n=50):
    return [items[i:i + n] for i in range(0, len(items), n)]


def wiki_pages(titles):
    """{titre demandé: texte de la page}"""
    out = {}
    for part in chunks(sorted(titles)):
        q = api(prop="revisions", rvprop="content", rvslots="main", redirects=1, titles="|".join(part))
        text = {p["title"]: p["revisions"][0]["slots"]["main"]["content"] for p in q["pages"] if "revisions" in p}
        step = {r["from"]: r["to"] for r in q.get("normalized", []) + q.get("redirects", [])}
        for t in part:
            to = t
            while to in step:
                to = step[to]
            if to in text:
                out[t] = (to, text[to])
    return out


def galleries(text):
    """Images d'une page avant les sections anime et cartes : (titres, légende de la galerie, fichier, légende)."""
    text = re.split(r"^==\s*(?:Dans le (?:dessin|\[\[Jeu)|Dans les dessins)", text, flags=re.M)[0]
    for g in re.finditer(r"<gallery([^>]*)>(.*?)</gallery>", text, re.S):
        heads = re.findall(r"^(?:;|(=+)\s*)(.+?)\s*=*\s*$", text[:g.start()], re.M)
        cap = re.search(r'caption="([^"]*)"', g[1])
        for line in g[2].strip().split("\n"):
            file, _, legend = line.partition("|")
            file = re.sub(r"^\s*(?:Fichier|File|Image)\s*:", "", file, flags=re.I).replace("_", " ").strip(" \u200e")
            if file:
                yield [h[1] for h in heads[-2:]], cap[1] if cap else "", file[0].upper() + file[1:], legend.strip("| ")


def plain(s):
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    return html.unescape(re.sub(r"<[^>]+>|''+", "", s)).strip()


ORDINAL = {w: i + 1 for i, w in enumerate("premier deuxième troisième quatrième cinquième sixième septième huitième neuvième dixième onzième".split())}


def floor_of(text):
    """Étage dit par une légende : nombre ou None."""
    t = text.lower()
    if re.search(r"rez-de-chaus?sée", t):
        return 0
    m = re.search(r"(premier|deuxième|troisième|quatrième|cinquième|sixième|septième|huitième|neuvième|dixième|onzième|\b\d+(?:er|e)) (étage|sous-sol)", t)
    if m:
        n = ORDINAL.get(m[1]) or int(re.match(r"\d+", m[1])[0])
        return n if m[2] == "étage" else -n
    m = re.search(r"sous-sols? -?(\d+)", t)
    if m:
        return -int(m[1])
    return -1 if re.search(r"\b(le )?sous-sol\b", t) else None


def caption_name(legend, title, heads, building):
    """Nom d'étage lisible tiré de la légende d'une image."""
    t = re.sub(r"vue d'ensemble(?: de la ville)?|«.*?»|\(\s*\)|capture d'écran", "", plain(legend), flags=re.I)
    t = re.sub(r"\(?(?:Première|Deuxième|Troisième|Quatrième|Cinquième|Sixième|Septième) génération\)?", "", t)
    t = re.sub(r"\(\s*\)|\(Pokémon Versions?[^)]*\)", "", t).strip(" .,")
    t = re.sub(r"\s+(?:dans|sur)$", "", t)
    if re.match(r"(?:Plan|Carte)\b", t):
        t = ""
    # La légende ne dit pas l'étage : le titre de la section, si.
    if floor_of(t) is None and heads and (floor_of(heads[-1]) is not None or heads[-1] in ("Toit", "Extérieur") and not t):
        t = heads[-1]
    n = floor_of(t) if t else None
    words = {w for w in re.findall(r"\w{4,}", title.lower())}
    if n is not None and not re.search(r"sous-sols \d|, à gauche,|, puis", t, re.I):
        extra = re.search(r"\(([^)]+)\)|, (partie .+)|\b(gauche|droite)\b", t)
        side = next((g for g in extra.groups() if g), "") if extra else ""
        name = floor_name(n) + (f" · {side.strip(' .')}" if side else "")
    else:
        name = re.sub(r"\s+", " ", t.strip("() ")).split(", ")[0].strip(" .,")
        name = re.sub(r"^(?:L'|Le |La |Les )(?=\w)", "", name)
        cut = re.match(r"(.+?) (?:de la |du |de l'|des |de |d')(.+)$", name)
        if set(re.findall(r"\w{4,}", name.lower())) <= words | {"asséché"} and "asséché" not in name:
            name = ""
        elif cut and words & set(re.findall(r"\w{4,}", cut[2].lower())):
            name = cut[1]
        name = name[:1].upper() + name[1:]
    return " · ".join(filter(None, [building, name])), n


def codes_of(heads, cap, file, legend, region):
    """Groupes de versions d'une image : sa légende, son nom, puis la galerie et le titre de section."""
    tags = lambda s: [c.upper() for c in re.findall(r"\{\{\s*(?:[Jj]eu|[Ss]up|[Aa]bréviation)\|([^|}]+)", s)]
    name = re.sub(r"\.\w+$", "", file)
    suffix = [w for w in re.findall(r"[A-Za-z0-9]+", name)[-3:] if w.upper() in CODES and w not in ("C", "E", "J") or w in ("C", "E", "J") and name.endswith(" " + w)]
    for found in (tags(legend), [w.upper() for w in suffix[-1:]], tags(cap), tags(heads[-1]) if heads else []):
        found = [c for c in found if c in CODES]
        if found:
            return found
    for text in (legend, *reversed(heads)):
        m = re.search(r"(Première|Deuxième|Troisième|Quatrième|Sixième) génération", text)
        if m and m[1] in BY_REGION.get(region, {}):
            return [BY_REGION[region][m[1]]]
        if "Rubis et Saphir" in text:
            return ["RS"]
        if re.search(r"Noir et Blanc\b(?! 2)", text):
            return ["NB"]
        if "Émeraude" in text:
            return ["E"]
    return None


WORDS = re.compile(r"étage|sous-sol|chaus?sée|salle|entrée|vue d.ensemble|\bplan\b|toit|sommet|partie|côté|extérieur|intérieur|grotte|niveau|versant|caverne|sortie|pièce|chambre|chemin|crique|pont|coque|ascension|descente|forêt|hall|carte (?:des|de la) |bibliothèque|entrepôt|clairière", re.I)
TOWNISH = re.compile(r"^(Route|Chenal|Bourg|Village|Mer |Plage)\b")


key_of = lambda loc: LOCATIONS[loc][2]


def wiki_plans():
    """{groupe: {lieu: étages}}"""
    locs = {k: v for k, v in LOCATIONS.items() if int(k) < 900000 and v[1] and not TOWNISH.match(v[0]) and not re.search(r"-(city|town|village)$|^(hoenn|kanto|sinnoh|johto|unova|kalos|alola|galar)-(sea-)?route", v[2])}
    wanted = defaultdict(list)
    for k, v in locs.items():
        wanted[PAGES.get(v[0], v[0])].append((k, v[1], ""))
    for page, key, building in BUILDINGS:
        wanted[page].append((BY_KEY[key], LOCATIONS[BY_KEY[key]][1], building))
    pages = wiki_pages(list(wanted) + [f"{t} ({r})" for t, r in (("Route Victoire", "Unys"), ("Route Victoire", "Kanto"), ("Route Victoire", "Sinnoh"), ("Grotte Métamo", "Hoenn"))])
    found = []
    region_fr = {"unova": "Unys", "kanto": "Kanto", "sinnoh": "Sinnoh", "hoenn": "Hoenn"}
    for asked, places in wanted.items():
        for loc, region, building in places:
            title = pages.get(f"{asked} ({region_fr.get(region)})") or pages.get(asked)
            if not title or title[0] in SKIP or asked in SKIP_PLACES and key_of(loc) != "mt-silver" or TOWNISH.match(title[0]):
                continue
            for heads, cap, file, legend in galleries(title[1]):
                if re.search(r"Localisation|^Map |animé|\b(matin|nuit|soirée|jour|anime)\b|^(PG|PO|LV|AG|DP|EP)\d+ |^Miniature|Bêta", file) or not re.search(r"\.png$", file, re.I):
                    continue
                if re.search(r"Localisation|Animation|Captures|Générations", " ".join(heads[-1:])) or "écran" in cap or "capture d'écran" in legend:
                    continue
                if "inclinée" in " ".join(heads) and asked in ("Grotte Granite", "Grotte Origine"):
                    continue  # les mêmes étages ont déjà leur vue de dessus
                if not WORDS.search(" ".join([plain(legend), cap, *heads[-1:]])) and "Imagerie" not in heads[-1:]:
                    continue
                found.append((loc, region, building, heads, cap, file, legend, title[0]))
    info = {}
    for part in chunks(sorted({f[5] for f in found})):
        for p in api(prop="imageinfo", iiprop="url|size", titles="|".join("Fichier:" + t for t in part))["pages"]:
            if "imageinfo" in p:
                i = p["imageinfo"][0]
                info[p["title"].split(":", 1)[1]] = (i["url"], i["width"], i["height"])
    out, page_of = defaultdict(lambda: defaultdict(list)), {}
    played = defaultdict(set)
    for v in load(DATA / "index.json")["versions"]:
        for loc in load(DATA / "locations.json")["byVersion"].get(v["key"], []):
            played[v["vg"]].add(str(loc))
    for loc, region, building, heads, cap, file, legend, title in found:
        i = info.get(file)
        text = plain(legend)
        if not i or (i[1], i[2]) in SCREENS or i[1] * i[2] < 15000 or NOT_PLANS.search(text):
            continue
        codes = codes_of(heads, cap, file, legend, region)
        groups = [g for c in codes for g in CODES[c]] if codes else [g for g in DEFAULT.get(region, []) if loc in played[g] or not any(loc in p for p in played.values())]
        if not codes and not WORDS.search(text + " " + " ".join(heads)):
            continue
        name, n = caption_name(legend, title, heads, building)
        if n is None and (i[1], i[2]) in ((1280, 720), (1920, 1080)):
            continue  # capture d'écran des jeux sur Switch
        name = re.sub(r"^Dans$", "Intérieur", name or "")
        if name.count("(") > name.count(")"):
            name = re.sub(r"\s*\([^)]*$", "", name)
        plainfile = file.replace("_", " ")
        if any(t in plainfile for t in NOT_PLAN_FILES) or building and name.endswith("Extérieur"):
            continue
        name = next((v for k, v in FILE_NAMES.items() if plainfile.startswith(k)), name)
        if re.match(r"Château Rocket", plainfile):
            n = floor_number(name)
        f = {"n": name or "Vue d'ensemble", "src": i[0], "w": i[1], "h": i[2], **({"b": 1} if building else {})}
        only = [ONE_GAME[c] for c in codes or [] if c in ONE_GAME]
        if only:
            f["v"] = only
        for g in dict.fromkeys(groups):
            if g in NO_PLANS or (g == "ruby-sapphire" and key_of(loc) == "mirage-tower"):
                continue  # la Tour Mirage n'existe que dans Émeraude
            page_of[loc] = title
            if not any(x["src"] == f["src"] and x["n"] == f["n"] for x in out[g][loc]):
                out[g][loc].append({**f, "_n": n, "_b": building})
    # Un jeu de la même paire sans plan à lui prend celui de l'autre, à condition que le lieu y existe.
    for g, (other, note) in SIBLING.items():
        if g not in out and other not in out:
            continue
        for loc, floors in list(out.get(other, {}).items()):
            if loc in played[g] and len(floors) > 1 >= len(out[g].get(loc, [])) and not any("c" in f for f in floors) or loc in played[g] and loc not in out[g]:
                out[g][loc] = [{**f, "c": note} for f in floors]
    for g, places in out.items():
        for loc in list(places):
            # Deux numéros de lieu pour une même page : garder celui du jeu.
            if loc not in played[g] and any(page_of[o] == page_of[loc] and o in played[g] for o in places if o != loc):
                del places[loc]
                continue
            floors = [f for b in dict.fromkeys(f["_b"] for f in places[loc]) for f in sort_floors([x for x in places[loc] if x["_b"] == b])]
            seen = defaultdict(int)
            for f in floors:
                f.pop("_b")
                k = (f["n"], str(f.get("v")))
                seen[k] += 1
                if seen[k] > 1:
                    f["n"] += f" ({seen[k]})"
            places[loc] = floors
    return out


def sort_floors(floors):
    """Du plus haut au plus bas ; les salles sans étage gardent la place qu'elles ont sur Poképédia."""
    rank, ranked = None, []
    up = [f["_n"] for f in floors if f["_n"] is not None]
    for i, f in enumerate(floors):
        text = f["n"].lower()
        if f["_n"] is not None:
            rank = f["_n"]
            r = rank
        elif re.search(r"extérieur", text):
            r = .5
        elif re.search(r"sommet|toit", text):
            r = 99
        elif re.search(r"entrée", text):
            r = .4
        else:
            r = (rank if rank is not None else 0) - .01 if up else -i
        ranked.append((-r, i, f))
    out = [f for _, _, f in sorted(ranked, key=lambda t: t[:2])]
    for f in out:
        f.pop("_n")
    return out


# ---------------------------------------------------------------- zones de rencontre
# Sous-zones de PokeAPI dont le nom ne dit pas l'étage : motif du nom de zone -> motif du nom de carte ou d'étage.
LINKS = {
    "shoal-cave": [("Marée basse", "LowTide(Entrance|Inner)"), ("Marée haute", "HighTide"), ("1er sous-sol", "StairsRoom"), ("2e sous-sol", "LowerRoom"), ("3e sous-sol", "IceRoom")],
    "meteor-falls": [("^$|Zone principale", "1F_1R"), ("Arrière-salle$", "1F_2R"), ("petite salle", "B1F_2R"), ("1er sous-sol", "B1F_1R")],
    "granite-cave": [("RDC · petite salle", "StevensRoom|fresques|Pierre"), ("RDC$", "_1F|RDC$")],
    "sky-pillar": [("Sommet", "Top|Sommet")], "mt-pyre": [("Extérieur", "Exterior|Extérieur"), ("Sommet", "Summit|[Ss]ommet")],
    "new-mauville": [("Entrée", "Entrance"), ("^$|Zone principale", "Inside")], "cave-of-origin": [("Entrée", "Entrance|Entrée")],
    "mt-ember": [("Sommet", "Summit_"), ("RDC", "RubyPath_1F"), ("1er sous-sol", "RubyPath_B1F"), ("2e sous-sol", "RubyPath_B2F"), ("3e sous-sol", "RubyPath_B3F"),
                 ("^$|Zone principale", "Exterior"), ("Grotte|Intérieur", "SummitPath")],
    "icefall-cave": [("Entrée", "Entrance"), ("Cascade", "Back"), ("RDC", "_1F"), ("1er sous-sol", "_B1F")],
    "lost-cave": [("Salles à objets", "Room1[1-4]")],
    "iron-island": [("1er sous-sol · gauche", "1er sous-sol · partie ouest"), ("1er sous-sol · droite", "1er sous-sol · partie est"), ("2e sous-sol · gauche", "2e sous-sol · partie ouest"),
                    ("2e sous-sol · droite", "2e sous-sol · partie est"), ("3e sous-sol", "Sortie"), ("^$|Zone principale", "^Extérieur")],
    "mt-mortar": [("Partie haute", "1er étage"), ("Partie basse", "RDC"), ("RDC", "Entrée"), ("1er sous-sol", "1er sous-sol")],
    "dark-cave": [("Mauville", "Mauville"), ("Ébènelle", "Ébènelle")],
    "hoenn-safari-zone": [("Nord-est", "_Northeast"), ("Nord-ouest", "_Northwest"), ("Sud-est", "_Southeast"), ("Sud-ouest", "_Southwest"), ("Extension", "^$")],
    "kanto-safari-zone": [("Centre", "Center")], "stark-mountain": [("Entrée", "Première"), ("Intérieur", "Deuxième"), ("Heatran", "Heatran"), ("^$", "Vue|Extérieur")],
    "twist-mountain": [("Du 1er", "RDC|1er étage|2e étage")], "bell-tower": [("Toit", "Sommet")], "celestial-tower": [("4e étage", "Sommet")],
    "giant-chasm": [("Forêt", "Forêt"), ("Extérieur", "Extérieur"), ("^$", "Grotte sud"), ("Grotte de la", "Grotte nord")],
    "mt-silver": [("Extérieur", "Extérieur"), ("Sommet", "Sommet"), ("Flanc", "Versant")],
    "mt-coronet": [("RDC · côté Route 207", "RDC · entrée du sud"), ("RDC · côté Route 211", "RDC · entrée du centre"), ("RDC · côté Route 216", "RDC · entrée du nord"),
                   ("RDC · depuis", "^$"), ("Extérieur", "Extérieur")],
}


def link_zones(loc, floors, zones):
    """Range chaque zone de rencontre (nom français) sous ses étages."""
    key = LOCATIONS[loc][2]
    tag = lambda f: f["m"][0] if "m" in f else f["n"]
    for zone in zones:
        rule = next((t for z, t in LINKS.get(key, []) if re.search(z, zone)), None)
        if rule:
            hit = [f for f in floors if re.search(rule, tag(f)) or re.search(rule, f["n"])]
        else:
            same = [f for f in floors if f["n"].lower() == zone.lower()]
            n = floor_number(zone)
            who = re.match(r"Salle de (\w+)$", zone)
            hit = same or [f for f in floors if n is not None and floor_number(f["n"]) == n or who and who[1] in f["n"]]
        ground = [f for f in floors if f.get("t")]
        if not hit and not zone and len(ground) == 1:
            hit = ground
        inner = [f for f in floors if not f["n"].startswith("Extérieur")]
        if not hit and zone != "Extérieur" and len(inner) == 1 and floor_number(inner[0]["n"]) is None:
            hit = inner  # un seul plan pour tous les étages
        for f in hit:
            f.setdefault("z", []).append(zone)


def main():
    games = defaultdict(dict)
    games["emeraude-stinj"] = gba_game(HOENN + ROM_ONLY, items=True, custom=True)
    games["emerald"] = gba_game(HOENN, items=False)
    games["firered-leafgreen"] = gba_game(KANTO, items=True)
    same = gba_game(HOENN, items=False, only=SAME_IN_RS, skip=NOT_IN_RS, note="Plan de la version Émeraude.")
    wiki = wiki_plans()
    for g, places in wiki.items():
        games[g] = {**places, **games.get(g, {})}
    games["ruby-sapphire"] = {**games["ruby-sapphire"], **same}

    versions = load(DATA / "index.json")["versions"]
    zones = defaultdict(set)  # (groupe, lieu) -> noms des zones de rencontre
    for v in versions:
        path = DATA / "places" / f"{v['key']}.json"
        if v["key"] != "emeraude-stinj" and path.exists():
            for loc, rows in load(path).items():
                zones[v["vg"], loc] |= {AREAS[str(r[1])][1] for r in rows if str(r[1]) in AREAS}
    carte = load(DATA / "stinj" / "carte.json")
    out_dir = DATA / "plans"
    out_dir.mkdir(exist_ok=True)
    for old in out_dir.glob("*.json"):
        old.unlink()
    index, used = {}, set()
    for g, places in sorted(games.items()):
        for loc, floors in places.items():
            if g != "emeraude-stinj":
                link_zones(loc, floors, sorted(zones[g, loc]))
            for f in floors:
                used.add(f["src"].split("?")[0])
                if g != "emeraude-stinj":
                    f.pop("m", None)
        # Une vue extérieure toute seule n'aide pas à se repérer dans les étages.
        places = {k: v for k, v in sorted(places.items(), key=lambda t: int(t[0])) if any(not f["n"].startswith("Extérieur") for f in v)}
        if not places:
            continue
        (out_dir / f"{g}.json").write_text(json.dumps(places, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        index[g] = [int(k) for k in places]
        print(f"{g} : {len(places)} lieux, {sum(len(f) for f in places.values())} plans")
    for file in ("pushable_boulder", "breakable_rock", "cuttable_tree"):
        (ROOT / "assets" / "obstacles").mkdir(exist_ok=True)
        sprite(file).save(ROOT / "assets" / "obstacles" / f"{file.replace('_', '-')}.png", optimize=True)
    (out_dir / "index.json").write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
    for p in IMG.glob("*.png"):
        if f"assets/plans/{p.name}" not in used:
            p.unlink()
    # Étages de la ROM où vivent des Pokémon mais qui n'ont pas de plan.
    have = {m for fs in games["emeraude-stinj"].values() for f in fs for m in f["m"]}
    print("Sans plan dans la ROM :", [z["m"] for p in carte.values() if len(p["z"]) > 1 for z in p["z"] if not have & set(z["m"]) and not re.match(r"Groix|Hawaii|Svalbard|Rapa|Route|Underwater_Route", z["m"][0])])


if __name__ == "__main__":
    main()
