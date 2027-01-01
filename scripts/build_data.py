#!/usr/bin/env python3
"""Génère les données statiques du Pokédex (dossier data/) à partir d'une copie
locale du dépôt PokeAPI/api-data (https://github.com/PokeAPI/api-data).

Usage : python3 scripts/build_data.py /chemin/vers/api-data [dossier_sortie]

Les données sont réduites au strict nécessaire et traduites en français quand
PokeAPI fournit la traduction (sinon on garde le nom anglais).
"""
import json
from conditions_fr import translate
from zones_fr import zone_fr
import os
import sys
from pathlib import Path

SRC = Path(sys.argv[1]) / "data" / "api" / "v2"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / "data")

GENS = {"generation-i": 1, "generation-ii": 2, "generation-iii": 3, "generation-iv": 4,
        "generation-v": 5, "generation-vi": 6, "generation-vii": 7, "generation-viii": 8,
        "generation-ix": 9}


# Cartes d'extensions (voir scripts/build_maps.py) : les îles Sevii s'ajoutent à Kanto ;
# les extensions d'Épée/Bouclier ont leur propre carte (Galar reste montrée si besoin).
EXTRA_MAPS = {"firered-leafgreen": ["sevii"]}
OWN_MAPS = {"the-isle-of-armor": ["isle-of-armor"], "the-crown-tundra": ["crown-tundra"]}

# Façons d'apprendre une attaque autres que niveau, CT/CS, reproduction et tuteur.
SPECIAL = {"reminder": "Rappel de capacités", "xd-purification": "Purification du Pokémon Obscur",
           "form-change": "Changement de forme", "zygarde-cube": "Cube Zygarde",
           "light-ball-egg": "Œuf dont un parent tient une Balle Lumière", "stadium-surfing-pikachu": "Pokémon Stadium"}


def load(kind, ident):
    with open(SRC / kind / str(ident) / "index.json", encoding="utf-8") as f:
        return json.load(f)


def ids(kind):
    return sorted(int(p.name) for p in (SRC / kind).iterdir() if p.name.isdigit())


def url_id(url):
    return int(url.rstrip("/").rsplit("/", 1)[1])


def name_in(names, lang="fr", fallback=None):
    by = {n["language"]["name"]: n["name"] for n in names}
    return by.get(lang) or by.get("en") or fallback


# Lieux de Rhode (Colosseum, XD) : PokeAPI ne les nomme qu'en anglais.
ORRE = {
    "outskirt-stand": "Station Service", "phenac-city": "Phénacit", "snagem-hideout": "Repaire Team Snatch", "shadow-pokemon-lab":
    "Labo Ombre", "pyrite-town": "Pyrite", "pyrite-bldg": "Immeuble de Pyrite", "pyrite-cave": "Cavernes de Pyrite",
    "realgam-tower": "Tour Titanite", "agate-village": "Samaragd", "the-under": "Suerebe", "mt-battle": "Mont Bataille",
    "pokemon-hq-lab": "Laboratoire du Prof. Syrus", "gateon-port": "Port Amarrée", "cipher-lab": "Laboratoire de Pokémon Obscurs",
    "pokespot": "Poké Places", "onbs": "ONBS", "cipher-key-lair": "Repaire Ombre", "citadark-isle": "Île Ténébra",
}


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def main():
    # --- Petites tables de référence -------------------------------------
    types = {}
    for i in ids("type"):
        t = load("type", i)
        types[t["name"]] = name_in(t["names"], fallback=t["name"])

    regions = {}
    for i in ids("region"):
        r = load("region", i)
        regions[r["name"]] = "Rhode" if r["name"] == "orre" else name_in(r["names"], fallback=r["name"].capitalize())

    version_groups = {}
    for i in ids("version-group"):
        vg = load("version-group", i)
        version_groups[vg["name"]] = {
            "id": vg["id"], "order": vg["order"], "gen": GENS[vg["generation"]["name"]],
            "regions": [r["name"] for r in vg["regions"]],
        }

    versions = []
    for i in ids("version"):
        v = load("version", i)
        vg = version_groups[v["version_group"]["name"]]
        versions.append({
            "id": v["id"], "key": v["name"], "name": name_in(v["names"], fallback=v["name"]),
            "vg": v["version_group"]["name"], "gen": vg["gen"], "order": vg["order"],
            "regions": OWN_MAPS.get(v["version_group"]["name"]) or vg["regions"] + EXTRA_MAPS.get(v["version_group"]["name"], []),
        })
    versions.sort(key=lambda v: (v["order"], v["id"]))

    items = {}
    for i in ids("item"):
        it = load("item", i)
        items[it["name"]] = name_in(it["names"], fallback=it["name"])

    methods = {}
    for i in ids("encounter-method"):
        m = load("encounter-method", i)
        methods[m["name"]] = name_in(m["names"], fallback=m["name"])

    conditions = {}
    conditions_en = {}  # conditions sans nom français : traduites plus bas
    for i in ids("encounter-condition-value"):
        c = load("encounter-condition-value", i)
        conditions[c["name"]] = next((n["name"] for n in c["names"] if n["language"]["name"] == "fr"), None)
        if conditions[c["name"]] is None:
            conditions_en[c["name"]] = name_in(c["names"], "en", c["name"])

    egg_groups = {}
    for i in ids("egg-group"):
        g = load("egg-group", i)
        egg_groups[g["name"]] = name_in(g["names"], fallback=g["name"])

    # Tables des types par génération : {gen: {attaque: {défense: multiplicateur}}}
    # (seuls les multiplicateurs différents de 1 sont gardés).
    type_gen, relations = {}, {}
    for i in ids("type"):
        t = load("type", i)
        if t["name"] in ("unknown", "shadow", "stellar"):
            continue
        type_gen[t["name"]] = GENS[t["generation"]["name"]]
        past = sorted(((GENS[x["generation"]["name"]], x["damage_relations"]) for x in t.get("past_damage_relations", [])),
                      key=lambda x: x[0])
        relations[t["name"]] = (past, t["damage_relations"])
    type_charts = {}
    for gen in range(1, 10):
        chart = {}
        for atk, (past, current) in relations.items():
            if type_gen[atk] > gen:
                continue
            rel = next((r for g, r in past if gen <= g), current)
            row = {}
            for key, mult in (("double_damage_to", 2), ("half_damage_to", 0.5), ("no_damage_to", 0)):
                for d in rel[key]:
                    if d["name"] in type_gen and type_gen[d["name"]] <= gen:
                        row[d["name"]] = mult
            chart[atk] = row
        type_charts[gen] = chart

    abilities = {}
    for i in ids("ability"):
        a = load("ability", i)
        if not a.get("is_main_series", True):
            continue
        flavor = [f for f in a["flavor_text_entries"] if f["language"]["name"] == "fr"]
        short = next((e["short_effect"] for e in a["effect_entries"] if e["language"]["name"] == "fr"), "")
        desc = flavor[-1]["flavor_text"] if flavor else short or next(
            (e["short_effect"] for e in a["effect_entries"] if e["language"]["name"] == "en"), "")
        abilities[a["id"]] = [name_in(a["names"], fallback=a["name"]), " ".join(desc.split())]

    # Lieux : id -> [nom fr, région, [ids des zones]]
    locations = {}
    for i in ids("location"):
        loc = load("location", i)
        locations[loc["id"]] = {
            "name": ORRE.get(loc["name"]) or name_in(loc["names"], fallback=loc["name"]),
            "region": loc["region"]["name"] if loc["region"] else None,
            "key": loc["name"],
        }
    areas = {}
    for i in ids("location-area"):
        a = load("location-area", i)
        loc_id = url_id(a["location"]["url"])
        # Le nom de zone traduit contient souvent le nom du lieu ; on garde le
        # suffixe anglais (ex. « 1f ») quand il n'y a pas de traduction.
        area_name = name_in(a["names"], fallback="")
        loc_en = a["location"]["name"]
        suffix = a["name"][len(loc_en):].strip("-") if a["name"].startswith(loc_en) else a["name"]
        areas[a["id"]] = {"loc": loc_id, "sub": suffix.replace("-", " ").replace("area", "").strip(),
                          "name": area_name}

    # --- Espèces -----------------------------------------------------------
    species_ids = ids("pokemon-species")
    species_names = {}
    species_index = []
    species_cache = {}
    for sid in species_ids:
        s = load("pokemon-species", sid)
        species_cache[sid] = s
        species_names[s["name"]] = sid
    used_moves = set()
    species_fr = {s["name"]: name_in(s["names"], fallback=s["name"]) for s in species_cache.values()}
    for k, en in conditions_en.items():
        conditions[k] = translate(k, species_fr, items) or en

    vg_order = {k: v["order"] for k, v in version_groups.items()}
    mega_vgs = ["x-y", "omega-ruby-alpha-sapphire", "sun-moon", "ultra-sun-ultra-moon",
                "lets-go-pikachu-lets-go-eevee", "legends-za", "mega-dimension"]
    gmax_vgs = ["sword-shield", "the-isle-of-armor", "the-crown-tundra"]
    skip = ("-totem", "-cap", "-starter", "-rock-star", "-belle", "-pop-star", "-phd", "-libre", "-cosplay")

    def species_forms(s, ability_list):
        """Formes (régionales, Méga, Gigamax, autres) : une entrée par variété non par défaut."""
        out = []
        for var in s["varieties"]:
            if var["is_default"] or any(x in var["pokemon"]["name"] for x in skip):
                continue
            fp = load("pokemon", url_id(var["pokemon"]["url"]))
            key = fp["name"]
            kind = next((k for k in ("mega", "primal", "gmax", "alola", "galar", "hisui", "paldea") if f"-{k}" in key), "other")
            form = load("pokemon-form", url_id(fp["forms"][0]["url"])) if fp["forms"] else {}
            name = name_in(form.get("names", []), fallback=None) if form.get("names") else None
            if not name or name == name_in(s["names"], fallback=s["name"]):
                fn = name_in(form.get("form_names", []), fallback=key)
                name = f"{name_in(s['names'], fallback=s['name'])} ({fn})"
            vgs = sorted({d["version_group"]["name"] for m in fp["moves"] for d in m["version_group_details"]})
            first = form.get("version_group", {}).get("name") if form.get("version_group") else None
            if kind in ("mega", "primal"):
                vgs = sorted(set(vgs) | {v for v in mega_vgs if v in vg_order and (not first or vg_order[v] >= vg_order.get(first, 0))})
            elif kind == "gmax":
                vgs = sorted(set(vgs) | set(gmax_vgs))
            elif first and not vgs:
                vgs = [first]
            # Attaques propres à la forme (Goupix d'Alola, Motisma Lavage) : {vg: [ids]}. Rien si ce sont celles de la
            # forme de base, ni pour les formes prises en combat, qui gardent les attaques du Pokémon.
            own = {}
            if kind not in ("mega", "primal", "gmax") and fp["moves"] != load("pokemon", s["id"])["moves"]:
                for m in fp["moves"]:
                    for d in m["version_group_details"]:
                        if d["move_learn_method"]["name"] in ("level-up", "machine", "egg", "tutor", *SPECIAL):
                            own.setdefault(d["version_group"]["name"], set()).add(url_id(m["move"]["url"]))
                used_moves.update(*own.values())
            out.append({"id": fp["id"], "k": key, "name": name, "kind": kind,
                        "types": [t["type"]["name"] for t in sorted(fp["types"], key=lambda t: t["slot"])],
                        "stats": [st["base_stat"] for st in fp["stats"]],
                        "abil": ability_list(fp["abilities"]), "vgs": vgs,
                        **({"mv": {vg: sorted(own[vg]) for vg in sorted(own)}} if own else {})})
        return out

    def species_ref(ref):
        return species_names.get(ref["name"]) if ref else None

    def evo_details(d):
        out = {"t": d["trigger"]["name"] if d.get("trigger") else None}
        if d.get("version_group"):
            out["vg"] = d["version_group"]["name"]
        simple = ["min_level", "min_happiness", "min_beauty", "min_affection", "gender",
                  "relative_physical_stats", "time_of_day", "needs_overworld_rain",
                  "turn_upside_down", "min_steps", "min_move_count", "min_damage_taken",
                  "needs_multiplayer"]
        for k in simple:
            if d.get(k) not in (None, "", False):
                out[k] = d[k]
        for k in ("item", "held_item"):
            if d.get(k):
                out[k] = items.get(d[k]["name"], d[k]["name"])
        if d.get("known_move"):
            out["known_move"] = url_id(d["known_move"]["url"]); used_moves.add(out["known_move"])
        if d.get("used_move"):
            out["used_move"] = url_id(d["used_move"]["url"]); used_moves.add(out["used_move"])
        for k in ("known_move_type", "party_type"):
            if d.get(k):
                out[k] = types.get(d[k]["name"], d[k]["name"])
        for k in ("party_species", "trade_species"):
            if d.get(k):
                out[k] = species_ref(d[k])
        if d.get("location"):
            out["location"] = url_id(d["location"]["url"])
        if d.get("region"):
            out["region"] = regions.get(d["region"]["name"], d["region"]["name"])
        if d.get("evolved_pokemon_form"):
            out["form"] = d["evolved_pokemon_form"]["name"]
        return out

    def evo_tree(node):
        return {"s": species_ref(node["species"]),
                "d": [evo_details(d) for d in node["evolution_details"]],
                "to": [evo_tree(n) for n in node["evolves_to"]]}

    chains = {}
    version_locations = {}  # version -> lieux où au moins un Pokémon apparaît
    for sid in species_ids:
        s = species_cache[sid]
        default = next(v for v in s["varieties"] if v["is_default"])
        p = load("pokemon", url_id(default["pokemon"]["url"]))
        gen = GENS[s["generation"]["name"]]
        tps = [t["type"]["name"] for t in sorted(p["types"], key=lambda t: t["slot"])]
        name_fr = name_in(s["names"], fallback=s["name"])
        name_en = name_in(s["names"], "en", s["name"])
        entry = [sid, name_fr, name_en, tps, gen]
        species_index.append(entry)

        # Attaques par niveau, par groupe de versions : {vg: [[niveau, id], ...]}
        # et par CT/CS, reproduction et tuteur : {vg: [id, ...]}
        moves = {}
        other = {"machine": {}, "egg": {}, "tutor": {}}
        special = {}  # autres façons d'apprendre : {vg: [[id, explication], ...]}
        for m in p["moves"]:
            mid = url_id(m["move"]["url"])
            for d in m["version_group_details"]:
                method = d["move_learn_method"]["name"]
                vg = d["version_group"]["name"]
                if method == "level-up":
                    moves.setdefault(vg, []).append([d["level_learned_at"], mid])
                    used_moves.add(mid)
                elif method in other:
                    lst = other[method].setdefault(vg, [])
                    if mid not in lst:
                        lst.append(mid)
                    used_moves.add(mid)
                elif method in SPECIAL:
                    special.setdefault(vg, []).append([mid, SPECIAL[method]])
                    used_moves.add(mid)
        for vg in moves:
            moves[vg].sort()
        # Groupes de versions où l'espèce est présente (attaques connues) : sert
        # au filtre « présents dans ce jeu » de la liste.
        entry.append(sorted(version_groups[vg]["id"] for vg in moves))

        # Rencontres : {version: [[zone, méthode, min, max, chance, [conditions]], ...]}
        enc = {}
        enc_path = SRC / "pokemon" / str(p["id"]) / "encounters" / "index.json"
        if enc_path.exists():
            for e in json.load(open(enc_path, encoding="utf-8")):
                aid = url_id(e["location_area"]["url"])
                for vd in e["version_details"]:
                    merged = {}
                    for ed in vd["encounter_details"]:
                        conds = sorted(conditions.get(c["name"], c["name"]) for c in ed["condition_values"])
                        key = (ed["method"]["name"], tuple(conds))
                        cur = merged.get(key)
                        if cur:
                            cur[2] = min(cur[2], ed["min_level"]); cur[3] = max(cur[3], ed["max_level"])
                            cur[4] += ed["chance"]
                        else:
                            merged[key] = [aid, ed["method"]["name"], ed["min_level"], ed["max_level"], ed["chance"], conds]
                    enc.setdefault(vd["version"]["name"], []).extend(merged.values())
                    version_locations.setdefault(vd["version"]["name"], set()).add(areas[aid]["loc"])

        chain_id = url_id(s["evolution_chain"]["url"]) if s["evolution_chain"] else None
        if chain_id and chain_id not in chains:
            chains[chain_id] = evo_tree(load("evolution-chain", chain_id)["chain"])

        flavor = [f for f in s["flavor_text_entries"] if f["language"]["name"] == "fr"]
        genus = name_in([{"name": g["genus"], "language": g["language"]} for g in s["genera"]], fallback="")
        def ability_list(lst):
            return [[url_id(a["ability"]["url"]), 1 if a["is_hidden"] else 0]
                    for a in sorted(lst, key=lambda a: a["slot"]) if a.get("ability")]
        cur_abil = ability_list(p["abilities"])
        # Talents et types d'avant : [[dernière génération concernée, valeur], ...]
        past_abil = []
        for pa in sorted(p.get("past_abilities", []), key=lambda x: GENS[x["generation"]["name"]]):
            old = {a["slot"]: a for a in p["abilities"]}
            for a in pa["abilities"]:
                if a.get("ability"):
                    old[a["slot"]] = a
                else:
                    old.pop(a["slot"], None)
            past_abil.append([GENS[pa["generation"]["name"]], ability_list(old.values())])
        past_types = [[GENS[pt["generation"]["name"]], [t["type"]["name"] for t in sorted(pt["types"], key=lambda t: t["slot"])]]
                      for pt in sorted(p.get("past_types", []), key=lambda x: GENS[x["generation"]["name"]])]
        cries = p.get("cries") or {}
        forms = species_forms(s, ability_list)
        dump(OUT / "pokemon" / f"{sid}.json", {
            "id": sid, "name": name_fr, "en": name_en, "genus": genus, "gen": gen,
            "types": tps, "height": p["height"], "weight": p["weight"],
            "stats": [st["base_stat"] for st in p["stats"]],
            "flavor": flavor[-1]["flavor_text"].replace("\n", " ").replace("\f", " ") if flavor else "",
            "evo": chains.get(chain_id), "moves": moves, "enc": enc,
            "tm": other["machine"], "egg": other["egg"], "tutor": other["tutor"],
            **({"special": special} if special else {}),
            "abil": cur_abil, "pastAbil": past_abil, "pastTypes": past_types,
            # Élevage : taux de capture, femelles en 1/8 (-1 = asexué), cycles d'éclosion,
            # groupes d'Œufs, bonheur de départ, courbe d'expérience.
            "breed": [s["capture_rate"], s["gender_rate"], s["hatch_counter"],
                      [g["name"] for g in s["egg_groups"]], s["base_happiness"],
                      s["growth_rate"]["name"] if s.get("growth_rate") else None],
            "cry": [1 if cries.get("latest") else 0, 1 if cries.get("legacy") else 0],
            "forms": forms,
        })

    # --- Attaques utilisées ------------------------------------------------
    moves_out = {}
    move_desc = {}
    for mid in sorted(used_moves):
        m = load("move", mid)
        flavor = [f for f in m["flavor_text_entries"] if f["language"]["name"] == "fr"]
        move_desc[mid] = [" ".join(flavor[-1]["flavor_text"].split()) if flavor else "", GENS[m["generation"]["name"]]]
        moves_out[mid] = [name_in(m["names"], fallback=m["name"]), m["type"]["name"],
                          m["power"], m["accuracy"], m["pp"],
                          m["damage_class"]["name"] if m["damage_class"] else None]

    # --- Lieux utilisés (+ tous les lieux de chaque région pour la carte) ---
    dump(OUT / "index.json", {
        "species": species_index, "types": types, "regions": regions, "versions": versions,
        "versionGroups": {k: v["id"] for k, v in version_groups.items()},
        "methods": methods, "eggGroups": egg_groups, "typeCharts": type_charts,
    })
    dump(OUT / "abilities.json", abilities)
    # Numéros des CT/CS/DT : {vg: {attaque: "CT01"}}
    machines = {}
    prefix = {"tm": "CT", "hm": "CS", "tr": "DT"}
    for i in ids("machine"):
        m = load("machine", i)
        item = m["item"]["name"]
        kind, num = item[:2], item[2:]
        if kind in prefix and num.isdigit():
            machines.setdefault(m["version_group"]["name"], {})[url_id(m["move"]["url"])] = prefix[kind] + num
    dump(OUT / "machines.json", machines)
    dump(OUT / "moves.json", moves_out)
    dump(OUT / "move_desc.json", move_desc)
    dump(OUT / "locations.json", {
        "locations": {i: [l["name"], l["region"], l["key"]] for i, l in locations.items()},
        "areas": {i: [a["loc"], zone_fr(a["sub"])] for i, a in areas.items()},
        "byVersion": {v: sorted(l) for v, l in version_locations.items()},
    })
    print(f"{len(species_index)} espèces, {len(moves_out)} attaques, {len(locations)} lieux -> {OUT}")


if __name__ == "__main__":
    main()
