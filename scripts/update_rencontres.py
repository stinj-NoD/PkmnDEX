#!/usr/bin/env python3
"""Met à jour les rencontres sauvages d'« Émeraude Stinj » depuis le code du jeu.

    python3 scripts/update_rencontres.py /chemin/vers/PkmnEmeraude /chemin/vers/api-data

À lancer AVANT build_stinj.py quand src/data/wild_encounters.json change dans le dépôt du jeu.
Refait dans scripts/stinj/apparitions.json les lignes des tables sauvages (marche, Surf, plongée,
Éclate-Roc, cannes), avec les taux propres à chaque table (« slot_rates ») et les légendaires
d'après le 5e badge (sLegendairesTardifs), puis le bilan par espèce de especes.json. Les autres lignes
(cadeaux, Œufs, échanges, Ultra-Brèche…) ne changent pas : elles viennent de genere_donnees.py, et de
SOURCES ci-dessous pour ce qui a été ajouté au jeu depuis.

Les noms des lieux et des zones sont repris des lignes existantes. Une carte qui n'y est pas encore
est signalée et ignorée : cartes de Kanto, cartes inutilisées, ou nouvelle carte à ajouter à la main.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import build_stinj as S

HERE = Path(__file__).parent / "stinj"
RODS = {"old_rod": "Canne", "good_rod": "Super Canne", "super_rod": "Méga Canne"}
WALK = {"Herbes", "Grotte", "Bâtiment"}
WILD = WALK | {"Surf", "Plongée (algues)", "Éclate-Roc", *RODS.values()}

# Cartes sauvages arrivées après genere_donnees.py : préfixe -> (région, condition).
NEW_ISLANDS = {"Rapa": ("Île de Pâques", "après le MAGNAT VITRINE (Hawaï)")}
# Cadeaux et rencontres uniques arrivés après genere_donnees.py, relevés dans les scripts du jeu :
# (carte, script, espèce, méthode, condition, remarque). Le niveau est lu dans le script.
SOURCES = [
    ("MAP_RAPA_SANCTUAIRE", "data/maps/RapaSanctuaire/scripts.inc", "SPECIES_REGIGIGAS", "Rencontre unique",
     "après MADAME TOUTÀMOI", "raté, il se rendort et on peut revenir le voir"),
    ("MAP_RAPA_HANGA_ROA", "data/maps/RapaHangaRoa/scripts.inc", "SPECIES_NOSEPASS", "Cadeau",
     "à la fête, après MADAME TOUTÀMOI", "chromatique, offert par Stinj"),
    ("MAP_LITTLEROOT_TOWN", "data/scripts/enfants.inc", "SPECIES_TOGEPI", "Cadeau",
     "après les quêtes de Nanou (Groix), Doudou (Svalbard) et Yuyu (Hawaï)", "chromatique, offert devant la maison du joueur"),
]

# Légendaires de Hoenn : mis K.O., ils reviennent tant qu'on ne les a pas capturés (Common_EventScript_LegendaireReviendra
# et RetablirRoamer, ROM du 25/12/2026). Avant, ils étaient perdus : OLD_NOTES sert à retirer l'ancienne remarque.
OLD_NOTES = {"mis K.O., il ne revient jamais : sauvegarde avant"}
BACK_NOTE = "mis K.O., il revient quand tu repasses"
WEATHER_NOTE = "mis K.O., il revient : reparle au scientifique du Centre Météo"
BACK = {"SPECIES_REGIROCK": BACK_NOTE, "SPECIES_REGICE": BACK_NOTE, "SPECIES_REGISTEEL": BACK_NOTE,
        "SPECIES_RAYQUAZA": BACK_NOTE, "SPECIES_KYOGRE": WEATHER_NOTE, "SPECIES_GROUDON": WEATHER_NOTE}
ROAMER_NOTE = "mis K.O., il repart soigné sur une autre route"


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def late_legendaries():
    """sLegendairesTardifs : espèce remplacée -> (légendaire, niveau)."""
    src = (S.ROM / "src/wild_encounter.c").read_text(encoding="utf-8")
    body = re.search(r"sLegendairesTardifs\[\]\s*=\s*\{(.*?)\n\};", src, re.S).group(1)
    return {a: (b, int(lv)) for a, b, lv in re.findall(r"\{(SPECIES_\w+)\s*,\s*(SPECIES_\w+)\s*,\s*(\d+)\}", body)}


def aliases():
    """SPECIES_WISHIWASHI -> SPECIES_WISHIWASHI_SOLO : nom complet des formes par défaut."""
    src = (S.ROM / "include/constants/species.h").read_text(encoding="utf-8")
    out = dict(re.findall(r"^\s*(?:#define\s+)?(SPECIES_\w+)\s*=?\s*(SPECIES_\w+)\b", src, re.M))
    return {k: out.get(v, v) for k, v in out.items()}  # SPECIES_MINIOR passe par deux noms


def number(x):
    return int(x) if x == int(x) else x


def table_rows(mons, rates):
    """[(espèce, taux, min, max)] : les emplacements d'une même espèce sont additionnés."""
    if len(mons) != len(rates) or sum(rates) != 100:
        raise SystemExit(f"taux invalides : {rates} pour {len(mons)} emplacements")
    out = {}
    for m, rate in zip(mons, rates):
        r = out.setdefault(m["species"], [0, 999, 0])
        r[0] += rate
        r[1] = min(r[1], m["min_level"])
        r[2] = max(r[2], m["max_level"])
    return sorted((sp, *r) for sp, r in out.items() if r[0])


def places(rows):
    """Ce que les lignes existantes disent de chaque carte : lieu, région, condition, nom de zone."""
    info, zone, walk = {}, {}, {}
    for r in rows:
        if r["methode"] not in WILD:
            continue
        maps = r["cartes"].split("|")
        for m in maps:
            cond = "" if r["condition"] == "après le 5e badge" else r["condition"]
            info[m] = (r["region"], r["lieu"], cond)
            if r["methode"] in WALK:
                walk[m] = r["methode"]
        if len(maps) == 1 and r["zone"]:
            zone[maps[0]] = r["zone"]
    for name, j in S.MAPJ.items():
        for prefix, (region, cond) in NEW_ISLANDS.items():
            if name.startswith(prefix):
                info[j["id"]] = (region, S.SECTIONS[j["region_map_section"]]["name"], cond)
                walk[j["id"]] = "Herbes"
    return info, zone, walk


def source_rows(name_of, info):
    """Lignes de SOURCES, au même format que les autres."""
    out = []
    for m, script, const, method, cond, note in SOURCES:
        level = int(re.search(rf"^\s*(?:givemon|setwildbattle)\s+{const},\s*(\d+)",
                              (S.ROM / script).read_text(encoding="utf-8"), re.M).group(1))
        num = S.species_of(const)[0]
        region = info[m][0] if m in info else "Hoenn"
        lieu = S.SECTIONS[S.MAPJ[S.BYID[m]]["region_map_section"]]["name"]
        out.append({"num": num, "pokemon": name_of[num], "espece_id": const, "region": region, "lieu": lieu, "zone": "",
                    "methode": method, "taux": None, "niveau_min": level, "niveau_max": level, "condition": cond,
                    "remarque": note, "cartes": m})
    return out


def complete_notes(rows):
    """Légendaires qui reviennent après un K.O., Île Mirage, et routes où se promène Latias ou Latios (src/roamer.c)."""
    src = (S.ROM / "src/roamer.c").read_text(encoding="utf-8")
    table = re.search(r"sRoamerLocations\[\]\[6\]\s*=\s*\{(.*?)\n\};", src, re.S).group(1)
    routes = "|".join(sorted(set(re.findall(r"MAP_NUM\((MAP_\w+)\)", table))))
    for r in rows:
        notes = [n for n in r["remarque"].split(" ; ") if n and n not in OLD_NOTES]
        if r["methode"] == "Pokémon errant":
            r["cartes"] = routes
            extra = ["1 chance sur 4 à chaque rencontre, quand il est sur la route", ROAMER_NOTE]
        elif r["methode"] == "Rencontre unique" and r["espece_id"] in BACK:
            extra = [BACK[r["espece_id"]]]
        elif r["espece_id"] == "SPECIES_WYNAUT" and r["methode"] in WALK:
            extra = ["les très rares jours où l'Île Mirage apparaît"]
        else:
            continue
        r["remarque"] = " ; ".join(notes + [n for n in extra if n not in notes])


def zone_of(m, zone):
    if m in zone:
        return zone[m]
    floor = re.search(r"_(B?\d+F)_(\d)R$", m)
    if floor:
        return f"{floor.group(1)} salle {floor.group(2)}"
    room = re.search(r"_ROOM(\d+)$", m)
    if room:
        return f"Salle {room.group(1)}"
    if m.endswith("_ENTRANCE"):
        return "Entrée"
    raise SystemExit(f"zone sans nom : {m}")


def wild_tables(info, walk):
    """(lieu, méthode) -> [(carte, lignes)], dans l'ordre du jeu."""
    group = next(g for g in S.load(S.ROM / "src/data/wild_encounters.json")["wild_encounter_groups"]
                 if g["label"] == "gWildMonHeaders")
    fields = {f["type"]: f for f in group["fields"]}
    full = aliases()
    out, unknown, seen = defaultdict(list), [], set()
    for e in group["encounters"]:
        m = e["map"]
        if m in seen:  # Grotte Altérée : le jeu n'utilise que la première de ses tables
            continue
        seen.add(m)
        if m not in info:
            unknown.append(m)
            continue
        for field, spec in fields.items():
            if field not in e:
                continue
            mons = [{**x, "species": full.get(x["species"], x["species"])} for x in e[field]["mons"]]
            usual = spec["encounter_rates"]
            if field == "fishing_mons":
                tables = [(RODS[k], [mons[i] for i in idx], [usual[i] for i in idx])
                          for k, idx in spec["groups"].items()]
            else:
                method = {"land_mons": walk.get(m), "rock_smash_mons": "Éclate-Roc",
                          "water_mons": "Plongée (algues)" if m.startswith("MAP_UNDERWATER") else "Surf"}[field]
                if not method:
                    raise SystemExit(f"{m} : nouvelle table de marche, méthode à préciser")
                tables = [(method, mons, e[field].get("slot_rates", usual))]
            for method, mm, rates in tables:
                out[(info[m][1], method)].append((m, table_rows(mm, rates)))
    return out, unknown


def main():
    old = S.load(HERE / "apparitions.json")
    species = S.load(HERE / "especes.json")
    name_of = {e["num"]: e["pokemon"] for e in species}
    info, zone, walk = places(old)
    tables, unknown = wild_tables(info, walk)
    late = late_legendaries()

    mine = {(m, const, method) for m, _, const, method, _, _ in SOURCES}
    rows = [r for r in old if r["methode"] not in WILD and (r["cartes"], r["espece_id"], r["methode"]) not in mine]
    rows += source_rows(name_of, info)
    for (lieu, method), maps in tables.items():
        same = defaultdict(list)  # cartes d'un même lieu qui ont la même table
        for m, table in maps:
            same[tuple(table)].append(m)
        for table, ms in same.items():
            region, _, cond = info[ms[0]]
            where = "" if len(same) == 1 and not (len(maps) == 1 and maps[0][0] in zone and method in WALK) \
                else ", ".join(zone_of(m, zone) for m in ms)

            def add(const, rate, lo, hi, condition, note):
                num = S.species_of(const)[0]
                rows.append({"num": num, "pokemon": name_of[num], "espece_id": const, "region": region,
                             "lieu": lieu, "zone": where, "methode": method, "taux": number(rate),
                             "niveau_min": lo, "niveau_max": hi, "condition": condition, "remarque": note,
                             "cartes": "|".join(sorted(ms))})

            for const, rate, lo, hi in table:
                note = ""
                if const in late:
                    legend, level = late[const]
                    legend_name, name = (name_of[S.species_of(c)[0]] for c in (legend, const))
                    note = f"après le 5e badge, laisse sa place à {legend_name} une fois sur deux"
                    add(legend, rate / 2, level, level, cond or "après le 5e badge",
                        f"prend la place de {name} une fois sur deux")
                add(const, rate, lo, hi, cond, note)
    complete_notes(rows)
    regions = ["Hoenn", "Groix", "Svalbard", "Hawaï", "Île de Pâques"]
    rows.sort(key=lambda r: (r["num"], regions.index(r["region"]), r["lieu"], r["zone"], r["methode"]))
    save(HERE / "apparitions.json", rows)

    # Bilan par espèce ; celles qui n'apparaissent plus s'obtiennent par évolution.
    count = Counter(r["num"] for r in rows)
    where = defaultdict(set)
    for r in rows:
        where[r["num"]].add(r["region"])
    parent = {n: S.SPECIES[d["evolves_from_species"]["name"].upper().replace("-", "_")]
              for n, d in S.api_names("pokemon-species").values() if d["evolves_from_species"]}
    for e in species:
        n = e["num"]
        e["nb_apparitions"] = count[n]
        e["regions"] = ", ".join(r for r in regions if r in where[n])
        if count[n]:
            e["obtention_sans_apparition"] = ""
        elif not e["obtention_sans_apparition"]:
            chain = [n]
            while not count[chain[0]] and chain[0] in parent:
                chain.insert(0, parent[chain[0]])
            if not count[chain[0]]:
                raise SystemExit(f"{e['pokemon']} n'est plus obtenable")
            e["obtention_sans_apparition"] = "évolution : " + " → ".join(name_of[c] for c in chain)
    save(HERE / "especes.json", species)
    print(f"{len(rows)} lignes (avant : {len(old)}), {len(count)} espèces avec une apparition")
    print(f"{len(unknown)} cartes sans lieu connu, ignorées (--cartes pour la liste)")
    if "--cartes" in sys.argv:
        print("\n".join(sorted(unknown)))


if __name__ == "__main__":
    main()
