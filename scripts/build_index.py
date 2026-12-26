"""Index inverses pour les pages Attaque, Talent et Lieu, à lancer en dernier
(après build_data.py et build_stinj.py) :

    python3 scripts/build_index.py

- data/learn/<groupe de versions>.json : {attaque: [[pokémon, méthode, niveau], ...]}
  méthode : 0 niveau, 1 CT/CS, 2 reproduction, 3 tuteur, 4 autre ;
- data/places/<version>.json : {lieu: [[pokémon, zone, méthode, min, max, chance, [conditions]], ...]} ;
- data/index.json : ajoute à chaque espèce ses statistiques de base ;
- data/ability_users.json : {talent: [[pokémon, caché], ...]} (talents actuels).
"""
import json
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def main():
    index = load(DATA / "index.json")
    locs = load(DATA / "locations.json")
    learn = defaultdict(lambda: defaultdict(list))
    places = defaultdict(lambda: defaultdict(list))
    users = defaultdict(list)
    for s in index["species"]:
        pid = s[0]
        p = load(DATA / "pokemon" / f"{pid}.json")
        s[6:] = [p["stats"]]  # statistiques de base : tri de la liste, comparateur
        for vg, lst in p["moves"].items():
            for lvl, mid in lst:
                learn[vg][mid].append([pid, 0, lvl])
        for code, field in ((1, "tm"), (2, "egg"), (3, "tutor")):
            for vg, lst in p.get(field, {}).items():
                for mid in lst:
                    learn[vg][mid].append([pid, code, 0])
        for vg, lst in p.get("special", {}).items():
            for mid, _ in lst:
                learn[vg][mid].append([pid, 4, 0])
        for version, rows in p["enc"].items():
            for area, method, mn, mx, chance, conds in rows:
                loc = locs["areas"][str(area)][0]
                places[version][loc].append([pid, area, method, mn, mx, chance, conds])
        for aid, hidden in p.get("abil", []):
            users[aid].append([pid, hidden])
    for d in ("learn", "places"):
        for old in (DATA / d).glob("*.json") if (DATA / d).exists() else []:
            old.unlink()
    for vg, moves in learn.items():
        dump(DATA / "learn" / f"{vg}.json", moves)
    for version, by_loc in places.items():
        dump(DATA / "places" / f"{version}.json", by_loc)
    dump(DATA / "ability_users.json", users)
    dump(DATA / "index.json", index)
    print(f"{len(learn)} groupes de versions, {len(places)} versions, {len(users)} talents")


if __name__ == "__main__":
    main()
