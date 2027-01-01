#!/usr/bin/env python3
"""Objets de la ROM « Émeraude Stinj » : prix, boutiques, cachettes, échanges, Pokémon sauvages.

    python3 scripts/build_rom_items.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer après build_items.py (clés des objets) et build_rom_guide.py (objets au sol, cachés, offerts).
Tout est lu dans le code de la ROM :
- prix et descriptions : src/data/items.h (revente : prix / ITEM_SELL_FACTOR) ;
- boutiques (pokemart), distributeurs, Zone de Combat, Casino, poudre de Baies, verrerie, tessons ;
- arbres à Baies, talent Ramassage, objets tenus par les Pokémon sauvages ;
- récompenses du Prof. Seko, cadeaux de Stinj, menu de triche.

Sorties :
- data/stinj/objets.json : {clé: {n?, c?, d, p: [achat, vente], w: [[façon, lieu, détail, prix]], held}} ;
- data/stinj/seko.json : {tiers: [{n: attrapés, items: [[clé, nombre]], eggs?: [Pokémon]}], hoenn: [Pokédex de Hoenn
  demandé], starters: [au choix ensuite], gems: [Méga-Gemmes offertes avec le Méga-Anneau]}.
"""
import re
from collections import defaultdict

import build_items as I
import build_rom_guide as G
import build_stinj as S

HOW_ORDER = ["boutique", "echange", "don", "sol", "cache", "baie", "ramassage", "triche"]
# Étape de l'histoire qui change l'étal d'une boutique.
STAGES = {"FLAG_ADVENTURE_STARTED": "après avoir reçu le Pokédex", "FLAG_PETALBURG_MART_EXPANDED_ITEMS": "quand Norman accepte le combat (4 Badges)",
          "FLAG_MET_DEVON_EMPLOYEE": "après avoir rencontré l'employé de Devon", "FLAG_SYS_GAME_CLEAR": "après la Ligue"}


# Qui donne chaque CS (scripts des cartes, data/maps/*/scripts.inc).
HM_NOTES = {"CUT": "offerte dans la maison à l'ouest du Centre Pokémon", "FLASH": "offerte par le montagnard de l'entrée",
            "ROCK_SMASH": "offerte dans une maison du sud-est", "STRENGTH": "offerte par l'homme coincé, après avoir cassé les rochers avec Éclate-Roc",
            "SURF": "offerte par le père de Timmy, à gauche de l'Arène, après la victoire contre Norman",
            "FLY": "offerte par votre rival, après l'avoir battu", "DIVE": "offerte par Pierre, chez lui",
            "WATERFALL": "offerte par Marc, après le réveil de Rayquaza"}
BADGES = ["Roche", "Poing", "Dynamo", "Chaleur", "Balancier", "Plume", "Esprit", "Pluie"]

# Description restée en anglais dans la ROM.
DESC_FR = {"ITEM_ICE_HEAL": "Réchauffe un Pokémon gelé."}


def money(n):
    if not n:
        return "Gratuit"  # Corde Sortie et Appât Ball : prix 0 dans la ROM
    return f"{n:,} ₽".replace(",", " ")


def number(n, unit):
    return f"{n:,} {unit}".replace(",", " ")


# ---------------------------------------------------------------- items.h
def config():
    """Réglages #define de include/config/item.h et macros de prix de items.h."""
    env = {f"GEN_{i}": i for i in range(1, 10)} | {"GEN_LATEST": 9, "TRUE": 1, "FALSE": 0}
    text = G.read("include/config/item.h") + "\n" + G.read("src/data/items.h")
    active, stack = True, []
    for line in text.replace("\\\n", " ").split("\n"):
        t = re.sub(r"//.*|/\*.*?\*/", "", line).strip()
        if m := re.match(r"#(?:el)?if\s+(.*)", t):
            if t.startswith("#if"):
                stack.append([active, False])
            outer, done = stack[-1]
            ok = bool(value(m[1], env)) if outer and not done else False
            active = outer and ok
            stack[-1][1] = done or ok
        elif t.startswith(("#ifdef", "#ifndef")):
            stack.append([active, True])
        elif t == "#else":
            active = stack[-1][0] and not stack[-1][1]
        elif t == "#endif":
            active = stack.pop()[0]
        elif active and (m := re.match(r"#define\s+(\w+)\s+(.+)", t)):
            v = value(m[2], env)
            if v is not None:
                env[m[1]] = v
    return env


def value(expr, env):
    """Évalue une expression C simple : nombres, réglages, comparaisons, « a ? b : c »."""
    e = re.sub(r"//.*", "", expr).strip()
    m = re.match(r"^(.*?)\?(.*?):(.*)$", e)
    if m:
        # (cond) ? a * X : b — la condition est toujours avant le premier « ? ».
        cond = value(m[1].strip().strip("()"), env)
        return None if cond is None else value((m[2] if cond else m[3]).strip().strip("()"), env)
    names = re.findall(r"[A-Za-z_]\w*", e)
    if any(n not in env for n in names) or not re.fullmatch(r"[\w\s()<>=!*+/&|-]+", e):
        return None
    py = re.sub(r"[A-Za-z_]\w*", lambda x: str(int(env[x[0]])), e).replace("&&", " and ").replace("||", " or ").replace("/", "//")
    return int(eval(py, {"__builtins__": {}}))  # seuls chiffres et opérateurs passent le filtre ci-dessus


def parse_items(env):
    out = {}
    for m in re.finditer(r"\n    \[(ITEM_\w+)\]\s*=\s*\{(.*?)\n    \},", S.preprocess(G.read("src/data/items.h")), re.S):
        body = m[2]
        price = re.search(r"\.price\s*=\s*(.+?),\s*(?://.*)?\n", body)
        imp = re.search(r"\.importance\s*=\s*(\w+)", body)
        d = re.search(r"\.description\s*=\s*(?:COMPOUND_STRING|_)\((.*?)\),\s*\n", body, re.S)
        text = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', d[1])) if d else ""
        out[m[1]] = {"price": value(price[1], env) or 0 if price else 0, "key": bool(imp and value(imp[1], env)),
                     "desc": re.sub(r"\s+", " ", text.replace("\\n", " ").replace("\\l", " ")).strip(),
                     "pocket": (re.search(r"\.pocket\s*=\s*POCKET_(\w+)", body) or ["", ""])[1]}
    return out


# ---------------------------------------------------------------- lieux et façons
class Where:
    def __init__(self, places):
        self.places, self.rows = places, defaultdict(list)

    def add(self, item, how, mapname=None, note="", price=""):
        if item == "ITEM_NONE":
            return
        row = [how, self.places.of(mapname) if mapname else None, note, price]
        if row not in self.rows[item]:
            self.rows[item].append(row)


def shops(w, items):
    scripts = dict(G.SCRIPTS) | {"Route117": G.SCRIPTS.get("Route117", "") + "\n" + G.read("data/scripts/stinj.inc")}
    count = 0
    for m, text in scripts.items():
        labels = dict(re.findall(r"^(\w+)::?[ \t]*\n((?:(?!^\w+::?).*\n?)*)", text, re.M))
        for label, body in labels.items():
            for mart in re.findall(r"^\s*pokemart (\w+)", body, re.M):
                stock = re.findall(r"^\s*\.2byte (ITEM_\w+)", labels.get(mart, ""), re.M)
                count += bool(stock)
                note = "Boutique de Stinj, à la Pension, le jour" if mart == "Stinj_Boutique" else ""
                flag = re.search(rf"goto_if_set (FLAG_\w+), {re.escape(label)}\b", text)
                if flag:
                    note = STAGES.get(flag[1], "plus tard dans l'histoire")
                for item in stock:
                    w.add(item, "boutique", m, note, money(items[item]["price"]))
    print(f"  {count} étals")
    # Distributeurs du toit de Nénucrique : « checkmoney » suit le nom de la boisson.
    roof = G.SCRIPTS["LilycoveCity_DepartmentStoreRooftop"]
    for drink, cost in re.findall(r"CheckMoney(\w+)::\s*\n\s*checkmoney (\d+)", roof):
        item = "ITEM_" + re.sub(r"(?<!^)([A-Z])", r"_\1", drink).upper()
        if item in items:
            w.add(item, "boutique", "LilycoveCity_DepartmentStoreRooftop", "distributeur, sur le toit", money(int(cost)))


def exchanges(w):
    sc = G.SCRIPTS
    for item, n in re.findall(r"setitemandprice (ITEM_\w+), (\d+)", sc["BattleFrontier_ExchangeServiceCorner"]):
        w.add(item, "echange", "BattleFrontier_ExchangeServiceCorner", "Guichet d'échange", number(int(n), "PCo"))
    text = sc["MauvilleCity_GameCorner"]
    coins = dict(re.findall(r"\.set (\w+),\s*(\d+)", text))
    for cost, item in re.findall(r"removecoins (\w+)\s*\n\s*additem (ITEM_\w+)", text):
        w.add(item, "echange", "MauvilleCity_GameCorner", "Casino", number(int(coins[cost]), "Jetons"))
    for item, n in re.findall(r"setvar VAR_0x8008, (ITEM_\w+)\s*\n\s*setvar VAR_0x8009, (\d+)", sc["SlateportCity"]):
        w.add(item, "echange", "SlateportCity", "vendeur de poudre, au marché", number(int(n), "poudre de Baies"))
    text = sc["Route113_GlassWorkshop"]
    ash = dict(re.findall(r"\.set (\w+),\s*(\d+)", text))
    for item, cost in re.findall(r"setvar VAR_0x8008, (ITEM_\w+)\s*\n.*\n\s*setvar VAR_0x800A, (\w+)", text):
        w.add(item, "echange", "Route113_GlassWorkshop", "Verrerie, avec le Sac à Suie", number(int(ash[cost]), "pas dans la cendre"))
    for shard, stone in re.findall(r"setvar VAR_0x8008, (ITEM_\w+_SHARD)\s*\n\s*setvar VAR_0x8009, (ITEM_\w+)", sc["Route124_DivingTreasureHuntersHouse"]):
        w.add(stone, "echange", "Route124_DivingTreasureHuntersHouse", "Chasseur de trésors", f"1 {w.name(shard)[0]}")


def seko_tiers():
    """Paliers du Prof. Seko (data/scripts/prof_birch.inc) : [(attrapés, [(objet, nombre)], Œuf ou None)]."""
    tiers = []
    for block in re.split(r"^ProfBirch_EventScript_Recompense\d+::", G.read("data/scripts/prof_birch.inc"), flags=re.M)[1:]:
        block = re.split(r"^\w+::", block, flags=re.M)[0]
        need = re.search(r"goto_if_lt VAR_0x8009, (\d+)", block)
        items = [(c, int(n or 1)) for c, n in re.findall(r"^\s*giveitem (ITEM_\w+)(?:, (\d+))?", block, re.M)]
        egg = re.search(r"setvar VAR_0x8004, (\d)\s*\n\s*special ChoisirOeufCadeau", block)
        if not need or not (items or egg):
            raise SystemExit("Palier du Prof. Seko illisible :\n" + block)
        tiers.append((int(need[1]), items, egg and int(egg[1])))
    if not tiers:
        raise SystemExit("Aucun palier du Prof. Seko dans prof_birch.inc")
    return tiers


def regional_dex():
    """Pokédex de Hoenn que Seko veut complet (HasAllHoennMons) : sans les fabuleux."""
    text = G.read("include/constants/pokedex.h")
    text = text[text.index("#define FOREACH_SPECIES_IN_HOENN_DEX_ORDER"):text.index("enum HoennDexOrder")]
    config = dict(re.findall(r"^#define\s+(P_\w+)\s+(\w+)", G.read("include/config/species_enabled.h"), re.M))
    def enabled(name):
        while name in config:
            name = config[name]
        return name == "TRUE" or name.startswith("GEN_")
    evos = enabled("P_NEW_EVOS_IN_REGIONAL_DEX")
    mythical = {m[1] for f in (S.ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")
                for m in re.finditer(r"\n    \[(SPECIES_\w+)\]\s*=\s*\{(.*?)\n    \},", f.read_text(encoding="utf-8"), re.S)
                if ".isMythical = TRUE" in m[2] and ".dexForceRequired = TRUE" not in m[2]}
    out = []
    for cond, name in re.findall(r"(?:HOENN_DEX_IF\((\w+), )?\bF\((\w+)\)", text[text.index("\n"):]):
        if not {f"SPECIES_{name}", f"SPECIES_{name}_NORMAL"} & mythical and (not cond or evos and enabled(cond)):
            out.append(S.species_of(f"SPECIES_{name}")[0])
    return out


def seko(key_of):
    """data/stinj/seko.json : ce que le Prof. Seko donne, pour la page #/rom/seko."""
    source = G.read("src/script_pokemon_util.c")
    source = source[source.index("void ChoisirOeufCadeau"):]
    species = lambda text: [S.species_of(c)[0] for c in re.findall(r"SPECIES_\w+", text)]
    eggs = [species(re.search(rf"{name}\[\] = \{{(.*?)\}};", source, re.S)[1]) for name in ("sStarters", "sRares")]
    tiers = [{"n": n, "items": [[key_of(c), k] for c, k in items]} | ({"eggs": eggs[egg]} if egg is not None else {})
             for n, items, egg in seko_tiers()]
    gems = re.search(r"^MegaGemmes_EventScript_Seko::(.*?)^\w+_Texte:", G.read("data/scripts/mega_gemmes.inc"), re.S | re.M)[1]
    return {"tiers": tiers, "hoenn": regional_dex(),
            "starters": species("\n".join(re.findall(r"givemon SPECIES_\w+", G.SCRIPTS["LittlerootTown_ProfessorBirchsLab"]))),
            "gems": [key_of(c) for c in re.findall(r"giveitem (ITEM_\w+)", gems)]}


def gifts(w):
    for need, given, _ in seko_tiers():
        for item, n in given:
            w.add(item, "don", None, f"Récompense du Prof. Seko pour {need} Pokémon attrapés{f', ×{n}' if n > 1 else ''}")
    stinj = G.read("data/scripts/stinj.inc")
    if (m := re.search(r"removeitem ITEM_BOMBE_PEINTURE, (\d+)\s*\n\s*giveitem (ITEM_\w+)", stinj)):
        stock = re.search(r"goto_if_ge VAR_STINJ_MASTER_BALLS, (\d+)", stinj)
        w.add(m[2], "echange", "Route117", f"auprès de Stinj, à la Pension ({stock[1]} au maximum)", f"{m[1]} Bombes de peinture")
        w.add("ITEM_BOMBE_PEINTURE", "don", "Route117", "en battant Stinj, à la Pension (3 combats par jour)")
    if "giveitem ITEM_VS_SEEKER" in G.read("data/scripts/pkmn_center_nurse.inc"):
        w.add("ITEM_VS_SEEKER", "don", None, "Infirmière d'un Centre Pokémon, après le 5e Badge")
    for item, n in re.findall(r"^\s*additem (ITEM_\w+), (\d+)", G.read("data/scripts/menu_triche.inc"), re.M):
        w.add(item, "triche", None, f"L + START, sur la carte{f' (×{n})' if int(n) > 1 else ''}")


def nature(w):
    trees = dict(re.findall(r"setberrytree (BERRY_TREE_\w+),\s*BERRY_ID_(\w+)", G.read("data/scripts/new_game.inc")))
    spots = defaultdict(int)
    for m in G.HOENN_MAPS:
        for o in S.MAPJ[m].get("object_events") or []:
            berry = trees.get(o.get("trainer_sight_or_berry_tree_id", ""))
            if berry:
                spots[berry, m] += 1
    for (berry, m), n in spots.items():
        w.add(f"ITEM_{berry}_BERRY", "baie", m, f"{n} arbres" if n > 1 else "")
    src = G.read("src/battle_script_commands.c")
    table = src[src.index("sPickupTable[]"):]
    for item, row in re.findall(r"\{\s*(ITEM_\w+),\s*\{([^}]*)\}\s*\}", table[:table.index("\n};")]):
        rates = [0 if x.strip() == "_" else int(x) for x in row.split(",") if x.strip()]
        best = max(rates)
        levels = [i for i, r in enumerate(rates) if r]
        w.add(item, "ramassage", None, f"Pokémon du niv. {levels[0] * 10 + 1} au niv. {'100 et plus' if levels[-1] == 9 else levels[-1] * 10 + 10}, "
              f"jusqu'à {best} % (niv. {rates.index(best) * 10 + 1}{' et plus' if rates.index(best) == 9 else f' à {rates.index(best) * 10 + 10}'})")


def hm_note(c):
    """Qui donne la CS, et le badge qui permet de s'en servir hors combat (src/field_move.c)."""
    move = c.removeprefix("ITEM_HM_")
    block = re.search(rf"\[FIELD_MOVE_{move}\]\s*=\s*\{{(.*?)\n    \}},", G.read("src/field_move.c"), re.S)[1]
    badge = int(re.findall(r"FLAG_BADGE0(\d)_GET", block)[-1])  # le dernier est celui de Hoenn
    return f"{HM_NOTES[move]} (hors combat : Badge {BADGES[badge - 1]})"


def wild_held():
    wild = set()
    for s in S.load(S.DATA / "index.json")["species"]:
        if S.load(S.DATA / "pokemon" / f"{s[0]}.json")["enc"].get(S.KEY):
            wild.add(s[0])
    out, seen = defaultdict(dict), set()
    for f in sorted((S.ROM / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        for m in re.finditer(r"\n    \[(SPECIES_\w+)\]\s*=\s*\{(.*?)\n    \},", S.preprocess(f.read_text(encoding="utf-8")), re.S):
            sp = S.species_of(m[1])
            if not sp or sp[1] or sp[0] in seen:
                continue
            seen.add(sp[0])
            if sp[0] not in wild:
                continue
            get = lambda k: (re.search(rf"\.{k}\s*=\s*(ITEM_\w+)", m[2]) or [0, None])[1]
            common, rare = get("itemCommon"), get("itemRare")
            # Taux de SetWildMonHeldItem (src/pokemon.c) : 50 % et 5 %, ou toujours si les deux sont identiques.
            if common and common == rare:
                out[common][sp[0]] = 100
            else:
                if common: out[common][sp[0]] = 50
                if rare: out[rare][sp[0]] = 5
    return {i: sorted(([s, r] for s, r in m.items()), key=lambda x: (-x[1], x[0])) for i, m in out.items() if i != "ITEM_NONE"}


# ---------------------------------------------------------------- rattachement aux fiches
def main():
    env = config()
    factor = 4 if env.get("I_SELL_VALUE_FRACTION", 0) >= 9 else 2
    items = parse_items(env)
    places, name = G.Places(), G.item_names(S.parse_teachables()[0])
    w = Where(places)
    w.name = name
    shops(w, items)
    exchanges(w)
    gifts(w)
    nature(w)
    held = wild_held()

    index = S.load(I.OUT / "index.json")
    by_api, by_name = {}, {}
    for r in index["items"]:
        by_name.setdefault(I.plain(r[1]), r[0])
        api = S.load(I.OUT / f"p{r[5]}.json")[r[0]]["api"]
        if api:
            by_api.setdefault(api.replace("-", ""), r[0])
    def key_of(c):
        n, move = name(c)
        if move:
            return I.slug(n)
        k = by_api.get(c.replace("ITEM_", "").lower().replace("_", "")) or by_name.get(I.plain(n)) or by_name.get(I.plain(S.item_of(c)))
        return k or I.slug(n)

    # Objets au sol, cachés et offerts : déjà relevés par build_rom_guide.py, rangés par nom.
    guide = {(n, mv): spots for n, mv, spots in S.load(G.OUT / "items.json")}
    known, out, alone = {r[0] for r in index["items"]}, {}, []
    for c, it in items.items():
        n, move = name(c)
        rows = [r for r in w.rows.get(c, [])]
        for spot in guide.pop((n, move), []):
            detail = ", ".join(filter(None, [f"×{spot[5]}" if spot[5] > 1 else "", f"{spot[6]} endroits" if spot[6] > 1 else ""]))
            rows.append([spot[4], spot[:4], hm_note(c) if c.startswith("ITEM_HM_") else detail, ""])
        if not rows and c not in held:
            continue
        key = key_of(c)
        # Étal qui s'agrandit : ne garder l'étape que pour ce qui n'était pas déjà vendu avant.
        rows = [r for r in rows if not (r[2] in STAGES.values() and [r[0], r[1], "", r[3]] in rows)]
        rows.sort(key=lambda r: HOW_ORDER.index(r[0]))
        in_shop = any(r[0] == "boutique" for r in rows)
        x = out.setdefault(key, {"d": DESC_FR.get(c, it["desc"]), "p": [money(it["price"]) if in_shop else "", ""], "w": []})
        if it["price"] and not it["key"]:
            x["p"][1] = money(it["price"] // factor)
        if move:
            x["m"] = move
        x["w"] += [r for r in rows if r not in x["w"]]
        if c in held:
            x["held"] = held[c]
        if key not in known:
            x["n"], x["c"] = n, "cle" if it["pocket"] == "KEY_ITEMS" else "divers"
            ident = c.replace("ITEM_", "").lower().replace("_", "-")
            if c.replace("ITEM_", "") in S.ITEMS:
                x["i"] = ident
            alone.append(n)
    S.dump(S.DATA / "stinj" / "objets.json", out)
    prof = seko(key_of)
    S.dump(S.DATA / "stinj" / "seko.json", prof)
    unknown = [k for k in [k for t in prof["tiers"] for k, _ in t["items"]] + prof["gems"] if k not in known and k not in out]
    if unknown:
        raise SystemExit(f"Cadeaux du Prof. Seko sans fiche d'objet : {unknown}")
    print(f"  Prof. Seko : {len(prof['tiers'])} paliers, Pokédex de Hoenn de {len(prof['hoenn'])} Pokémon")
    print(f"  {len(out)} objets, {sum(bool(x['p'][0]) for x in out.values())} en boutique, {sum('held' in x for x in out.values())} tenus par des sauvages")
    print("  propres à la ROM :", ", ".join(alone))
    if guide:
        print("  relevés non rattachés :", list(guide))


if __name__ == "__main__":
    main()
