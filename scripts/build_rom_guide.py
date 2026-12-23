#!/usr/bin/env python3
"""Guide de la ROM « Émeraude Stinj » : dresseurs et leurs équipes, objets, échanges.

    python3 scripts/build_rom_guide.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer après build_stinj.py (utilise ses lieux et ses tables de noms). Lit dans la ROM :
- dresseurs : src/data/trainers.party ; leur lieu vient des scripts des cartes, et les
  revanches de gRematchTable (src/battle_setup.c) ;
- objets : map.json (Poké Balls au sol, objets cachés) et scripts (objets offerts) ;
- échanges : src/data/trade.h.
Les cartes de Kanto, présentes dans le code mais absentes du jeu, sont ignorées.

Sortie : data/stinj/trainers.json, items.json et trades.json.
"""
import re
from collections import defaultdict

import build_stinj as S

OUT = S.DATA / "stinj"

# Noms affichés en combat (anglais) -> noms employés dans les dialogues français du jeu.
FR_NAMES = {"BRAWLY": "Bastien", "WATTSON": "Voltère", "FLANNERY": "Adriane", "WINONA": "Alizée",
            "TATE&LIZA": "Lévy et Tatia", "SIDNEY": "Damien", "PHOEBE": "Spectra", "DRAKE": "Aragon",
            "STEVEN": "Pierre", "WALLACE": "Marc", "WALLY": "Timmy", "MAY": "Flora", "BRENDAN": "Brice",
            "MAXIE": "Max", "ARCHIE": "Arthur"}
ACCENTS = {"PETROLE": "Pétrole", "BETON": "Béton"}
CLASS_FR = {"CHAMPION": "Champion d'Arène", "MAITRE": "Maître", "CANON": "Canon", "COLLEC": "Collectionneur",
            "ELEVEUR": "Éleveur", "ELEVE": "Élève", "PECHEUR": "Pêcheur", "KARATEKA": "Karatéka",
            "KINESISTE": "Kinésiste", "TRIATHLETE": "Triathlète", "STRATEGE": "Stratège",
            "POKéMANIAC": "Pokémaniac", "POKéFAN": "Pokéfan", "{PKMN} RANGER": "Pokémon Ranger",
            "TEAM AQUA": "Team Aqua", "TEAM MAGMA": "Team Magma", "ADMIN AQUA": "Admin Aqua",
            "ADMIN MAGMA": "Admin Magma", "LEADER AQUA": "Chef de la Team Aqua",
            "LEADER MAGMA": "Chef de la Team Magma", "CONSEIL 4": "Conseil 4",
            "FRERE & SŒUR": "Frère et sœur", "SR. ET JR.": "Sr. et Jr.", "AROMA": "Aroma",
            "SCIENTIFIQUE": "Scientifique"}
CATEGORY = {"Leader": "arene", "Elite Four": "ligue", "Champion": "ligue", "Aqua Leader": "team",
            "Magma Leader": "team", "Aqua Admin": "team", "Magma Admin": "team", "Team Aqua": "team",
            "Team Magma": "team", "Rival": "rival", "Tyran": "boss", "Graffeur": "boss", "Magnat": "boss"}
BOSSES = {"MILLIARDOR", "STEVEN"}
# Combats lancés par le code ou par un script commun : lieu donné à la main.
PLACES = {"TRAINER_STINJ": "Route117", "TRAINER_STINJ_REVANCHE": "Route117",
          "TRAINER_GABBY_AND_TY_1": "Route111",
          "TRAINER_MAXIE_MOSSDEEP": "MossdeepCity_SpaceCenter_2F",
          "TRAINER_TABITHA_MOSSDEEP": "MossdeepCity_SpaceCenter_2F"}
STARTERS = {"TREECKO": 252, "TORCHIC": 255, "MUDKIP": 258}


def read(path):
    return (S.ROM / path).read_text(encoding="utf-8", errors="replace")


def const(prefix, label):
    """« Mr. Mime » -> PREFIX_MR_MIME (même règle que tools/trainerproc)."""
    label = label.strip()
    if prefix and label.startswith(prefix):
        return label
    s = label.replace("♀", "_F").replace("♂", "_M").replace("é", "e").replace("'", "").replace("’", "")
    return prefix + re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").upper()


HOENN_MAPS = [m for m in S.ALL_MAPS if m in S.MAPJ and S.MAPJ[m].get("region") != "REGION_KANTO"
              and not m.endswith("_Frlg") and not m.startswith("Unused")]
SCRIPTS = {}
for _m in HOENN_MAPS:
    _p = S.ROM / "data/maps" / _m / "scripts.inc"
    if _p.exists():
        SCRIPTS[_m] = _p.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- lieux
class Places:
    def __init__(self):
        locs = S.load(S.DATA / "locations.json")["locations"]
        self.by_key = {}
        for k, v in locs.items():
            if v[2] not in self.by_key or int(k) >= S.LOC_BASE:
                self.by_key[v[2]] = (int(k), v[0])
        self.unknown = set()

    def of(self, mapname):
        """Carte -> [id du lieu ou None, nom, région, précision]."""
        region, key, name, sub = S.place_of(mapname)
        if mapname.startswith("Underwater_Route"):
            key, sub = f"hoenn-route-{mapname[len('Underwater_Route'):]}", "fonds marins"
        lid, known = self.by_key.get(key, (None, None))
        if lid is None:
            self.unknown.add((mapname, key, name))
        if mapname.startswith("SSTidal"):
            return [None, "Navire (S.S. Tidal)", region, ""]
        if "_Gym" in mapname:
            sub = "Arène"
        elif mapname.startswith("EverGrandeCity_"):
            sub = "Ligue Pokémon"
        elif not re.fullmatch(r"B?\d+F", sub or ""):
            sub = {"fonds marins": "fonds marins", "Entrance": "entrée", "Exterior": "extérieur", "Summit": "sommet"}.get(sub, "")
        return [lid, known or name or key, region, sub or ""]


# ---------------------------------------------------------------- objets : noms de la ROM
def item_names(machines):
    src = S.preprocess(read("src/data/items.h"))
    names = {}
    for m in re.finditer(r"\n    \[(ITEM_\w+)\]\s*=\s*\{(.*?)\n    \},", src, re.S):
        n = re.search(r'\.name\s*=\s*(?:ITEM_NAME|_|COMPOUND_STRING)\("([^"]*)"\)', m.group(2))
        if n:
            names[m.group(1)] = n.group(1)

    # Anciens noms gardés par le code (ITEM_X_DEFEND = ITEM_X_DEFENSE).
    alias = dict(re.findall(r"^\s*(ITEM_\w+)\s*=\s*(ITEM_\w+),", read("include/constants/items.h"), re.M))

    def name(c):
        c = alias.get(c, c) if c not in names else c
        m = re.match(r"ITEM_(?:TM|HM)_(\w+)", c)
        if m:
            mid = S.move_of("MOVE_" + m.group(1))
            if mid in machines:
                return machines[mid], mid
        n = names.get(c)
        if n and not n.startswith("?"):
            return n, None
        return S.item_of(c), None
    return name


# ---------------------------------------------------------------- dresseurs
def parse_parties(learnset, item_name):
    src = re.sub(r"/\*.*?\*/", "", read("src/data/trainers.party"), flags=re.S)
    classes = {k: v for k, v in re.findall(r'\[TRAINER_CLASS_(\w+)\]\s*=\s*\{\s*_\("([^"]*)"\)', read("src/battle_main.c"))}
    natures = {k: v for k, v in re.findall(r'\[NATURE_(\w+)\]\s*=\s*\{\s*\.name = COMPOUND_STRING\("([^"]*)"\)', read("src/pokemon.c"))}
    out, bad = {}, set()
    parts = re.split(r"^=== (TRAINER_\w+) ===\s*$", src, flags=re.M)
    for tid, body in zip(parts[1::2], parts[2::2]):
        blocks = [b.strip().split("\n") for b in re.split(r"\n\s*\n", body.strip()) if b.strip()]
        head = dict(l.split(":", 1) for l in blocks[0] if ":" in l)
        head = {k.strip(): v.strip() for k, v in head.items()}
        party = []
        for lines in blocks[1:]:
            first, _, item = lines[0].partition(" @ ")
            first = re.sub(r"\s*\((?:M|F)\)\s*$", "", first)
            nick = re.match(r"(.*)\((.+)\)\s*$", first)
            c = const("SPECIES_", nick.group(2) if nick else first)
            sp = S.species_of(c)
            if not sp:
                bad.add(c); continue
            level, nature, abil, moves = 100, None, None, []
            for l in lines[1:]:
                l = l.strip()
                if l.startswith("- "):
                    mid = S.move_of(const("MOVE_", l[2:]))
                    moves.append(mid) if mid else bad.add(l)
                elif l.startswith("Level:"):
                    level = int(l[6:])
                elif l.startswith("Ability:"):
                    abil = S.ability_of(const("ABILITY_", l[8:]))
                elif l.endswith(" Nature"):
                    nature = natures.get(l[:-7].strip().upper())
            if not moves:  # par défaut : les 4 dernières attaques apprises par niveau
                known = []
                for lv, mid in learnset(sp[0]):
                    if lv <= level and lv > 0 and mid not in known:
                        known.append(mid)
                moves = known[-4:]
            party.append({"s": sp[0], "form": c if sp[1] else None, "l": level, "m": moves,
                          "i": item_name(const("ITEM_", item))[0] if item.strip() else None, "a": abil, "n": nature})
        cls = classes.get(const("", head.get("Class", "")).lstrip("_"), head.get("Class", ""))
        name = head.get("Name", "")
        out[tid] = {
            "cat": "boss" if name in BOSSES else CATEGORY.get(head.get("Class", ""), "autre"),
            "cls": CLASS_FR.get(cls, S.nice(cls)),
            "name": FR_NAMES.get(name) or ACCENTS.get(name) or ("" if name == "GRUNT" else S.nice(name)),
            "rom": name if name in FR_NAMES else None,
            "double": head.get("Double Battle") == "Yes",
            "items": [item_name(const("ITEM_", i))[0] for i in head.get("Items", "").split("/") if i.strip()],
            "party": party,
        }
    return out, bad


def trainer_places():
    where = {}
    for m, text in SCRIPTS.items():
        for t in re.findall(r"^\s*trainerbattle\w*\s+(TRAINER_\w+)", text, re.M):
            where.setdefault(t, []).append(m)
        # Autres formes (Arène de Vermilava, combats à deux…) : l'identifiant n'est pas en premier.
        for args in re.findall(r"^\s*(?:trainerbattle\w*|multi_\w+)\s+(.*)", text, re.M):
            for t in re.findall(r"TRAINER_\w+", args):
                if not t.startswith(("TRAINER_BATTLE", "TRAINER_NONE")) and m not in where.get(t, []):
                    where.setdefault(t, []).append(m)
    where.update({t: [m] for t, m in PLACES.items()})
    return where


# Journalistes (Gabby et Ty) : on les recroise, avec une équipe de plus en plus forte.
SERIES = {"TRAINER_GABBY_AND_TY_1": [f"TRAINER_GABBY_AND_TY_{i}" for i in range(2, 7)],
          "TRAINER_STINJ": ["TRAINER_STINJ_REVANCHE"]}


def rematches():
    """Premier combat -> (revanches, carte)."""
    src = read("src/battle_setup.c")
    table = src[src.index("gRematchTable[REMATCH_TABLE_ENTRIES]"):]
    table = table[:table.index("\n};")]
    out = {}
    for args in re.findall(r"= REMATCH\(([^)]*)\)", table):
        ids = [a.strip() for a in args.split(",")]
        out[ids[0]] = ([i for i in dict.fromkeys(ids[1:-1]) if i != ids[0]], ids[-1])
    return out


def build_trainers(places, item_name):
    learnset_of, _, _ = S.parse_families()
    sets = S.parse_learnsets()
    def learnset(sid):
        return sets.get(learnset_of.get(sid, "")) or []
    trainers, bad = parse_parties(learnset, item_name)
    if bad:
        print("  non reconnus :", sorted(bad))
    where, again = trainer_places(), rematches()
    later = {t for lst, _ in again.values() for t in lst} | {t for lst in SERIES.values() for t in lst}

    forms = {}  # formes PokeAPI : (espèce, clé) -> id de la forme
    def pack(party):
        out = []
        for q in party:
            fid = 0
            if q["form"]:
                k = q["form"].replace("SPECIES_", "").lower().replace("_", "-")
                if q["s"] not in forms:
                    forms[q["s"]] = {f["k"]: f["id"] for f in S.load(S.DATA / "pokemon" / f"{q['s']}.json").get("forms", [])}
                fid = forms[q["s"]].get(k, 0)
            out.append([q["s"], fid, q["l"], q["i"], q["a"], q["n"], q["m"]])
        return out

    rows, rivals, skipped = [], {}, []
    for tid, t in trainers.items():
        if tid in later or not t["party"]:
            continue
        maps = where.get(tid) or []
        if not maps and tid in again and again[tid][1] in S.BYID:
            maps = [S.BYID[again[tid][1]]]
        if not maps:
            skipped.append(tid); continue
        row = {"cat": t["cat"], "cls": t["cls"], "name": t["name"], "at": places.of(maps[0]), "party": pack(t["party"])}
        if t["rom"]: row["rom"] = t["rom"]
        if t["double"]: row["double"] = 1
        if t["items"]: row["items"] = t["items"]
        re_ids = again.get(tid, ([], None))[0] + SERIES.get(tid, [])
        re_parties = []
        for r in re_ids:
            p = pack(trainers[r]["party"]) if r in trainers else None
            if p and p != row["party"] and p not in re_parties:
                re_parties.append(p)
        if re_parties: row["again"] = re_parties
        # Rival (Flora ou Brice) : une équipe par Pokémon de départ, un seul bloc par combat.
        m = re.fullmatch(r"TRAINER_(MAY|BRENDAN)_(\w+)_(TREECKO|TORCHIC|MUDKIP)", tid)
        if m:
            key = m.group(2)
            if key not in rivals:
                rivals[key] = row
                row.update({"name": "Flora ou Brice", "rom": "MAY / BRENDAN", "starter": {}})
                row.pop("party")
                rows.append(row)
            rivals[key]["starter"].setdefault(STARTERS[m.group(3)], pack(t["party"]))
            continue
        rows.append(row)
    print(f"  {len(rows)} dresseurs ; sans lieu, laissés de côté : {', '.join(sorted(skipped))}")
    return rows


# ---------------------------------------------------------------- objets
def build_items(places, item_name):
    rows = defaultdict(list)  # (nom, attaque) -> [[lieu, façon, quantité]]
    def add(c, mapname, how, qty=1):
        if not c.startswith("ITEM_") or c == "ITEM_NONE":
            return
        rows[item_name(c)].append([*places.of(mapname), how, qty])
    ball_src = read("data/scripts/item_ball_scripts.inc")
    for m in HOENN_MAPS:
        j, text = S.MAPJ[m], SCRIPTS.get(m, "")
        for o in j.get("object_events") or []:
            if o.get("graphics_id") != "OBJ_EVENT_GFX_ITEM_BALL":
                continue
            c = o.get("trainer_sight_or_berry_tree_id", "")
            if not c.startswith("ITEM_"):  # Poké Ball avec son propre script
                f = re.search(rf"^{re.escape(o['script'])}::?\n(?:\s+.*\n)*?\s+finditem (ITEM_\w+)", text + "\n" + ball_src, re.M)
                c = f.group(1) if f else ""
            add(c, m, "sol")
        for b in j.get("bg_events") or []:
            if b.get("type") == "hidden_item":
                add(b["item"], m, "cache", b.get("quantity") or 1)
        seen = set()
        for c, q in re.findall(r"^\s*giveitem(?:_msg \w+,)? (ITEM_\w+)(?:, (\d+))?", text, re.M):
            if (c, q) not in seen:
                seen.add((c, q))
                add(c, m, "don", int(q or 1))
    out = []
    for (name, mid), spots in rows.items():
        merged = {}
        for lid, pname, region, sub, how, qty in spots:
            k = (lid, pname, region, sub, how, qty)
            merged[k] = merged.get(k, 0) + 1
        out.append([name, mid, [[*k, n] for k, n in merged.items()]])
    out.sort(key=lambda r: r[0])
    print(f"  {len(out)} objets différents, {sum(len(v) for v in rows.values())} emplacements")
    return out


# ---------------------------------------------------------------- échanges
def build_trades(places, item_name):
    src = read("src/data/trade.h")
    out = []
    for m, text in SCRIPTS.items():
        for tid in re.findall(r"ingame_trade (INGAME_TRADE_\w+)", text):
            body = re.search(rf"\[{tid}\]\s*=\s*\{{(.*?)\n    \}}", src, re.S).group(1)
            f = lambda k: re.search(rf"\.{k}\s*=\s*([^\n]+?),?\s*\n", body + "\n").group(1)
            s = lambda k: re.search(r'"([^"]*)"', f(k)).group(1)
            out.append({"at": places.of(m), "want": S.species_of(f("requestedSpecies"))[0],
                        "get": S.species_of(f("species"))[0], "nick": s("nickname"), "ot": s("otName"),
                        "item": item_name(f("heldItem"))[0]})
    print(f"  {len(out)} échanges")
    return out


def main():
    OUT.mkdir(exist_ok=True)
    places = Places()
    item_name = item_names(S.parse_teachables()[0])
    S.dump(OUT / "trainers.json", build_trainers(places, item_name))
    S.dump(OUT / "items.json", build_items(places, item_name))
    S.dump(OUT / "trades.json", build_trades(places, item_name))
    if places.unknown:
        print("  lieux sans page :", sorted({(k, n) for _, k, n in places.unknown}, key=str))


if __name__ == "__main__":
    main()
