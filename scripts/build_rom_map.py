#!/usr/bin/env python3
"""Carte des rencontres d'« Émeraude Stinj » : ce qu'on trouve dans chaque zone de chaque lieu.

    python3 scripts/build_rom_map.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer après build_stinj.py (utilise ses lieux). Les lignes viennent de
scripts/stinj/apparitions.json, rangées carte du jeu par carte du jeu ; la fréquence des
rencontres (encounter_rate) vient de src/data/wild_encounters.json.

Sortie : data/stinj/carte.json
    {lieu: {"z": [{"n": zone, "m": [cartes du jeu], "f": {méthode: taux du jeu}, "r": [ligne, ...]}, ...],
            "u": [ligne, ...]}}
    ligne : [pokémon, forme, méthode, min, max, chance, [notes]]
Les cartes d'un même lieu qui ont exactement les mêmes rencontres forment une seule zone. Leur nom
(« HawaiiB3 ») est aussi dans data/maps/<île>.json : toucher une case ouvre sa zone.
« u » : ce qui n'arrive qu'une fois (cadeau, Œuf, échange, rencontre unique) ; chance = null si c'est sûr.
"""
import re
from collections import defaultdict
from pathlib import Path

import build_stinj as S

FIELDS = {"walk": "land_mons", "surf": "water_mons", "stinj-dive": "water_mons", "rock-smash": "rock_smash_mons"}
ONCE = {"stinj-egg", "stinj-gift", "stinj-static", "stinj-trade", "stinj-roaming"}
# Précisions qui désignent un endroit d'une carte, pas la carte entière.
SPOTS = {"Case B3", "Près de la PENSION", "6 cases secrètes", "Devant la maison du joueur",
         "Au nord du sommet du MAUNA KEA"}


def tidy(text):
    return text.replace("Melite", "Mélite").replace("PENSION", "Pension").replace("MAUNA KEA", "Mauna Kea")


def zone_name(mapname, zones):
    """Nom de la zone d'une carte : secteur de Groix, nom donné par les données, ou étage."""
    if mapname.startswith("Groix") and mapname[len("Groix"):] in S.GROIX_PARTS:
        return S.GROIX_PARTS[mapname[len("Groix"):]]
    single = sorted(z for z in zones if z and "," not in z and z not in SPOTS)
    if single:
        return tidy(single[0])
    m = re.search(r"_(B?\d+F)(?:_(\d)R)?$", mapname)
    if m:
        return m.group(1) + (f" salle {m.group(2)}" if m.group(2) else "")
    m = re.search(r"_Room(\d+)$", mapname)
    if m:
        return f"Salle {m.group(1)}"
    return "Entrée" if mapname.endswith("_Entrance") else ""


def name_zones(zones):
    """Noms des zones restées sans nom (cases des îles, mer et fonds marins)."""
    for z in zones:
        if z["n"] and not z["n"].startswith("Route "):
            continue
        methods = {r[2] for r in z["r"]}
        if "stinj-dive" in methods:
            z["n"] = "Sous l'eau"
        elif "walk" in methods:
            z["n"] = "À terre et sur la côte" if "surf" in methods else "À terre"
        else:
            z["n"] = "En mer"


def main():
    locs = S.load(S.DATA / "locations.json")["locations"]
    loc_of = {v[2]: k for k, v in locs.items()}
    rows, zones = defaultdict(list), defaultdict(set)
    for a in S.load(Path(__file__).parent / "stinj" / "apparitions.json"):
        sp = S.species_of(a["espece_id"])
        for m in filter(None, a["cartes"].split("|")):
            zones[m].add(a["zone"])
            notes = [a["zone"]] if a["zone"] in SPOTS else []
            notes += [n for n in (a["condition"], a["remarque"]) if n]
            rows[m].append([a["num"], sp[1] if sp else "", S.METHODS.get(a["methode"], "stinj-static"),
                            a["niveau_min"] or 0, a["niveau_max"] or 0, a["taux"], [tidy(n) for n in notes]])

    freq = defaultdict(dict)
    groups = S.load(S.ROM / "src/data/wild_encounters.json")["wild_encounter_groups"]
    for e in next(g for g in groups if g["label"] == "gWildMonHeaders")["encounters"]:
        for field in set(FIELDS.values()):
            if field in e:
                freq[e["map"]].setdefault(field, e[field]["encounter_rate"])

    out = defaultdict(lambda: {"z": [], "u": []})
    for m in S.BYID:  # ordre des cartes dans le jeu
        if m not in rows:
            continue
        name = S.BYID[m]
        place = out[loc_of[S.place_of(name)[1]]]
        label = zone_name(name, zones[m])
        for r in rows[m]:
            if r[2] in ONCE:
                place["u"].append([*r[:6], [n for n in [label, *r[6]] if n]])
        rs = sorted((r for r in rows[m] if r[2] not in ONCE), key=lambda r: (r[2], -(r[5] or 0), r[0]))
        if not rs:
            continue
        used = {r[2] for r in rs}
        f = {k: freq[m][v] for k, v in FIELDS.items() if k in used and v in freq[m]}
        same = next((z for z in place["z"] if z["r"] == rs and z["f"] == f), None)
        if same:
            same["m"].append(name)
            if label and label not in same["n"].split(", "):
                same["n"] = ", ".join(filter(None, [same["n"], label]))
        else:
            place["z"].append({"n": label, "m": [name], "f": f, "r": rs})
    for loc, place in out.items():
        zs = place["z"]
        if len(zs) == 1:
            zs[0]["n"] = ""
        elif zs:
            name_zones(zs)
            names = [z["n"] for z in zs]
            if len(set(names)) < len(names):
                print(f"zones de même nom : {locs[loc][0]} {names}")
    S.dump(S.DATA / "stinj" / "carte.json", out)
    print(f"{len(out)} lieux, {sum(len(p['z']) for p in out.values())} zones")


if __name__ == "__main__":
    main()
